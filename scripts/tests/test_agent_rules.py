"""agent_rules.py: path routing over the rule files, on fixtures and on the real rules folder."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/agent_rules.py"
sys.path.insert(0, str(SCRIPT.parent))
import agent_rules  # noqa: E402

RULES = {
    "code": 'paths: ["**/*.{ts,py,h}"]',
    "scripts": 'paths: ["scripts/*_check.py"]',
    "tree": 'paths: ["scripts/**"]',
    "docs": 'paths:\n  - "docs/**/*.md"\n  - "wiki/**/*.md"',
    "_template": 'paths: ["**"]',
}


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rules = self.root / ".claude/rules"
        self.rules.mkdir(parents=True)
        for name, header in RULES.items():
            (self.rules / f"{name}.md").write_text(f"---\n{header}\n---\n", encoding="utf-8")
        for attr, value in (("ROOT", self.root), ("RULES", self.rules)):
            patch = mock.patch.object(agent_rules, attr, value)
            patch.start()
            self.addCleanup(patch.stop)

    def assert_rules(self, paths, expected):
        self.assertCountEqual(agent_rules.applicable(paths),
                              [f".claude/rules/{name}.md" for name in expected])

    def test_scopes_are_additive_and_deduplicated(self):
        self.assert_rules([r".\scripts\x_check.py", "scripts/y_check.py"], ["code", "scripts", "tree"])

    def test_single_star_stops_at_separator_and_double_star_can_match_zero(self):
        self.assert_rules(["scripts/sub/x_check.py"], ["code", "tree"])
        self.assert_rules(["docs/a.md"], ["docs"])
        self.assert_rules(["AGENTS.md"], [])

    def test_braces_expand_and_the_template_rule_is_skipped(self):
        self.assert_rules(["a/b.ts"], ["code"])
        self.assert_rules(["b.h"], ["code"])
        self.assert_rules(["b.hpp"], [])
        self.assertEqual(agent_rules.expand_braces("{a,b}/{c,d}"), ["a/c", "a/d", "b/c", "b/d"])

    def test_reject_ambiguous_or_external_targets(self):
        for invalid in ["../elsewhere.h", "scripts/*.py", "/abs/path", ""]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                agent_rules.applicable(["wiki/new.md", invalid])

    def test_bad_rule_is_reported_instead_of_silently_dropping_a_scope(self):
        for header in ('paths: []', 'paths: ["scripts/**"', 'path: ["**"]', 'paths: ["!docs"]',
                       'paths: ["a.{ts"]'):
            (self.rules / "z-broken.md").write_text(f"---\n{header}\n---\n", encoding="utf-8")
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, "z-broken.md"):
                agent_rules.applicable(["scripts/example.py"])


class RealRepository(unittest.TestCase):
    def route(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=ROOT,
                              text=True, capture_output=True)

    def test_every_real_rule_parses_and_a_targets_file_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "outputs.json"
            manifest.write_text(json.dumps(["docs/note.md"]), encoding="utf-8-sig")
            result = self.route("--targets-file", str(manifest))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(".claude/rules/", result.stdout)
            self.assertNotIn("_template", result.stdout)
            manifest.write_text('"docs/note.md"', encoding="utf-8")
            self.assertNotEqual(self.route("--targets-file", str(manifest)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
