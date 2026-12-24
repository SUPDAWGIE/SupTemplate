"""The batch-file CRLF hook, on real files in a temp dir, through its JSON entry point."""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bat_crlf_hook as hook  # noqa: E402


class BatCrlf(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="bat_crlf_"))

    def run_hook(self, path: Path) -> int:
        stdin = io.StringIO(json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(path)}}))
        with mock.patch.object(sys, "stdin", stdin):
            return hook.main()

    def test_an_lf_batch_file_becomes_crlf(self):
        bat = self.dir / "Run.bat"
        bat.write_bytes(b"@echo off\nrem one\r\necho two\n")
        self.assertEqual(self.run_hook(bat), 0)
        self.assertEqual(bat.read_bytes(), b"@echo off\r\nrem one\r\necho two\r\n")

    def test_a_crlf_batch_file_is_left_byte_identical(self):
        bat = self.dir / "Ok.bat"
        bat.write_bytes(b"@echo off\r\necho ok\r\n")
        before = bat.stat().st_mtime_ns
        self.run_hook(bat)
        self.assertEqual(bat.stat().st_mtime_ns, before)

    def test_an_lf_cmd_file_becomes_crlf_whatever_the_case(self):
        for name in ("wrap.cmd", "RUN.BAT"):
            f = self.dir / name
            f.write_bytes(b"a\nb\n")
            self.run_hook(f)
            self.assertEqual(f.read_bytes(), b"a\r\nb\r\n")

    def test_other_files_and_utf16_batch_files_are_not_touched(self):
        for name, raw in (("script.py", b"a\nb\n"), ("wide.cmd", "a\nb\n".encode("utf-16"))):
            f = self.dir / name
            f.write_bytes(raw)
            self.run_hook(f)
            self.assertEqual(f.read_bytes(), raw)

    def test_a_bad_payload_never_fails_the_tool_call(self):
        with mock.patch.object(sys, "stdin", io.StringIO("not json")):
            self.assertEqual(hook.main(), 0)

def _bash():
    for cand in (r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")):
        if cand and "system32" not in cand.lower() and Path(cand).exists():
            return cand
    return None


@unittest.skipUnless(_bash(), "no bash")
class Wrapper(unittest.TestCase):
    """.claude/hooks/bat-crlf.sh, the wiring that stays silent without python."""

    WRAPPER = (REPO / ".claude" / "hooks" / "bat-crlf.sh").as_posix()

    def run_wrapper(self, path: Path, env=None):
        payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(path)}})
        return subprocess.run([_bash(), self.WRAPPER], input=payload, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_it_converts_a_batch_file_and_ignores_the_rest(self):
        folder = Path(tempfile.mkdtemp(prefix="bat_wrap_"))
        for name, expected in (("a.cmd", b"x\r\n"), ("b.txt", b"x\n")):
            f = folder / name
            f.write_bytes(b"x\n")
            self.assertEqual(self.run_wrapper(f).returncode, 0)
            self.assertEqual(f.read_bytes(), expected)


if __name__ == "__main__":
    unittest.main()
