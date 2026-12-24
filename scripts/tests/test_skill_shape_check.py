"""Editor-free tests for scripts/skill_shape_check.py (.claude/docs/skill-authoring.md).

Every rule gets a case that violates that rule and nothing else, plus a near-miss on the far side of
its threshold, so a rule that never fires (or always fires) cannot pass by silence. Fixtures are temp
directories shaped like `.claude/skills/<skill>/`. The last class runs the real check on the real
skills tree, with a positive control that the scan found something to look at.
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SCRIPTS)

import skill_shape_check as sck  # noqa: E402


def filler(count, start=1):
    return [f"filler line {i}" for i in range(start, start + count)]


def front(description="Does one thing. Use when asked.", extra=""):
    return f'---\nname: sk\ndescription: "{description}"\n{extra}---\n'


def skill_md(lines=None, description="Does one thing. Use when asked.", mentions=()):
    """A SKILL.md of exactly `lines` lines (default short) that names each of `mentions` by path."""
    head = front(description).splitlines()
    body = ["", "# Skill", ""] + [f"- read {m}" for m in mentions]
    out = head + body
    if lines is not None:
        assert lines >= len(out), "fixture asks for fewer lines than its own header"
        out = out + filler(lines - len(out))
    return "\n".join(out) + "\n"


def reference(lines, heading=None, at=3, newline="\n"):
    """A reference file of exactly `lines` lines; `heading` replaces line `at` (1-based)."""
    out = ["# Reference", ""] + filler(lines - 2)
    if heading is not None:
        out[at - 1] = heading
    return newline.join(out) + newline


def write(root, rel, text):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def found(report, severity):
    return {(f.code, f.path) for f in report.findings if f.severity == severity}


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def add(self, name="sk", skill=None, refs=None, link=True):
        """Create skill `name`; `refs` maps relative path -> text. `link` makes SKILL.md name each."""
        refs = refs or {}
        if skill is None:
            skill = skill_md(mentions=sorted(refs) if link else ())
        write(self.root, f"{name}/SKILL.md", skill)
        for rel, text in refs.items():
            write(self.root, f"{name}/{rel}", text)

    def check(self):
        return sck.check_skills(self.root)


class Frontmatter(unittest.TestCase):
    def test_double_quoted_value_is_unescaped(self):
        fm = sck.parse_frontmatter('---\nname: x\ndescription: "He said \\"go\\" now\\nok"\n---\nbody\n')
        self.assertEqual(fm["description"], 'He said "go" now\nok')

    def test_an_unknown_escape_stays_as_written_and_never_crashes(self):
        # a Windows path in a quoted description: \U, \m and \x are not escapes YAML defines, and
        # \UFFFFFFFF is a well-formed escape for a code point that does not exist
        inner = r"C:\Users\me and \xZZ and \UFFFFFFFF"
        fm = sck.parse_frontmatter(f'---\ndescription: "{inner}"\n---\n')
        self.assertEqual(fm["description"], inner)

    def test_single_quoted_value_doubles_the_quote(self):
        fm = sck.parse_frontmatter("---\ndescription: 'it''s fine'\n---\n")
        self.assertEqual(fm["description"], "it's fine")

    def test_plain_value_may_hold_a_colon(self):
        # strict YAML rejects this shape ("mapping values are not allowed here"); the skill loader accepts it
        fm = sck.parse_frontmatter("---\nname: a\ndescription: Audit usage: measure, then plan\n---\n")
        self.assertEqual(fm["description"], "Audit usage: measure, then plan")

    def test_folded_block_joins_lines(self):
        fm = sck.parse_frontmatter("---\ndescription: >-\n  first line\n  second line\n\n  next paragraph\n---\n")
        self.assertEqual(fm["description"], "first line second line\nnext paragraph")

    def test_literal_block_keeps_lines(self):
        fm = sck.parse_frontmatter("---\ndescription: |\n  first line\n  second line\n---\n")
        self.assertEqual(fm["description"], "first line\nsecond line")

    def test_quoted_value_over_two_lines_is_folded(self):
        fm = sck.parse_frontmatter('---\ndescription: "one\n  two"\nname: x\n---\n')
        self.assertEqual(fm["description"], "one two")
        self.assertEqual(fm["name"], "x")

    def test_plain_value_over_two_lines_is_folded(self):
        fm = sck.parse_frontmatter("---\ndescription: one\n  two\nname: x\n---\n")
        self.assertEqual(fm["description"], "one two")

    def test_next_key_is_not_swallowed(self):
        fm = sck.parse_frontmatter('---\ndescription: "short"\nargument-hint: "[a | b]"\n---\n')
        self.assertEqual((fm["description"], fm["argument-hint"]), ("short", "[a | b]"))

    def test_indented_key_lookalike_in_a_block_is_text(self):
        fm = sck.parse_frontmatter("---\ndescription: |\n  note: not a key\n---\n")
        self.assertNotIn("note", fm)

    def test_crlf_and_bom(self):
        fm = sck.parse_frontmatter('\ufeff---\r\nname: x\r\ndescription: "hi"\r\n---\r\nbody\r\n')
        self.assertEqual(fm["description"], "hi")

    def test_no_frontmatter_or_an_unclosed_one_is_empty(self):
        self.assertEqual(sck.parse_frontmatter("# Title\n\ndescription: not frontmatter\n"), {})
        self.assertEqual(sck.parse_frontmatter('---\ndescription: "never closed"\n\n# Title\n'), {})


class DescriptionLength(Fixture):
    def desc(self, text):
        self.add(skill=front(text) + "\n# Skill\n")
        return self.check()

    def test_over_1536_is_an_error_and_not_also_a_warning(self):
        rep = self.desc("a" * 1537)
        self.assertEqual(found(rep, "error"), {("description-too-long", "sk/SKILL.md")})
        self.assertEqual(found(rep, "warning"), set())

    def test_exactly_1536_is_only_a_warning(self):
        rep = self.desc("a" * 1536)
        self.assertEqual(found(rep, "error"), set())
        self.assertEqual(found(rep, "warning"), {("description-long", "sk/SKILL.md")})

    def test_over_500_warns(self):
        rep = self.desc("a" * 501)
        self.assertEqual(found(rep, "warning"), {("description-long", "sk/SKILL.md")})
        self.assertEqual(found(rep, "error"), set())

    def test_exactly_500_is_clean(self):
        rep = self.desc("a" * 500)
        self.assertEqual(rep.findings, [])

    def test_length_counts_the_decoded_value_not_the_source_text(self):
        # six escaped quotes are six characters, not twelve
        self.assertEqual(found(self.desc("a" * 1530 + '\\"' * 6), "error"), set())
        self.assertEqual(found(self.desc("a" * 1531 + '\\"' * 6), "error"),
                         {("description-too-long", "sk/SKILL.md")})

    def test_a_missing_description_is_reported_not_skipped(self):
        self.add(skill="---\nname: sk\n---\n\n# Skill\n")
        self.assertEqual(found(self.check(), "warning"), {("no-description", "sk/SKILL.md")})


class SkillLength(Fixture):
    def test_501_lines_is_an_error(self):
        self.add(skill=skill_md(lines=501))
        self.assertEqual(found(self.check(), "error"), {("skill-too-long", "sk/SKILL.md")})

    def test_500_lines_is_clean(self):
        self.add(skill=skill_md(lines=500))
        self.assertEqual(self.check().findings, [])

    def test_skill_md_needs_no_contents_list(self):
        # a 450-line SKILL.md loads whole, so the 100-line contents rule is for references only
        self.add(skill=skill_md(lines=450))
        self.assertEqual(self.check().findings, [])


class ContentsList(Fixture):
    def refs(self, text, rel="references/a.md"):
        self.add(refs={rel: text})
        return self.check()

    def test_over_100_lines_without_contents_is_an_error(self):
        rep = self.refs(reference(101))
        self.assertEqual(found(rep, "error"), {("no-contents", "sk/references/a.md")})

    def test_exactly_100_lines_needs_none(self):
        self.assertEqual(self.refs(reference(100)).findings, [])

    def test_contents_heading_in_the_first_40_lines_passes(self):
        for heading in ["## Contents", "## Table of Contents", "### contents", "## Contents:", "**Contents**"]:
            with self.subTest(heading=heading):
                self.assertEqual(self.refs(reference(150, heading)).findings, [])

    def test_window_edge_is_line_40(self):
        self.assertEqual(self.refs(reference(150, "## Contents", at=40)).findings, [])
        rep = self.refs(reference(150, "## Contents", at=41))
        self.assertEqual(found(rep, "error"), {("no-contents", "sk/references/a.md")})

    def test_a_heading_that_only_starts_with_contents_is_not_a_list(self):
        rep = self.refs(reference(150, "## Contents of the cache"))
        self.assertEqual(found(rep, "error"), {("no-contents", "sk/references/a.md")})

    def test_three_anchor_links_count_without_a_heading(self):
        links = ["- [One](#one)", "- [Two](#two)", "- [Three](#three)"]
        text = "\n".join(["# Reference", ""] + links + filler(150)) + "\n"
        self.assertEqual(self.refs(text).findings, [])

    def test_two_anchor_links_are_not_a_list(self):
        links = ["- [One](#one)", "- [Two](#two)"]
        text = "\n".join(["# Reference", ""] + links + filler(150)) + "\n"
        self.assertEqual(found(self.refs(text), "error"), {("no-contents", "sk/references/a.md")})

    def test_crlf_files_are_read_like_lf_files(self):
        self.assertEqual(self.refs(reference(150, "## Contents", newline="\r\n")).findings, [])
        rep = self.refs(reference(150, newline="\r\n"))
        self.assertEqual(found(rep, "error"), {("no-contents", "sk/references/a.md")})

    def test_only_markdown_files_are_references(self):
        self.add()
        write(self.root, "sk/data.txt", "\n".join(filler(600)))
        write(self.root, "sk/tool.py", "\n".join(filler(600)))
        rep = self.check()
        self.assertEqual((rep.findings, rep.references), ([], 0))

    def test_nested_folders_report_their_full_path(self):
        rep = self.refs(reference(101), rel="npc/briefs/a.md")
        self.assertEqual(found(rep, "error"), {("no-contents", "sk/npc/briefs/a.md")})


class Linking(Fixture):
    def refs_with_skill(self, skill_text, refs):
        self.add(skill=skill_text, refs=refs)
        return self.check()

    def test_unnamed_reference_is_a_warning_not_an_error(self):
        self.add(refs={"references/a.md": "# A\n"}, link=False)
        rep = self.check()
        self.assertEqual(found(rep, "warning"), {("unlinked-reference", "sk/references/a.md")})
        self.assertEqual(found(rep, "error"), set())

    def test_every_spelling_of_a_name_counts(self):
        spellings = {
            "plain path": "see references/a.md here",
            "backticks": "see `references/a.md`",
            "link": "see [A](references/a.md)",
            "dot slash and fragment": "see [A](./references/a.md#part)",
            "backslashes": "see references\\a.md",
            "repo path": "see .claude/skills/sk/references/a.md",
        }
        for label, mention in spellings.items():
            with self.subTest(label):
                text = skill_md(mentions=()) + "\n" + mention + "\n"
                rep = self.refs_with_skill(text, {"references/a.md": "# A\n"})
                self.assertEqual(rep.findings, [])

    def test_a_link_target_is_url_decoded(self):
        text = skill_md() + "\nsee [N](my%20notes.md)\n"
        self.assertEqual(self.refs_with_skill(text, {"my notes.md": "# N\n"}).findings, [])

    def test_a_file_at_the_skill_root_is_named_by_its_file_name(self):
        text = skill_md() + "\nRead glossary.md first.\n"
        self.assertEqual(self.refs_with_skill(text, {"glossary.md": "# G\n"}).findings, [])

    def test_a_name_inside_a_longer_name_does_not_count(self):
        # `data.md` and `my-a.md` both contain the text `a.md`; neither names a.md
        text = skill_md() + "\nsee data.md and my-a.md\n"
        rep = self.refs_with_skill(text, {"a.md": "# A\n"})
        self.assertEqual(found(rep, "warning"), {("unlinked-reference", "sk/a.md")})

    def test_a_placeholder_path_names_every_match_in_that_folder(self):
        refs = {"briefs/x.md": "# X\n", "briefs/y.md": "# Y\n", "other/z.md": "# Z\n",
                "briefs/sub/w.md": "# W\n"}
        for pattern in ["briefs/<npc>.md", "briefs/*.md", "briefs/{id}.md"]:
            with self.subTest(pattern=pattern):
                text = skill_md() + f"\nOne file per NPC: `{pattern}`.\n"
                rep = self.refs_with_skill(text, refs)
                self.assertEqual(found(rep, "warning"),
                                 {("unlinked-reference", "sk/other/z.md"),
                                  ("unlinked-reference", "sk/briefs/sub/w.md")})


class NestedReferences(Fixture):
    def test_a_file_reached_only_through_another_reference_warns(self):
        refs = {"references/a.md": "# A\n\nMore in [B](b.md).\n", "references/b.md": "# B\n"}
        self.add(skill=skill_md(mentions=["references/a.md"]), refs=refs)
        rep = self.check()
        self.assertEqual(found(rep, "warning"), {("nested-reference", "sk/references/b.md")})
        self.assertEqual(found(rep, "error"), set())

    def test_cross_links_between_directly_named_references_are_fine(self):
        refs = {"references/a.md": "# A\n\nSee [B](b.md).\n", "references/b.md": "# B\n"}
        self.add(refs=refs)
        self.assertEqual(self.check().findings, [])

    def test_a_link_back_to_skill_md_is_ignored(self):
        refs = {"references/a.md": "# A\n\nBack to [the skill](../SKILL.md) and SKILL.md.\n"}
        self.add(refs=refs)
        self.assertEqual(self.check().findings, [])

    def test_every_hop_past_the_first_warns(self):
        refs = {"a.md": "# A\n\n[B](b.md)\n", "b.md": "# B\n\n[C](c.md)\n", "c.md": "# C\n"}
        self.add(skill=skill_md(mentions=["a.md"]), refs=refs)
        self.assertEqual(found(self.check(), "warning"),
                         {("nested-reference", "sk/b.md"), ("nested-reference", "sk/c.md")})

    def test_relative_links_resolve_from_the_referencing_file(self):
        refs = {"references/a.md": "# A\n\nSee [N](../notes/n.md).\n", "notes/n.md": "# N\n"}
        self.add(skill=skill_md(mentions=["references/a.md"]), refs=refs)
        self.assertEqual(found(self.check(), "warning"), {("nested-reference", "sk/notes/n.md")})

    def test_a_link_written_from_the_skill_root_also_resolves(self):
        refs = {"references/a.md": "# A\n\nSee `notes/n.md`.\n", "notes/n.md": "# N\n"}
        self.add(skill=skill_md(mentions=["references/a.md"]), refs=refs)
        self.assertEqual(found(self.check(), "warning"), {("nested-reference", "sk/notes/n.md")})

    def test_two_files_that_only_name_each_other_are_unlinked(self):
        refs = {"b.md": "# B\n\n[C](c.md)\n", "c.md": "# C\n\n[B](b.md)\n"}
        self.add(refs=refs, link=False)
        self.assertEqual(found(self.check(), "warning"),
                         {("unlinked-reference", "sk/b.md"), ("unlinked-reference", "sk/c.md")})


class ScopeAndReport(Fixture):
    def test_counts_skills_and_reference_files(self):
        self.add("one", refs={"a.md": "# A\n"})
        self.add("two", refs={"b.md": "# B\n", "sub/c.md": "# C\n"})
        rep = self.check()
        self.assertEqual((rep.skills, rep.references), (2, 3))

    def test_every_skill_is_checked(self):
        self.add("one", skill=skill_md(lines=501))
        self.add("two", skill=skill_md(lines=501))
        self.assertEqual(found(self.check(), "error"),
                         {("skill-too-long", "one/SKILL.md"), ("skill-too-long", "two/SKILL.md")})

    def test_a_folder_without_skill_md_and_loose_files_are_not_skills(self):
        write(self.root, "notskill/notes.md", "\n".join(filler(300)))
        write(self.root, "_index.md", "\n".join(filler(300)))
        rep = self.check()
        self.assertEqual((rep.skills, rep.references, rep.findings), (0, 0, []))

    def test_optional_skills_are_checked_and_the_template_is_not(self):
        self.add("optional/one", skill=skill_md(lines=501))
        self.add("_template", skill=skill_md(lines=501))
        write(self.root, "optional/_draft/SKILL.md", skill_md(lines=501))
        rep = self.check()
        self.assertEqual(rep.skills, 1)
        self.assertEqual(found(rep, "error"), {("skill-too-long", "optional/one/SKILL.md")})

    def test_findings_sort_errors_first_then_by_path(self):
        self.add("b", skill=skill_md(lines=501))
        self.add("a", refs={"x.md": "# X\n"}, link=False)
        self.assertEqual([(f.severity, f.path) for f in self.check().findings],
                         [("error", "b/SKILL.md"), ("warning", "a/x.md")])

    def test_the_check_is_read_only(self):
        self.add(refs={"references/a.md": reference(150)})
        before = self.snapshot()
        self.check()
        self.assertEqual(self.snapshot(), before)

    def snapshot(self):
        out = {}
        for path in sorted(self.root.rglob("*")):
            if path.is_file():
                out[path.relative_to(self.root).as_posix()] = (
                    hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)
        return out


class CommandLine(Fixture):
    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sck.main(["--root", str(self.root), *args])
        return code, out.getvalue()

    def test_an_error_exits_1_and_names_the_file(self):
        self.add(refs={"references/a.md": reference(150)})
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("ERROR no-contents: sk/references/a.md", text)
        self.assertIn("1 error(s)", text)

    def test_warnings_alone_exit_0_and_are_printed(self):
        self.add(refs={"references/a.md": "# A\n"}, link=False)
        code, text = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("WARN unlinked-reference: sk/references/a.md", text)
        self.assertIn("0 error(s), 1 warning(s)", text)

    def test_a_clean_tree_exits_0(self):
        self.add()
        code, text = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("1 skill(s)", text)

    def test_json_output(self):
        self.add(refs={"references/a.md": reference(150)})
        code, text = self.run_main("--json")
        data = json.loads(text)
        self.assertEqual(code, 1)
        self.assertEqual((data["skills"], data["references"]), (1, 1))
        self.assertEqual([(e["code"], e["path"]) for e in data["errors"]],
                         [("no-contents", "sk/references/a.md")])
        self.assertEqual(data["warnings"], [])

    def test_a_missing_skills_folder_exits_2(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = sck.main(["--root", str(self.root / "nope")])
        self.assertEqual(code, 2)


class RealRepository(unittest.TestCase):
    def test_project_skills_have_no_shape_error(self):
        report = sck.check_skills(sck.SKILLS_ROOT)
        self.assertGreater(report.skills, 10, "positive control: the scan must find the real skills")
        on_disk = [p for p in sck.SKILLS_ROOT.rglob("*.md")
                   if p.name != "SKILL.md" and any((d / "SKILL.md").is_file() and not d.name.startswith("_")
                                                    for d in p.parents if sck.SKILLS_ROOT in d.parents)]
        self.assertEqual(report.references, len(on_disk), "every reference file of every skill is scanned")
        errors = [f"{f.code}: {f.path} - {f.why}" for f in report.findings if f.severity == "error"]
        self.assertEqual(errors, [], "skill shape errors; see .claude/docs/skill-authoring.md")


if __name__ == "__main__":
    unittest.main()
