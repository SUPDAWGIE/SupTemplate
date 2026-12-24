"""git_index_lock.py: the stale-lock verdict, and that only a provably stale lock moves."""
import io
import contextlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_index_lock as gil  # noqa: E402


def done(code, stdout):
    return subprocess.CompletedProcess([], code, stdout, "")


class Verdict(unittest.TestCase):
    def test_each_refusal_reason_alone(self):
        s = (100, 0)
        self.assertEqual(gil.verdict(None, None, [])[0], "none")
        self.assertEqual(gil.verdict(s, None, [])[0], "gone")
        self.assertEqual(gil.verdict(s, s, ["4242"])[0], "live")
        self.assertEqual(gil.verdict(s, (200, 0), [])[0], "live")       # mtime moved
        self.assertEqual(gil.verdict(s, (100, 7), [])[0], "live")       # size moved
        self.assertEqual(gil.verdict(s, s, [])[0], "stale")

    def test_an_unreadable_process_list_counts_as_live(self):
        for platform in ("win32", "linux", "darwin"):
            with self.subTest(platform=platform), mock.patch.object(gil.sys, "platform", platform), \
                    mock.patch.object(gil.subprocess, "run", side_effect=OSError("no process tool")):
                self.assertEqual(gil.git_processes(), ["unknown"])

    def test_a_failing_tasklist_counts_as_live(self):
        with mock.patch.object(gil.sys, "platform", "win32"), \
                mock.patch.object(gil.subprocess, "run", return_value=done(1, "")):
            self.assertEqual(gil.git_processes(), ["unknown"])

    def test_posix_reads_pgrep_then_falls_back_to_ps(self):
        with mock.patch.object(gil.sys, "platform", "linux"):
            with mock.patch.object(gil.subprocess, "run", return_value=done(0, "11\n12\n")):
                self.assertEqual(gil.git_processes(), ["11", "12"])
            with mock.patch.object(gil.subprocess, "run", return_value=done(1, "")):
                self.assertEqual(gil.git_processes(), [])
            listing = "  7 /usr/bin/git\n  8 git-lfs\n  9 bash\n"
            with mock.patch.object(gil.subprocess, "run",
                                   side_effect=[OSError("no pgrep"), done(0, listing)]):
                self.assertEqual(gil.git_processes(), ["7"])
            with mock.patch.object(gil.subprocess, "run", side_effect=[done(2, ""), done(1, "")]):
                self.assertEqual(gil.git_processes(), ["unknown"])


class ClearIfStale(unittest.TestCase):
    def run_main(self, git_pids):
        tmp = Path(tempfile.mkdtemp(prefix="gil_"))
        lock = tmp / "index.lock"
        lock.write_bytes(b"")
        out = io.StringIO()
        with mock.patch.object(gil, "lock_path", return_value=lock), \
                mock.patch.object(gil, "git_processes", return_value=git_pids), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = gil.main(["clear-if-stale", "--wait", "0", "--cwd", str(tmp)])
        return rc, lock, sorted(p.name for p in tmp.iterdir()), out.getvalue()

    def test_a_stale_lock_is_moved_aside_never_deleted(self):
        rc, lock, names, out = self.run_main([])
        self.assertEqual(rc, gil.EXIT_OK)
        self.assertFalse(lock.exists())
        self.assertEqual(len(names), 1)
        self.assertTrue(names[0].startswith("index.lock.stale-"))
        self.assertIn("record:", out)

    def test_a_running_git_leaves_the_lock_alone(self):
        rc, lock, names, _ = self.run_main(["4242"])
        self.assertEqual(rc, gil.EXIT_LIVE)
        self.assertTrue(lock.exists())
        self.assertEqual(names, ["index.lock"])


if __name__ == "__main__":
    unittest.main()
