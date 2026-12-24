"""Teeth for the multi-run dashboard writer (run_state.py).

Stdlib only, no editor, no browser: every case repoints `run_state.BASE` at
a fresh temp dir, so nothing here can touch a live run under production/run-dashboard/.

The acceptance scenarios are named in the test names: 1 isolation, 3 finish-one,
4 same slug, 5 killed writer, 7 ambiguity refusal.

The pages' decision logic is executed under `node` when node is on PATH (the DECISIONS blocks
are sliced out by their markers), so "the page redirects / blocks / warns" is asserted by
running that code rather than by grepping for a substring. It skips cleanly without node.
The wait state's clock arithmetic lives there too: the CLI only records the
`waiting` / `waits` stamps, and the page is the one place that subtracts them.

Run from the repo root (stdlib unittest; pytest also runs it unchanged):
    python -m unittest discover -s extras/run-dashboard/tests -p "test_*.py"
After installation, point -s at tools/run_dashboard/tests instead.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parents[1]   # the folder holding run_state.py and the pages
MODULE_PATH = TOOL_DIR / "run_state.py"


def _load():
    spec = importlib.util.spec_from_file_location("run_state_under_test", MODULE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


class FakeProc:
    """A stand-in for the http.server child, so the race paths need no real socket."""

    def __init__(self, pid: int = 4242, alive: bool = True):
        self.pid = pid
        self._alive = alive
        self.terminated = False

    def poll(self):
        return None if self._alive else 1

    def terminate(self):
        self.terminated = True
        self._alive = False


class DashboardCase(unittest.TestCase):
    """Base: an empty dashboard tree in a temp dir, and a CLI driver over it."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "run-dashboard"

        patched = mock.patch.object(MOD, "BASE", self.base)
        patched.start()
        self.addCleanup(patched.stop)

        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("RUN_DASHBOARD_ID", None)
        # an agent shell exports its own session; a case that wants one sets it itself
        os.environ.pop("CLAUDE_CODE_SESSION_ID", None)

    def cmd(self, *argv) -> str:
        """Drive one CLI command through the real parser; return its stdout."""
        args = MOD.build_parser().parse_args([str(a) for a in argv])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            args.func(args)
        return buf.getvalue()

    def quiet(self, fn, *a, **kw):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            result = fn(*a, **kw)
        self._last_quiet = buf.getvalue()
        return result

    def start(self, slug: str, title: str | None = None) -> str:
        out = self.cmd("init", "--slug", slug, *(["--title", title] if title else []))
        line = next(l for l in out.splitlines() if l.startswith("RUN_ID="))
        return line.split("=", 1)[1].strip()

    def entry(self, run_id: str) -> dict:
        return MOD.entry_of(MOD.read_registry(), run_id)

    def write_legacy(self, finished: str | None = None) -> Path:
        legacy = MOD.state_path(None)
        legacy.parent.mkdir(parents=True, exist_ok=True)
        legacy.write_text("window.STATE =\n" + json.dumps({
            "slug": "old-run", "title": "old",
            "startedAt": "2026-08-20T10:00:00+03:00",
            "updatedAt": "2026-08-20T10:00:00+03:00", "finishedAt": finished,
            "stages": [{"id": s, "status": "pending"} for s in MOD.STAGE_IDS],
            "tasks": [],
        }) + "\n", encoding="utf-8")
        return legacy


class IdentityTests(DashboardCase):

    def test_init_mints_an_id_and_a_private_state_file(self):
        run_id = self.start("perkselect", "Perk Selection")
        self.assertTrue(run_id.startswith("perkselect--"))
        self.assertEqual(len(run_id.split("--")), 3)

        state = MOD.load(run_id)
        self.assertEqual(state["runId"], run_id)
        self.assertEqual(state["title"], "Perk Selection")
        self.assertEqual([r["runId"] for r in MOD.read_registry()["runs"]], [run_id])
        self.assertTrue((MOD.base() / "dashboard.html").exists())
        self.assertTrue((MOD.base() / "index.html").exists())

    def test_scenario4_same_slug_twice_gets_distinct_ids(self):
        a = self.start("perkselect")
        b = self.start("perkselect")
        self.assertNotEqual(a, b)
        self.assertTrue(MOD.state_path(a).exists())
        self.assertTrue(MOD.state_path(b).exists())
        self.assertEqual(len(MOD.read_registry()["runs"]), 2)

    def test_a_colliding_id_is_re_minted_not_shared(self):
        """Same slug, same second, same 4 hex digits: the loser must re-mint."""
        clash = "twin--20260820T120000--beef"
        unique = "twin--20260820T120000--f00d"
        with mock.patch.object(MOD, "mint_run_id", side_effect=[clash, clash, unique]):
            first = MOD.claim_run_dir("twin")
            second = MOD.claim_run_dir("twin")
        self.assertEqual(first, clash)
        self.assertEqual(second, unique)      # never handed the directory already claimed

    def test_bad_slug_is_refused(self):
        for slug in ("A", "BadSlug", "has_underscore", "x", "n" * 25, "", "with space"):
            with self.subTest(slug=slug):
                with self.assertRaises(SystemExit) as exc:
                    self.cmd("init", "--slug", slug)
                self.assertIn("[a-z0-9-]", str(exc.exception))

    def test_force_errors_with_a_pointer_to_the_per_run_model(self):
        with self.assertRaises(SystemExit) as exc:
            self.cmd("init", "--slug", "whatever", "--force")
        msg = str(exc.exception)
        self.assertIn("--force", msg)
        self.assertIn("run ID", msg)


class IsolationTests(DashboardCase):

    def test_scenario1_updating_one_run_leaves_the_other_byte_identical(self):
        a = self.start("run-a")
        b = self.start("run-b")
        before = MOD.state_path(b).read_bytes()

        self.cmd("stage", "implement", "--status", "active", "--run", a)
        self.cmd("task", "T1", "--title", "first", "--status", "in-progress", "--run", a)

        self.assertEqual(MOD.state_path(b).read_bytes(), before)
        self.assertEqual([t["id"] for t in MOD.load(a)["tasks"]], ["T1"])
        self.assertEqual(MOD.load(b)["tasks"], [])

    def test_scenario3_finishing_one_run_leaves_the_other_writable(self):
        a = self.start("run-a")
        b = self.start("run-b")

        self.cmd("finish", "--run", a)
        self.assertEqual(self.entry(a)["status"], "finished")
        self.assertEqual(self.entry(b)["status"], "active")

        self.cmd("task", "T9", "--status", "done")
        self.assertEqual([t["id"] for t in MOD.load(b)["tasks"]], ["T9"])

        with self.assertRaises(SystemExit) as exc:
            self.cmd("task", "T2", "--status", "done", "--run", a)
        self.assertIn("finished", str(exc.exception))
        self.assertEqual(MOD.load(a)["tasks"], [])

    def test_finish_twice_is_an_idempotent_no_op(self):
        a = self.start("run-a")
        self.cmd("finish", "--run", a)
        closed_at = self.entry(a)["finishedAt"]

        out = self.cmd("finish", "--run", a)
        self.assertIn("already finished", out)
        self.assertEqual(self.entry(a)["finishedAt"], closed_at)

    def test_finish_leaves_the_server_alone(self):
        """Resolution 2: finished runs stay reviewable; only `stop` stops the server."""
        a = self.start("run-a")
        MOD.pid_path().write_text("63100 999999\n", encoding="utf-8")
        self.cmd("finish", "--run", a)
        self.assertTrue(MOD.pid_path().exists())

    def test_finish_reconciles_a_registry_the_state_already_left_behind(self):
        """The half-closed shape: state says finished, registry still says active."""
        a = self.start("run-a")
        self.start("run-b")
        MOD.close_state(a)                              # state closed, registry untouched
        self.assertEqual(self.entry(a)["status"], "active")

        out = self.cmd("finish", "--run", a)
        self.assertIn("reconciled", out)
        self.assertEqual(self.entry(a)["status"], "finished")
        # and the half-closed run stops competing for --run-less writes
        self.cmd("task", "T1", "--status", "done")
        self.assertEqual([t["id"] for t in MOD.load(a)["tasks"]], [])

    def test_finish_that_cannot_mark_the_registry_says_so_and_stays_retryable(self):
        a = self.start("run-a")
        MOD.lock_path().write_text("someone-else\nheld\n", encoding="utf-8")
        with mock.patch.object(MOD, "LOCK_TIMEOUT", 0.05):
            with self.assertRaises(SystemExit) as exc:
                self.cmd("finish", "--run", a)
        msg = str(exc.exception)
        self.assertIn("finish --run %s" % a, msg)        # names the remedy
        self.assertIn(str(MOD.lock_path()), msg)         # and what is in the way
        self.assertIsNotNone(MOD.load(a)["finishedAt"])  # the state half did land
        self.assertEqual(self.entry(a)["status"], "active")

        MOD.lock_path().unlink()                          # remedy applied
        out = self.cmd("finish", "--run", a)
        self.assertIn("reconciled", out)
        self.assertEqual(self.entry(a)["status"], "finished")


class RoutingTests(DashboardCase):

    def test_scenario7_two_active_runs_and_no_run_flag_refuses_naming_both(self):
        a = self.start("run-a")
        b = self.start("run-b")
        with self.assertRaises(SystemExit) as exc:
            self.cmd("stage", "implement", "--status", "active")
        msg = str(exc.exception)
        self.assertIn(a, msg)
        self.assertIn(b, msg)
        self.assertIn("--run", msg)
        self.assertIn("RUN_DASHBOARD_ID", msg)
        self.assertTrue(all(s["status"] == "pending" for s in MOD.load(a)["stages"]))
        self.assertTrue(all(s["status"] == "pending" for s in MOD.load(b)["stages"]))

    def test_env_var_resolves_the_run(self):
        a = self.start("run-a")
        b = self.start("run-b")
        os.environ["RUN_DASHBOARD_ID"] = a
        self.cmd("set", "requirements.done", "4")
        self.assertEqual(MOD.load(a)["requirements"]["done"], 4)
        self.assertEqual(MOD.load(b)["requirements"]["done"], 0)

    def test_run_flag_beats_the_env_var(self):
        a = self.start("run-a")
        b = self.start("run-b")
        os.environ["RUN_DASHBOARD_ID"] = a
        self.cmd("set", "requirements.done", "7", "--run", b)
        self.assertEqual(MOD.load(b)["requirements"]["done"], 7)
        self.assertEqual(MOD.load(a)["requirements"]["done"], 0)

    def test_run_flag_accepts_an_unambiguous_slug(self):
        a = self.start("run-a")
        self.start("run-b")
        self.assertEqual(MOD.resolve_run("run-a"), a)

    def test_run_flag_refuses_an_ambiguous_slug(self):
        a = self.start("twin")
        b = self.start("twin")
        with self.assertRaises(SystemExit) as exc:
            MOD.resolve_run("twin")
        self.assertIn(a, str(exc.exception))
        self.assertIn(b, str(exc.exception))

    def test_unknown_run_id_is_named_not_guessed(self):
        self.start("run-a")
        with self.assertRaises(SystemExit) as exc:
            MOD.resolve_run("no-such-run--20260820T000000--dead")
        self.assertIn("no run", str(exc.exception))

    def test_set_walks_through_a_field_that_starts_out_null(self):
        """`tests` and `blind` are born None; setdefault used to die walking into them."""
        a = self.start("run-a")
        self.cmd("set", "tests.passed", "420", "--run", a)
        self.cmd("set", "tests.failed", "0", "--run", a)
        self.assertEqual(MOD.load(a)["tests"], {"passed": 420, "failed": 0})

    def test_stale_unfinished_runs_do_not_poison_resolution(self):
        old = self.start("run-old")
        fresh = self.start("run-new")
        self._age(old)

        self.assertEqual(MOD.resolve_run(None), fresh)

        self._age(fresh)
        with self.assertRaises(SystemExit) as exc:
            MOD.resolve_run(None)
        msg = str(exc.exception)
        self.assertIn("(stale?)", msg)
        self.assertIn(old, msg)

    def test_close_stale_marks_abandoned_runs_finished(self):
        old = self.start("run-old")
        fresh = self.start("run-new")
        self._age(old)
        # staleness reads the later of the registry and the state clock (a registry touch
        # is soft and can be lost), so an abandoned run is old in both
        state = MOD.load(old)
        state["updatedAt"] = "2020-01-01T00:00:00+02:00"
        MOD._write_js(MOD.state_path(old), "STATE", state)

        self.cmd("prune", "--close-stale", "24")
        self.assertEqual(self.entry(old)["status"], "finished")
        self.assertEqual(self.entry(fresh)["status"], "active")
        self.assertIsNotNone(MOD.load(old)["finishedAt"])

    def _age(self, run_id: str) -> None:
        def age(reg):
            MOD.entry_of(reg, run_id)["updatedAt"] = "2020-01-01T00:00:00+02:00"
        MOD.edit_registry(age)


class LegacyFallbackTests(DashboardCase):

    def test_legacy_singleton_is_written_only_with_an_empty_registry(self):
        legacy = self.write_legacy()

        self.assertIsNone(self.quiet(MOD.resolve_run, None))
        self.assertIn("legacy singleton", self._last_quiet)

        self.cmd("stage", "design", "--status", "active")
        state = json.loads(legacy.read_text(encoding="utf-8").partition("=")[2])
        self.assertEqual(state["stages"][2]["status"], "active")
        self.assertFalse(MOD.registry_path().exists())

    def test_a_live_legacy_session_never_silently_adopts_a_new_run(self):
        """The swap one level up: shell A writes the singleton, shell B inits a run."""
        self.write_legacy()
        b = self.start("run-b")

        with self.assertRaises(SystemExit) as exc:
            MOD.resolve_run(None)
        msg = str(exc.exception)
        self.assertIn(str(MOD.state_path(None)), msg)   # names the singleton
        self.assertIn(b, msg)                           # and the run it refused to adopt

        # a --run-less write is refused outright, so B's telemetry stays B's
        with self.assertRaises(SystemExit):
            self.cmd("task", "T1", "--status", "done")
        self.assertEqual(MOD.load(b)["tasks"], [])

    def test_a_closed_legacy_singleton_stops_blocking(self):
        self.write_legacy(finished="2026-08-20T11:00:00+03:00")
        b = self.start("run-b")
        self.assertEqual(MOD.resolve_run(None), b)

    def test_no_runs_and_no_legacy_state_is_a_clean_refusal(self):
        with self.assertRaises(SystemExit) as exc:
            MOD.resolve_run(None)
        self.assertIn("init", str(exc.exception))


class AtomicWriteTests(DashboardCase):
    """Finding: the old scenario-5 test passed even with atomicity removed."""

    def test_a_writer_killed_between_tmp_and_replace_loses_nothing(self):
        a = self.start("run-a")
        self.cmd("task", "T1", "--status", "done", "--run", a)
        good = MOD.state_path(a).read_bytes()

        # kill the process exactly where the rename would have happened
        with mock.patch.object(Path, "replace", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.cmd("task", "T2", "--status", "done", "--run", a)

        self.assertEqual(MOD.state_path(a).read_bytes(), good)   # untouched
        self.assertEqual([t["id"] for t in MOD.load(a)["tasks"]], ["T1"])
        self.cmd("task", "T2", "--status", "done", "--run", a)   # and writes resume
        self.assertEqual([t["id"] for t in MOD.load(a)["tasks"]], ["T1", "T2"])

    def test_the_polled_file_is_never_opened_for_writing_directly(self):
        """Behavioural, not textual: a direct write to state.js fails this."""
        a = self.start("run-a")
        target = MOD.state_path(a)
        written: list[str] = []
        renamed: list[tuple[str, str]] = []
        real_write, real_replace = Path.write_text, Path.replace

        def spy_write(self, *a, **kw):
            written.append(str(self))
            return real_write(self, *a, **kw)

        def spy_replace(self, other):
            renamed.append((str(self), str(other)))
            return real_replace(self, other)

        with mock.patch.object(Path, "write_text", spy_write), \
             mock.patch.object(Path, "replace", spy_replace):
            self.cmd("task", "T1", "--status", "done", "--run", a)

        self.assertNotIn(str(target), written)
        self.assertIn(str(target) + ".tmp", written)
        self.assertIn((str(target) + ".tmp", str(target)), renamed)

    def test_scenario5_a_stray_tmp_never_confuses_a_reader(self):
        a = self.start("run-a")
        b = self.start("run-b")
        self.cmd("task", "T1", "--status", "done", "--run", a)
        MOD.state_path(a).with_name("state.js.tmp").write_text(
            'window.STATE =\n{"runId": "half', encoding="utf-8")

        self.assertEqual(MOD.load(a)["runId"], a)
        self.assertEqual(MOD.load(b)["runId"], b)


class RegistryLockTests(DashboardCase):

    def test_stale_lock_is_reaped(self):
        self.start("run-a")
        lock = MOD.lock_path()
        lock.write_text("dead-holder\nheld\n", encoding="utf-8")
        old = time.time() - (MOD.LOCK_STALE + 10)
        os.utime(lock, (old, old))

        started = time.monotonic()
        self.cmd("prune")
        self.assertLess(time.monotonic() - started, MOD.LOCK_TIMEOUT)
        self.assertFalse(lock.exists())

    def test_a_lock_that_changed_hands_is_put_back_not_broken(self):
        """Reap by identity: renaming away whatever is there breaks a live holder."""
        self.start("run-a")
        lock = MOD.lock_path()
        lock.write_text("live-holder\nfresh\n", encoding="utf-8")

        self.assertFalse(MOD._reap_stale(lock, "the-dead-one-i-observed"))
        self.assertTrue(lock.exists())
        self.assertEqual(MOD._lock_holder(lock), "live-holder")
        self.assertEqual(list(lock.parent.glob(lock.name + ".stale-*")), [])
        lock.unlink()

    def test_release_only_releases_our_own_lock(self):
        self.start("run-a")
        token = MOD._acquire_lock()
        MOD.lock_path().write_text("somebody-else\ntook-over\n", encoding="utf-8")

        out = self.quiet(MOD._release_lock, token)
        self.assertIn("warning", self._last_quiet)
        self.assertTrue(MOD.lock_path().exists())          # not ours to free
        self.assertEqual(MOD._lock_holder(MOD.lock_path()), "somebody-else")
        MOD.lock_path().unlink()

    def test_lock_timeout_names_the_lock_and_the_holder(self):
        self.start("run-a")
        MOD.lock_path().write_text("pid-1234-abcd\nfresh\n", encoding="utf-8")
        with self.assertRaises(MOD.LockBusy) as exc:
            MOD._acquire_lock(timeout=0.2)
        msg = str(exc.exception)
        self.assertIn(str(MOD.lock_path()), msg)
        self.assertIn("pid-1234-abcd", msg)
        MOD.lock_path().unlink()

    def test_a_lost_lock_never_loses_a_state_write(self):
        a = self.start("run-a")
        MOD.lock_path().write_text("someone\nfresh\n", encoding="utf-8")
        with mock.patch.object(MOD, "LOCK_TIMEOUT", 0.05):
            out = self.cmd("task", "T1", "--status", "done", "--run", a)
        self.assertIn("warning", out)
        self.assertEqual([t["id"] for t in MOD.load(a)["tasks"]], ["T1"])
        MOD.lock_path().unlink()

    def test_prune_does_not_hold_the_lock_while_deleting(self):
        """rmtree can outlive LOCK_STALE; holding the lock through it invites a reap."""
        ids = [self.start("run-%d" % n) for n in range(2)]
        for run_id in ids:
            self.cmd("finish", "--run", run_id)

        held_during_delete = []
        real_rmtree = shutil.rmtree

        def spy(path, *a, **kw):
            held_during_delete.append(MOD.lock_path().exists())
            return real_rmtree(path, *a, **kw)

        with mock.patch.object(shutil, "rmtree", spy):
            self.cmd("prune", "--keep", "0")

        self.assertTrue(held_during_delete, "no deletion happened; the test proved nothing")
        self.assertNotIn(True, held_during_delete)


class RetentionTests(DashboardCase):

    def test_prune_keeps_the_newest_finished_runs_and_never_live_ones(self):
        ids = [self.start("run-%d" % n) for n in range(4)]
        for run_id in ids[:3]:
            self.cmd("finish", "--run", run_id)

        self.cmd("prune", "--keep", "1")
        left = {r["runId"] for r in MOD.read_registry()["runs"]}
        self.assertIn(ids[3], left)
        self.assertIn(ids[2], left)
        self.assertNotIn(ids[0], left)
        self.assertNotIn(ids[1], left)
        self.assertFalse(MOD.run_dir(ids[0]).exists())
        self.assertTrue(MOD.state_path(ids[3]).exists())

    def test_prune_default_follows_the_constant_at_call_time(self):
        """A default bound in the signature or the parser freezes it at import."""
        ids = [self.start("run-%d" % n) for n in range(3)]
        for run_id in ids:
            self.cmd("finish", "--run", run_id)
        with mock.patch.object(MOD, "KEEP_FINISHED", 1):
            self.cmd("prune")
        self.assertEqual(len(MOD.read_registry()["runs"]), 1)
        self.assertIn(ids[2], {r["runId"] for r in MOD.read_registry()["runs"]})

    def test_init_auto_prunes_beyond_the_retention_bound(self):
        with mock.patch.object(MOD, "KEEP_FINISHED", 2):
            ids = [self.start("run-%d" % n) for n in range(4)]
            for run_id in ids:
                self.cmd("finish", "--run", run_id)
            self.start("run-last")
        left = {r["runId"] for r in MOD.read_registry()["runs"]}
        self.assertEqual(len([r for r in MOD.read_registry()["runs"]
                              if r["status"] == "finished"]), 2)
        self.assertIn(ids[3], left)
        self.assertNotIn(ids[0], left)


class TemplateCopyTests(DashboardCase):

    def test_templates_arrive_by_replace_never_truncating_a_live_page(self):
        copied: list[str] = []
        real_copy = shutil.copyfile

        def spy(src, dst, *a, **kw):
            copied.append(str(dst))
            return real_copy(src, dst, *a, **kw)

        with mock.patch.object(shutil, "copyfile", spy):
            self.start("run-a")

        self.assertTrue(copied)
        for dst in copied:
            self.assertTrue(dst.endswith(".tmp"), f"copied straight onto {dst}")
        self.assertTrue((MOD.base() / "dashboard.html").exists())

    def test_a_page_that_cannot_be_refreshed_does_not_lose_the_run(self):
        self.start("run-a")
        keep = (MOD.base() / "dashboard.html").read_bytes()

        with mock.patch.object(shutil, "copyfile", side_effect=OSError("locked")):
            out = self.cmd("init", "--slug", "run-b")

        self.assertIn("warning", out)
        self.assertIn("RUN_ID=", out)
        self.assertEqual((MOD.base() / "dashboard.html").read_bytes(), keep)
        self.assertEqual(len(MOD.read_registry()["runs"]), 2)


class ServerIdentityTests(DashboardCase):
    """Scenario 6, minus the socket: a pid is trusted only after an identity probe."""

    def _pid_file(self, port=63100, pid=999999):
        MOD.base().mkdir(parents=True, exist_ok=True)
        MOD.pid_path().write_text(f"{port} {pid}\n", encoding="utf-8")

    def test_dead_pid_file_is_deleted_not_trusted(self):
        self._pid_file()
        with mock.patch.object(MOD, "_process_alive", return_value=False):
            self.assertIsNone(MOD.live_server())
        self.assertFalse(MOD.pid_path().exists())

    def test_foreign_server_on_the_port_is_not_adopted(self):
        self._pid_file()
        with mock.patch.object(MOD, "_process_alive", return_value=True), \
             mock.patch.object(MOD, "_probe_whoami", return_value={"repo": "D:/somebody/else"}):
            self.assertIsNone(MOD.live_server())
        self.assertFalse(MOD.pid_path().exists())

    def test_our_own_server_is_reused(self):
        self._pid_file()
        with mock.patch.object(MOD, "_process_alive", return_value=True), \
             mock.patch.object(MOD, "_probe_whoami", return_value={"repo": str(MOD.REPO)}):
            self.assertEqual(MOD.live_server(), 63100)

    def test_stop_never_kills_a_pid_it_cannot_verify(self):
        """A recycled PID after a reboot is somebody else's process."""
        self._pid_file(pid=4321)
        killed = []
        with mock.patch.object(MOD, "_process_alive", return_value=True), \
             mock.patch.object(MOD, "_probe_whoami", return_value={"repo": "D:/elsewhere"}), \
             mock.patch.object(MOD.subprocess, "run", side_effect=lambda *a, **k: killed.append(a)):
            out = self.cmd("stop")
        self.assertEqual(killed, [])
        self.assertIn("no verified", out)
        self.assertFalse(MOD.pid_path().exists())

    def test_stop_kills_our_own_server(self):
        self._pid_file(pid=4321)
        killed = []
        with mock.patch.object(MOD, "_process_alive", return_value=True), \
             mock.patch.object(MOD, "_probe_whoami", return_value={"repo": str(MOD.REPO)}), \
             mock.patch.object(MOD.subprocess, "run", side_effect=lambda *a, **k: killed.append(a)):
            self.cmd("stop")
        self.assertEqual(len(killed), 1)
        self.assertIn("4321", " ".join(str(x) for x in killed[0][0]))
        self.assertFalse(MOD.pid_path().exists())

    def test_serve_restamps_a_pid_file_lost_to_a_transient_probe(self):
        """A timed-out probe deletes serve.pid; reuse must put it back or stop is blind."""
        MOD.base().mkdir(parents=True, exist_ok=True)
        who = {"repo": str(MOD.REPO), "port": 63100, "pid": 5150}
        with mock.patch.object(MOD, "_port_free", return_value=False), \
             mock.patch.object(MOD, "_probe_whoami", return_value=who):
            out = self.cmd("serve")
        self.assertIn("reusing", out)
        self.assertEqual(MOD.read_pid_file(), (63100, 5150))

    def test_serve_does_not_stamp_a_pid_that_lost_the_bind_race(self):
        dead = FakeProc(alive=False)
        with mock.patch.object(MOD, "_port_free", return_value=True), \
             mock.patch.object(MOD.subprocess, "Popen", return_value=dead), \
             mock.patch.object(MOD, "_probe_whoami", return_value=None):
            with self.assertRaises(SystemExit) as exc:
                self.cmd("serve")
        self.assertIn("could not start", str(exc.exception))
        self.assertFalse(MOD.pid_path().exists())

    def test_serve_adopts_the_winner_when_it_loses_the_race(self):
        dead = FakeProc(alive=False)
        who = {"repo": str(MOD.REPO), "port": 63100, "pid": 7777}
        with mock.patch.object(MOD, "_port_free", return_value=True), \
             mock.patch.object(MOD.subprocess, "Popen", return_value=dead), \
             mock.patch.object(MOD, "_probe_whoami", return_value=who):
            out = self.cmd("serve")
        self.assertIn("won the race", out)
        self.assertEqual(MOD.read_pid_file(), (63100, 7777))

    def test_serve_stamps_only_after_the_child_answers(self):
        alive = FakeProc(pid=2468)
        with mock.patch.object(MOD, "_port_free", return_value=True), \
             mock.patch.object(MOD.subprocess, "Popen", return_value=alive), \
             mock.patch.object(MOD, "_serving", return_value=True), \
             mock.patch.object(MOD, "_probe_whoami", return_value={"repo": str(MOD.REPO)}):
            out = self.cmd("serve")
        self.assertIn("http://localhost:63100/index.html", out)
        self.assertEqual(MOD.read_pid_file(), (63100, 2468))
        who = json.loads(MOD.whoami_path().read_text(encoding="utf-8"))
        self.assertEqual(who["pid"], 2468)
        self.assertEqual(who["repo"], str(MOD.REPO))

    def test_init_prints_the_url_only_when_a_server_is_verified(self):
        with mock.patch.object(MOD, "live_server", return_value=None):
            out = self.cmd("init", "--slug", "run-a")
        self.assertIn("RUN_ID=", out)
        self.assertNotIn("http://", out)
        self.assertIn("serve", out)

        with mock.patch.object(MOD, "live_server", return_value=63100):
            out = self.cmd("init", "--slug", "run-b")
        run_id = next(l for l in out.splitlines() if l.startswith("RUN_ID=")).split("=", 1)[1]
        self.assertIn("http://localhost:63100/dashboard.html?run=" + run_id, out)


class EchoTests(DashboardCase):
    """Feedback 4.3: task / set / stage succeeded in SILENCE, so a mistyped command was
    indistinguishable from a working one. One short ASCII line per mutating call - and the
    already-parsed lines of init / list / finish stay exactly as they were."""

    def test_task_echoes_its_new_status(self):
        run_id = self.start("echo")
        out = self.cmd("task", "T05", "--status", "in-progress", "--run", run_id)
        self.assertEqual(out.strip(), "task T05 -> in-progress")

    def test_task_without_status_still_confirms(self):
        run_id = self.start("echo")
        out = self.cmd("task", "T01", "--title", "First", "--run", run_id)
        self.assertEqual(out.strip(), "task T01 -> pending")

    def test_set_echoes_path_and_value(self):
        run_id = self.start("echo")
        out = self.cmd("set", "requirements.done", "9", "--run", run_id)
        self.assertEqual(out.strip(), "set requirements.done -> 9")

    def test_stage_echoes_its_new_status(self):
        run_id = self.start("echo")
        out = self.cmd("stage", "implement", "--status", "active", "--run", run_id)
        self.assertEqual(out.strip(), "stage implement -> active")

    def test_echo_is_ascii_and_single_line(self):
        run_id = self.start("echo")
        out = self.cmd("set", "title", "a" * 200 + "\né", "--run", run_id)
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertTrue(out.isascii(), out)
        self.assertTrue(out.strip().endswith("..."))

    def test_the_parsed_lines_of_other_commands_are_unchanged(self):
        run_id = self.start("echo")
        self.assertTrue(MOD.state_path(run_id).exists())
        out = self.cmd("list")
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertIn(run_id, out)
        fin = self.cmd("finish", "--run", run_id)
        self.assertEqual(fin.strip(), f"run {run_id} closed; clocks stopped")


class WaitStateTests(DashboardCase):
    """`ask` marks the run as waiting for the owner, `answered` closes the wait into
    `waits`, and any later stage, task or finish closes a wait nobody answered - otherwise
    one forgotten `answered` would stop the page's clocks for good.

    The closing cases open their wait through `set`, which predates `ask`, so each one
    can only fail on the closing half it exists to check."""

    T0 = "2026-10-19T12:00:00+03:00"
    T1 = "2026-10-19T12:05:00+03:00"
    T2 = "2026-10-19T12:09:00+03:00"

    def at(self, stamp: str):
        """Freeze the module clock: every stamp a command writes is `stamp`."""
        return mock.patch.object(MOD, "now", return_value=stamp)

    def open_wait(self, run_id: str, kind: str = "plan", note: str = "plan in chat") -> None:
        value = json.dumps({"kind": kind, "note": note, "since": self.T0})
        with self.at(self.T0):
            self.cmd("set", "waiting", value, "--run", run_id)

    def test_ask_sets_waiting(self):
        run_id = self.start("wait")
        with self.at(self.T0):
            out = self.cmd("ask", "plan", "--note", "plan in chat", "--run", run_id)
        self.assertEqual(out.strip(), "ask -> plan")
        state = MOD.load(run_id)
        self.assertEqual(state["waiting"],
                         {"kind": "plan", "note": "plan in chat", "since": self.T0})
        self.assertEqual(state["waits"], [])

    def test_ask_refuses_an_unknown_kind_and_names_the_five(self):
        run_id = self.start("wait")
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            self.cmd("ask", "lunch", "--run", run_id)
        for kind in ("briefing", "plan", "action", "stop", "other"):
            self.assertIn(kind, err.getvalue())
        self.assertIsNone(MOD.load(run_id).get("waiting"))

    def test_answered_closes_the_wait_and_records_the_interval(self):
        run_id = self.start("wait")
        self.open_wait(run_id)
        with self.at(self.T1):
            out = self.cmd("answered", "--run", run_id)
        self.assertEqual(out.strip(), "answered -> plan")
        state = MOD.load(run_id)
        self.assertIsNone(state["waiting"])
        self.assertEqual(state["waits"], [{"kind": "plan", "note": "plan in chat",
                                           "since": self.T0, "until": self.T1,
                                           "closedBy": "answered"}])

    def test_answered_with_nothing_open_writes_nothing(self):
        run_id = self.start("wait")
        before = MOD.state_path(run_id).read_bytes()
        out = self.cmd("answered", "--run", run_id)
        self.assertIn("nothing was waiting", out)
        self.assertEqual(MOD.state_path(run_id).read_bytes(), before)

    def test_a_later_stage_event_closes_an_open_wait(self):
        run_id = self.start("wait")
        self.open_wait(run_id)
        with self.at(self.T2):
            out = self.cmd("stage", "implement", "--status", "active", "--run", run_id)
        self.assertEqual(out.splitlines(), ["stage implement -> active", "wait closed -> plan"])
        state = MOD.load(run_id)
        self.assertIsNone(state["waiting"])
        self.assertEqual([(w["since"], w["until"], w["closedBy"]) for w in state["waits"]],
                         [(self.T0, self.T2, "stage implement")])

    def test_a_later_task_event_closes_an_open_wait(self):
        run_id = self.start("wait")
        self.open_wait(run_id, kind="action")
        with self.at(self.T2):
            self.cmd("task", "04", "--status", "done", "--run", run_id)
        state = MOD.load(run_id)
        self.assertIsNone(state["waiting"])
        self.assertEqual([(w["kind"], w["until"], w["closedBy"]) for w in state["waits"]],
                         [("action", self.T2, "task 04")])

    def test_finish_closes_an_open_wait_at_the_finish_stamp(self):
        run_id = self.start("wait")
        self.open_wait(run_id, kind="stop")
        with self.at(self.T2):
            self.cmd("finish", "--run", run_id)
        state = MOD.load(run_id)
        self.assertIsNone(state["waiting"])
        self.assertEqual([(w["kind"], w["until"], w["closedBy"]) for w in state["waits"]],
                         [("stop", state["finishedAt"], "finish")])

    def test_asking_the_same_kind_again_keeps_the_first_since(self):
        """A second briefing round is one continuous wait, not a restarted clock."""
        run_id = self.start("wait")
        with self.at(self.T0):
            self.cmd("ask", "briefing", "--note", "round 1", "--run", run_id)
        with self.at(self.T1):
            self.cmd("ask", "briefing", "--note", "round 2", "--run", run_id)
        state = MOD.load(run_id)
        self.assertEqual(state["waiting"],
                         {"kind": "briefing", "note": "round 2", "since": self.T0})
        self.assertEqual(state["waits"], [])

    def test_asking_another_kind_closes_the_first_wait(self):
        run_id = self.start("wait")
        with self.at(self.T0):
            self.cmd("ask", "plan", "--run", run_id)
        with self.at(self.T1):
            self.cmd("ask", "action", "--note", "approve the push", "--run", run_id)
        state = MOD.load(run_id)
        self.assertEqual(state["waiting"],
                         {"kind": "action", "note": "approve the push", "since": self.T1})
        self.assertEqual([(w["kind"], w["since"], w["until"], w["closedBy"])
                          for w in state["waits"]], [("plan", self.T0, self.T1, "ask")])

    def test_the_registry_shows_the_open_wait_and_drops_it_when_answered(self):
        """The run list reads only registry.js, so the wait has to be visible there."""
        run_id = self.start("wait")
        with self.at(self.T0):
            self.cmd("ask", "plan", "--note", "plan in chat", "--run", run_id)
        self.assertEqual(self.entry(run_id)["waiting"], {"kind": "plan", "since": self.T0})
        with self.at(self.T1):
            self.cmd("answered", "--run", run_id)
        self.assertNotIn("waiting", self.entry(run_id))

    def test_a_hand_written_empty_wait_is_cleared_by_the_next_event(self):
        """The page shows no wait for {}, so the writer must not keep one it cannot close."""
        run_id = self.start("wait")
        with self.at(self.T0):
            self.cmd("set", "waiting", "{}", "--run", run_id)
        with self.at(self.T1):
            out = self.cmd("stage", "implement", "--status", "active", "--run", run_id)
        self.assertEqual(out.strip(), "stage implement -> active")    # no interval recorded
        state = MOD.load(run_id)
        self.assertIsNone(state["waiting"])
        self.assertEqual(state["waits"], [])
        self.assertNotIn("waiting", self.entry(run_id))

    def test_a_finished_run_refuses_ask(self):
        run_id = self.start("wait")
        self.cmd("finish", "--run", run_id)
        with self.assertRaises(SystemExit) as exc:
            self.cmd("ask", "plan", "--run", run_id)
        self.assertIn("finished", str(exc.exception))


class SessionIdTests(DashboardCase):
    """Session tooling finds its own session's run by the `sessionId` init stores."""

    def test_init_stores_the_session_id_from_the_environment(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "0f3c9a52-session"
        run_id = self.start("sess")
        self.assertEqual(MOD.load(run_id)["sessionId"], "0f3c9a52-session")
        self.assertEqual(self.entry(run_id)["sessionId"], "0f3c9a52-session")

    def test_init_outside_claude_code_stores_none(self):
        run_id = self.start("sess")
        self.assertIsNone(MOD.load(run_id)["sessionId"])
        self.assertIsNone(self.entry(run_id)["sessionId"])

    def test_set_session_id_leaves_the_registry_behind(self):
        # Why `adopt` exists: `set` writes only the state, and session tooling reads the registry.
        os.environ["CLAUDE_CODE_SESSION_ID"] = "old-session"
        run_id = self.start("sess")
        self.cmd("set", "sessionId", "new-session", "--run", run_id)
        self.assertEqual(MOD.load(run_id)["sessionId"], "new-session")
        self.assertEqual(self.entry(run_id)["sessionId"], "old-session")


class AdoptTests(DashboardCase):
    """A session that continues another session's run (after a handoff) becomes its owner."""

    def test_adopt_moves_the_run_to_this_session_in_the_state_and_the_registry(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "old-session"
        run_id = self.start("sess")
        other = self.start("other")
        before_other = MOD.state_path(other).read_bytes()
        os.environ["CLAUDE_CODE_SESSION_ID"] = "new-session"
        out = self.cmd("adopt", "--run", run_id)
        self.assertEqual(MOD.load(run_id)["sessionId"], "new-session")
        self.assertEqual(self.entry(run_id)["sessionId"], "new-session")
        self.assertIn("new-session", out)
        self.assertIn("old-session", out)
        # the other run is not touched
        self.assertEqual(self.entry(other)["sessionId"], "old-session")
        self.assertEqual(MOD.state_path(other).read_bytes(), before_other)

    def test_adopt_stamps_both_updated_at_with_one_time(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "old-session"
        run_id = self.start("sess")
        os.environ["CLAUDE_CODE_SESSION_ID"] = "new-session"
        self.cmd("adopt", "--run", run_id)
        self.assertEqual(MOD.load(run_id)["updatedAt"], self.entry(run_id)["updatedAt"])

    def test_adopt_outside_claude_code_refuses_and_changes_nothing(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "old-session"
        run_id = self.start("sess")
        os.environ.pop("CLAUDE_CODE_SESSION_ID")
        before_state = MOD.state_path(run_id).read_bytes()
        before_registry = MOD.registry_path().read_bytes()
        with self.assertRaises(SystemExit) as raised:
            self.cmd("adopt", "--run", run_id)
        self.assertIn("CLAUDE_CODE_SESSION_ID", str(raised.exception.code))
        self.assertEqual(MOD.state_path(run_id).read_bytes(), before_state)
        self.assertEqual(MOD.registry_path().read_bytes(), before_registry)

    def test_adopt_of_a_finished_run_refuses(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "old-session"
        run_id = self.start("sess")
        self.cmd("finish", "--run", run_id)
        os.environ["CLAUDE_CODE_SESSION_ID"] = "new-session"
        with self.assertRaises(SystemExit) as raised:
            self.cmd("adopt", "--run", run_id)
        self.assertIn("finished", str(raised.exception.code))
        self.assertEqual(self.entry(run_id)["sessionId"], "old-session")

    def test_adopt_refuses_a_run_finished_between_its_check_and_its_write(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "old-session"
        run_id = self.start("sess")
        os.environ["CLAUDE_CODE_SESSION_ID"] = "new-session"
        real_guard = MOD.guard_writable

        def finished_right_after(run):
            real_guard(run)
            # another session finishes the run after the early check, before adopt takes the lock
            self.quiet(MOD.close_state, run)
            self.quiet(MOD.mark_finished, run, None)

        with mock.patch.object(MOD, "guard_writable", finished_right_after):
            with self.assertRaises(SystemExit) as raised:
                self.cmd("adopt", "--run", run_id)
        self.assertIn("finished", str(raised.exception.code))
        self.assertEqual(MOD.load(run_id)["sessionId"], "old-session")
        self.assertEqual(self.entry(run_id)["sessionId"], "old-session")

    def test_adopt_of_an_unknown_run_refuses(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "new-session"
        self.start("sess")
        with self.assertRaises(SystemExit) as raised:
            self.cmd("adopt", "--run", "nope--20261023T000000--ab12")
        self.assertIn("no run", str(raised.exception.code))

    def test_adopt_waits_for_the_registry_lock_and_names_it(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "old-session"
        run_id = self.start("sess")
        os.environ["CLAUDE_CODE_SESSION_ID"] = "new-session"
        MOD.lock_path().write_text("someone-else", encoding="utf-8")
        with mock.patch.object(MOD, "LOCK_TIMEOUT", 0.2):
            with self.assertRaises(SystemExit) as raised:
                self.cmd("adopt", "--run", run_id)
        self.assertIn("registry lock", str(raised.exception.code))
        # nothing moved: the state is written under the same lock as the registry
        self.assertEqual(MOD.load(run_id)["sessionId"], "old-session")
        self.assertEqual(self.entry(run_id)["sessionId"], "old-session")


class StageConsistencyTests(DashboardCase):
    """The stage ribbon matches what happened: a run
    that moved past a stage skipped it, and `finish` leaves no stage waiting."""

    def statuses(self, run_id: str) -> dict:
        return {s["id"]: s["status"] for s in MOD.load(run_id)["stages"]}

    def test_moving_a_stage_skips_every_earlier_pending_stage(self):
        run_id = self.start("skip")
        self.cmd("stage", "context", "--status", "done", "--run", run_id)
        self.cmd("stage", "design", "--status", "active", "--run", run_id)
        got = self.statuses(run_id)
        self.assertEqual(got["context"], "done")          # touched stages keep their status
        self.assertEqual(got["interview"], "skipped")     # the run moved past it
        self.assertEqual(got["design"], "active")
        for later in ("clarify", "contract", "taskmap", "implement", "review", "ship"):
            self.assertEqual(got[later], "pending", later)  # the road ahead is untouched

    def test_a_done_stage_skips_too_and_never_rewrites_a_finished_one(self):
        run_id = self.start("skip")
        self.cmd("stage", "context", "--status", "failed", "--run", run_id)
        self.cmd("stage", "implement", "--status", "done", "--run", run_id)
        got = self.statuses(run_id)
        self.assertEqual(got["context"], "failed")
        for skipped in ("interview", "design", "clarify", "contract", "taskmap"):
            self.assertEqual(got[skipped], "skipped", skipped)
        self.assertEqual(got["implement"], "done")
        self.assertEqual(got["review"], "pending")

    def test_marking_a_stage_skipped_or_failed_does_not_skip_earlier_ones(self):
        run_id = self.start("skip")
        self.cmd("stage", "design", "--status", "skipped", "--run", run_id)
        self.cmd("stage", "clarify", "--status", "failed", "--run", run_id)
        got = self.statuses(run_id)
        self.assertEqual(got["context"], "pending")
        self.assertEqual(got["interview"], "pending")

    def test_finish_skips_pending_stages_and_closes_the_active_one(self):
        run_id = self.start("fin")
        self.cmd("stage", "design", "--status", "done", "--run", run_id)
        self.cmd("stage", "implement", "--status", "active", "--run", run_id)
        self.cmd("finish", "--run", run_id)
        got = self.statuses(run_id)
        self.assertEqual(got["implement"], "done")
        self.assertEqual(got["design"], "done")
        for stage, status in got.items():
            self.assertIn(status, ("done", "skipped"), stage)
        self.assertEqual(got["review"], "skipped")
        self.assertEqual(got["ship"], "skipped")


class DetailAndJournalTests(DashboardCase):
    """A stage or a task carries three short plain parts the page opens on a tap (what it
    is, what was done, how it was checked), and every run keeps a journal of what happened."""

    def task(self, run_id: str, task_id: str) -> dict:
        return next(t for t in MOD.load(run_id)["tasks"] if t["id"] == task_id)

    def journal(self, run_id: str) -> list:
        return MOD.load(run_id).get("journal") or []

    def test_task_detail_parts_are_stored_and_kept(self):
        run_id = self.start("about")
        self.cmd("task", "P1A", "--title", "Input audit", "--status", "in-progress",
                 "--what", "Checking which buttons already work.", "--run", run_id)
        self.cmd("task", "P1A", "--status", "done", "--did", "Found two extra actions.",
                 "--checked", "Tests 12 of 12.", "--run", run_id)
        about = self.task(run_id, "P1A")["about"]
        self.assertEqual(about, {"what": "Checking which buttons already work.",
                                 "did": "Found two extra actions.", "checked": "Tests 12 of 12."})

    def test_an_empty_part_clears_it(self):
        run_id = self.start("about")
        self.cmd("task", "01", "--what", "x", "--did", "y", "--run", run_id)
        self.cmd("task", "01", "--did", "", "--run", run_id)
        self.assertEqual(self.task(run_id, "01")["about"], {"what": "x"})

    def test_stage_detail_parts_are_stored(self):
        run_id = self.start("about")
        self.cmd("stage", "design", "--status", "done", "--what", "Plan for wave 1.",
                 "--did", "Plan approved.", "--run", run_id)
        stage = next(s for s in MOD.load(run_id)["stages"] if s["id"] == "design")
        self.assertEqual(stage["about"], {"what": "Plan for wave 1.", "did": "Plan approved."})
        self.assertNotIn("checked", stage["about"])

    def test_status_changes_write_the_journal_once(self):
        run_id = self.start("log")
        self.cmd("stage", "design", "--status", "active", "--run", run_id)
        self.cmd("stage", "design", "--status", "active", "--note", "again", "--run", run_id)
        self.cmd("task", "01", "--title", "t", "--status", "in-progress", "--run", run_id)
        self.cmd("task", "01", "--status", "in-progress", "--run", run_id)
        self.cmd("task", "01", "--status", "done", "--run", run_id)
        got = [(e["kind"], e.get("id"), e.get("status")) for e in self.journal(run_id)]
        self.assertEqual(got, [("stage", "design", "active"), ("task", "01", "in-progress"),
                               ("task", "01", "done")])
        for entry in self.journal(run_id):
            self.assertTrue(MOD._parse_iso(entry["at"]), entry)

    def test_skipped_stages_behind_the_run_are_not_journalled(self):
        run_id = self.start("log")
        self.cmd("stage", "implement", "--status", "active", "--run", run_id)
        self.cmd("finish", "--run", run_id)
        kinds = [(e["kind"], e.get("id"), e.get("status")) for e in self.journal(run_id)]
        self.assertEqual(kinds, [("stage", "implement", "active"), ("finish", None, None)])

    def test_log_writes_a_note_with_an_optional_ref(self):
        run_id = self.start("log")
        self.cmd("log", "Found an old input bug, fixing it separately.", "--ref", "P1A",
                 "--run", run_id)
        self.cmd("log", "No reference.", "--run", run_id)
        notes = self.journal(run_id)
        self.assertEqual(notes[0]["kind"], "note")
        self.assertEqual(notes[0]["text"], "Found an old input bug, fixing it separately.")
        self.assertEqual(notes[0]["ref"], "P1A")
        self.assertNotIn("ref", notes[1])

    def test_log_refuses_an_empty_note(self):
        run_id = self.start("log")
        with self.assertRaises(SystemExit):
            self.cmd("log", "   ", "--run", run_id)
        self.assertEqual(self.journal(run_id), [])

    def test_ask_answered_and_stale_close_are_journalled(self):
        run_id = self.start("log")
        self.cmd("ask", "plan", "--note", "plan in chat", "--run", run_id)
        self.cmd("answered", "--run", run_id)
        self.cmd("answered", "--run", run_id)           # nothing waited: no second entry
        MOD.close_state(run_id, closed_as="stale")
        got = [(e["kind"], e.get("status")) for e in self.journal(run_id)]
        self.assertEqual(got, [("ask", "plan"), ("answered", None), ("finish", "stale")])

    def test_the_journal_keeps_only_the_newest_entries(self):
        run_id = self.start("log")
        with mock.patch.object(MOD, "JOURNAL_MAX", 3):
            for n in range(5):
                self.cmd("log", f"note {n}", "--run", run_id)
        self.assertEqual([e["text"] for e in self.journal(run_id)], ["note 2", "note 3", "note 4"])

    def test_a_finished_run_refuses_a_note(self):
        run_id = self.start("log")
        self.cmd("finish", "--run", run_id)
        with self.assertRaises(SystemExit):
            self.cmd("log", "late", "--run", run_id)


class StaleCase(DashboardCase):
    """Helpers for the check / finish-stale cases: hand-written states and aged clocks."""

    OLD = "2020-01-01T00:00:00+02:00"

    def run_check(self, *argv) -> tuple[int, list[str]]:
        try:
            out = self.cmd("check", *argv)
            code = 0
        except SystemExit as exc:
            out = getattr(self, "_out", "")
            code = exc.code if isinstance(exc.code, int) else 1
        return code, [l for l in out.splitlines() if l.strip()]

    def cmd(self, *argv) -> str:
        args = MOD.build_parser().parse_args([str(a) for a in argv])
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                args.func(args)
        finally:
            self._out = buf.getvalue()
        return buf.getvalue()

    def hand_write(self, run_id: str, mutate) -> None:
        """Write a state the way an old writer or a hand-edit left it, past every guard."""
        state = MOD.load(run_id)
        mutate(state)
        MOD._write_js(MOD.state_path(run_id), "STATE", state)

    def age(self, run_id: str, stamp: str | None = None) -> None:
        stamp = stamp or self.OLD
        self.hand_write(run_id, lambda s: s.update(updatedAt=stamp))

        def touch(reg):
            MOD.entry_of(reg, run_id)["updatedAt"] = stamp
        MOD.edit_registry(touch)


class CheckTests(StaleCase):
    """`check` lists what a reader of the page would find wrong; exit 0 clean, 1 otherwise."""

    def test_a_clean_open_run_exits_zero(self):
        run_id = self.start("clean")
        self.cmd("stage", "context", "--status", "active", "--run", run_id)
        code, lines = self.run_check("--run", run_id)
        self.assertEqual((code, lines), (0, []))

    def test_a_clean_finished_run_exits_zero(self):
        run_id = self.start("clean")
        self.cmd("stage", "implement", "--status", "active", "--run", run_id)
        self.cmd("task", "T1", "--status", "done", "--run", run_id)
        self.cmd("finish", "--run", run_id)
        self.assertEqual(self.run_check("--run", run_id), (0, []))

    def test_a_pending_stage_before_a_later_one_is_a_finding(self):
        run_id = self.start("gap")

        def gap(s):
            s["stages"][4]["status"] = "done"       # contract done, context..clarify pending
        self.hand_write(run_id, gap)
        code, lines = self.run_check("--run", run_id)
        self.assertEqual(code, 1)
        self.assertEqual(len(lines), 4, lines)        # one line per stage left behind
        for stage in ("context", "interview", "design", "clarify"):
            self.assertTrue(any(stage in l and "pending" in l for l in lines), (stage, lines))
        self.assertTrue(all(l.startswith(run_id) for l in lines), lines)

    def test_a_finished_run_with_pending_or_active_stages_or_open_tasks(self):
        run_id = self.start("half")
        self.cmd("task", "T1", "--status", "in-progress", "--run", run_id)
        self.cmd("task", "T2", "--status", "done", "--run", run_id)
        self.cmd("finish", "--run", run_id)

        def old_finish(s):
            # what the pre-fix `finish` left: stages pending, one still active
            for st in s["stages"]:
                st["status"] = "pending"
            s["stages"][0]["status"] = "active"
        self.hand_write(run_id, old_finish)
        code, lines = self.run_check("--run", run_id)
        self.assertEqual(code, 1)
        self.assertTrue(any("context" in l and "active" in l for l in lines), lines)
        self.assertTrue(any("ship" in l and "pending" in l for l in lines), lines)
        # "task T1": the run id carries a timestamp such as 20260101T235306, so a bare "T2" matched the
        # id itself whenever the run started in an hour from 20:00 to 23:59.
        self.assertTrue(any("task T1" in l for l in lines), lines)
        self.assertFalse(any("task T2" in l for l in lines), lines)

    def test_an_open_run_silent_for_two_hours_is_a_finding(self):
        run_id = self.start("silent")
        two_h = (MOD.datetime.now().astimezone() - MOD.timedelta(hours=2, minutes=1)).isoformat(
            timespec="seconds")
        self.age(run_id, two_h)
        code, lines = self.run_check("--run", run_id)
        self.assertEqual(code, 1)
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("2h", lines[0])

        recent = (MOD.datetime.now().astimezone() - MOD.timedelta(hours=1)).isoformat(timespec="seconds")
        self.age(run_id, recent)
        self.assertEqual(self.run_check("--run", run_id), (0, []))

    def test_an_open_wait_older_than_a_day_is_a_finding(self):
        run_id = self.start("waits")
        since = (MOD.datetime.now().astimezone() - MOD.timedelta(hours=25)).isoformat(timespec="seconds")
        with mock.patch.object(MOD, "now", return_value=since):
            self.cmd("ask", "plan", "--run", run_id)
        # the run itself was touched just now, so only the wait is old
        self.hand_write(run_id, lambda s: s.update(updatedAt=MOD.now()))
        code, lines = self.run_check("--run", run_id)
        self.assertEqual(code, 1)
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("waiting", lines[0])

    def test_all_checks_every_run_and_names_each(self):
        clean = self.start("clean")
        gap = self.start("gap")
        self.hand_write(gap, lambda s: s["stages"][1].update(status="active"))
        code, lines = self.run_check("--all")
        self.assertEqual(code, 1)
        self.assertTrue(lines and all(l.startswith(gap) for l in lines), lines)
        self.assertFalse(any(clean in l for l in lines))

    def test_all_on_a_clean_tree_exits_zero(self):
        self.start("one")
        self.start("two")
        self.assertEqual(self.run_check("--all"), (0, []))

    def test_check_writes_nothing(self):
        run_id = self.start("ro")
        self.age(run_id)
        before = (MOD.state_path(run_id).read_bytes(), MOD.registry_path().read_bytes())
        self.run_check("--all")
        self.assertEqual((MOD.state_path(run_id).read_bytes(), MOD.registry_path().read_bytes()), before)


class FinishStaleTests(StaleCase):
    """`finish-stale` closes abandoned runs through `finish`'s own path, marked as stale."""

    def test_dry_run_lists_and_changes_nothing(self):
        old = self.start("old")
        fresh = self.start("fresh")
        self.age(old)
        before = (MOD.state_path(old).read_bytes(), MOD.registry_path().read_bytes())
        out = self.cmd("finish-stale", "--older-than", "24", "--dry-run")
        self.assertIn(old, out)
        self.assertNotIn(fresh, out)
        self.assertEqual((MOD.state_path(old).read_bytes(), MOD.registry_path().read_bytes()), before)
        self.assertEqual(self.entry(old)["status"], "active")

    def test_closes_old_open_runs_as_stale_with_skipped_stages(self):
        old = self.start("old")
        fresh = self.start("fresh")
        done = self.start("done")
        self.cmd("stage", "design", "--status", "active", "--run", old)
        self.cmd("finish", "--run", done)
        self.age(old)
        self.age(done)
        out = self.cmd("finish-stale", "--older-than", "24")
        self.assertIn(old, out)
        self.assertNotIn(fresh, out)
        self.assertNotIn(done, out)          # already finished: not a stale open run

        state = MOD.load(old)
        self.assertIsNotNone(state["finishedAt"])
        self.assertEqual(state.get("closedAs"), "stale")
        got = {s["id"]: s["status"] for s in state["stages"]}
        self.assertEqual(got["design"], "done")
        self.assertTrue(all(v in ("done", "skipped") for v in got.values()), got)
        self.assertEqual(self.entry(old)["status"], "finished")
        self.assertEqual(self.entry(old).get("closedAs"), "stale")

        self.assertEqual(self.entry(fresh)["status"], "active")
        self.assertIsNone(MOD.load(fresh)["finishedAt"])
        self.assertNotIn("closedAs", self.entry(done))
        self.assertNotIn("closedAs", MOD.load(done))

    def test_a_normal_finish_records_no_closed_as(self):
        run_id = self.start("plain")
        self.cmd("finish", "--run", run_id)
        self.assertNotIn("closedAs", MOD.load(run_id))
        self.assertNotIn("closedAs", self.entry(run_id))

    def test_the_state_clock_counts_when_the_registry_touch_was_lost(self):
        """A missed (soft) registry touch must not get a live run closed."""
        run_id = self.start("alive")

        def lost_touch(reg):
            MOD.entry_of(reg, run_id)["updatedAt"] = self.OLD
        MOD.edit_registry(lost_touch)
        self.cmd("finish-stale", "--older-than", "24")
        self.assertEqual(self.entry(run_id)["status"], "active")

    def test_after_finish_stale_check_passes(self):
        old = self.start("old")
        self.cmd("task", "T1", "--status", "done", "--run", old)
        self.age(old)
        self.cmd("finish-stale", "--older-than", "24")
        self.assertEqual(self.run_check("--run", old), (0, []))


class FlowTests(DashboardCase):
    """A run's stage list comes from its flow: AutoPilot keeps its nine stages, and the
    everyday skills (improve, diagnose, feature design, review) get their own,
    stored with their names, help and weights so the run describes itself."""

    def start_flow(self, slug: str, flow: str) -> str:
        out = self.cmd("init", "--slug", slug, "--flow", flow)
        return next(l for l in out.splitlines() if l.startswith("RUN_ID=")).split("=", 1)[1].strip()

    def test_default_flow_is_autopilot_and_its_stages_are_unchanged(self):
        run_id = self.start("ap")
        state = MOD.load(run_id)
        self.assertEqual(state["flow"], "autopilot")
        self.assertEqual([s["id"] for s in state["stages"]], MOD.STAGE_IDS)
        # bare stages: the page's own tables name them, exactly as before flows existed
        self.assertEqual(state["stages"][0], {"id": "context", "status": "pending"})
        self.assertEqual(self.entry(run_id)["flow"], "autopilot")

    def test_a_flow_writes_its_own_stages_with_names_help_and_weights(self):
        run_id = self.start_flow("bug", "diagnose")
        state = MOD.load(run_id)
        self.assertEqual(state["flow"], "diagnose")
        self.assertEqual([s["id"] for s in state["stages"]],
                         ["investigate", "cause", "plan", "implement", "verify"])
        for stage in state["stages"]:
            self.assertEqual(stage["status"], "pending")
            self.assertTrue(stage["label"].strip(), stage)
            self.assertTrue(stage["help"].strip(), stage)
            self.assertIsInstance(stage["weight"], int)
        self.assertEqual(state["stages"][3]["label"], "Fix")
        self.assertEqual(self.entry(run_id)["flow"], "diagnose")

    def test_every_flow_but_autopilot_carries_an_implement_stage(self):
        # the page moves the implement stage on its share of done tasks, by that id
        for name, stages in MOD.FLOWS.items():
            ids = [s["id"] for s in stages]
            self.assertIn("implement", ids, name)
            self.assertEqual(len(ids), len(set(ids)), name)

    def test_an_unknown_flow_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.cmd("init", "--slug", "x", "--flow", "nope")

    def test_stage_accepts_the_runs_own_ids_and_refuses_others(self):
        run_id = self.start_flow("bug", "diagnose")
        self.cmd("stage", "investigate", "--status", "active", "--run", run_id)
        self.assertEqual(MOD.load(run_id)["stages"][0]["status"], "active")
        with self.assertRaises(SystemExit) as caught:
            self.cmd("stage", "interview", "--status", "active", "--run", run_id)
        message = str(caught.exception.code)
        self.assertIn("interview", message)
        self.assertIn("investigate, cause, plan, implement, verify", message)
        # and an AutoPilot run still refuses a diagnose stage
        ap = self.start("ap")
        with self.assertRaises(SystemExit):
            self.cmd("stage", "investigate", "--run", ap)

    def test_late_attach_records_the_steps_already_done(self):
        run_id = self.start_flow("late", "improve")
        self.cmd("stage", "context", "--status", "done", "--did", "Read the code.", "--run", run_id)
        self.cmd("stage", "design", "--status", "done", "--did", "Plan ready.", "--run", run_id)
        self.cmd("stage", "review", "--status", "active", "--run", run_id)
        stages = {s["id"]: s for s in MOD.load(run_id)["stages"]}
        self.assertEqual([stages[i]["status"] for i in ("context", "design", "review", "implement")],
                         ["done", "done", "active", "pending"])
        self.assertEqual(stages["design"]["about"], {"did": "Plan ready."})

    def test_finish_skips_a_flows_unused_stages(self):
        run_id = self.start_flow("plan-only", "improve")
        self.cmd("stage", "design", "--status", "active", "--run", run_id)
        self.cmd("finish", "--run", run_id)
        got = [(s["id"], s["status"]) for s in MOD.load(run_id)["stages"]]
        self.assertEqual(got, [("context", "skipped"), ("design", "done"), ("review", "skipped"),
                               ("implement", "skipped"), ("verify", "skipped"), ("ship", "skipped")])
        self.assertEqual(MOD.run_findings(run_id, self.entry(run_id), MOD.load(run_id)), [])


class NodeDecisionTests(unittest.TestCase):
    """EXECUTE the pages' decision logic. Substring checks cannot fail on broken JS."""

    @staticmethod
    def _decisions(name: str) -> str:
        text = (TOOL_DIR / name).read_text(encoding="utf-8")
        # from the line AFTER the opening marker to the line BEFORE the closing one:
        # both markers live inside `//` comments, so slicing at the marker itself would
        # leave half a comment behind and node would reject the file
        begin = text.index("\n", text.index("DECISIONS-BEGIN")) + 1
        end = text.rindex("\n", 0, text.index("DECISIONS-END")) + 1
        block = text[begin:end]
        if not block.strip():
            raise AssertionError(f"{name}: DECISIONS block is empty")
        return block

    def _run_node(self, name: str, script: str) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH - the page decision logic ran unexecuted")
        source = 'const assert = require("assert");\n' + self._decisions(name) + "\n" + script
        with tempfile.TemporaryDirectory() as tmp:
            js = Path(tmp) / "decisions.test.js"
            js.write_text(source, encoding="utf-8")
            # times of day are local time: pin the zone so "13:20" means the same everywhere
            out = subprocess.run([node, str(js)], capture_output=True, text=True,
                                 encoding="utf-8", env={**os.environ, "TZ": "UTC"})
        self.assertEqual(out.returncode, 0,
                         f"node rejected {name}:\n{out.stdout}\n{out.stderr}")

    # The whole page script under a stub DOM: boot() and pull() find nothing to load, so the test drives
    # render() / fatal() itself. ROOT is the one element every getElementById returns.
    PAGE_STUBS = """
const assert = require("assert");
const window = globalThis;
const ROOT = { innerHTML: "", querySelectorAll: () => [] };
const document = {
  title: "Run",
  getElementById: () => ROOT,
  createElement: () => ({ remove() {} }),
  head: { appendChild() {} },
};
const location = { search: "?run=fixture", replace() {} };
globalThis.setInterval = () => 0;
"""

    def _run_page(self, name: str, script: str) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not on PATH - the page script ran unexecuted")
        html = (TOOL_DIR / name).read_text(encoding="utf-8")
        begin = html.index("<script>") + len("<script>")
        page = html[begin:html.index("</script>", begin)]
        with tempfile.TemporaryDirectory() as tmp:
            js = Path(tmp) / "page.test.js"
            js.write_text(self.PAGE_STUBS + page + "\n;(() => {\n" + script + "\n})();\n",
                          encoding="utf-8")
            out = subprocess.run([node, str(js)], capture_output=True, text=True,
                                 encoding="utf-8", env={**os.environ, "TZ": "UTC"})
        self.assertEqual(out.returncode, 0,
                         f"node rejected {name}:\n{out.stdout}\n{out.stderr}")

    def test_dashboard_identity_and_routing_decisions(self):
        self._run_node("dashboard.html", """
          // the guard: a state belonging to another run is never rendered
          assert.strictEqual(identityVerdict({runId:"a"}, "a"), "ok");
          assert.strictEqual(identityVerdict({runId:"b"}, "a"), "mismatch");
          assert.strictEqual(identityVerdict({}, "a"), "mismatch");   // no runId under ?run=
          assert.strictEqual(identityVerdict(null, "a"), "missing");
          assert.strictEqual(identityVerdict(undefined, "a"), "missing");
          // legacy singleton carries no runId and is rendered without the guard
          assert.strictEqual(identityVerdict({slug:"old"}, null), "ok");

          // one blip keeps the last good state; three in a row blocks
          assert.strictEqual(pollFatal(0), false);
          assert.strictEqual(pollFatal(1), false);
          assert.strictEqual(pollFatal(2), false);
          assert.strictEqual(pollFatal(3), true);
          assert.strictEqual(pollFatal(9), true);

          // bare dashboard.html: runs registered -> the list page, never a guess
          assert.strictEqual(shouldRedirect({runs:[{runId:"a"}]}, true), true);
          assert.strictEqual(shouldRedirect({runs:[{runId:"a"}]}, false), true);
          assert.strictEqual(shouldRedirect({runs:[]}, true), false);   // legacy render
          assert.strictEqual(shouldRedirect(undefined, true), false);
          assert.strictEqual(shouldRedirect(null, true), false);
          assert.strictEqual(shouldRedirect({runs:[]}, false), true);   // nothing at all
        """)

    def test_index_status_and_ordering_decisions(self):
        self._run_node("index.html", """
          const NOW = Date.parse("2026-08-20T12:00:00Z");
          const iso = h => new Date(NOW - h * 3600 * 1000).toISOString();

          assert.strictEqual(isStale({updatedAt: iso(1)}, NOW), false);
          assert.strictEqual(isStale({updatedAt: iso(25)}, NOW), true);
          assert.strictEqual(isStale({startedAt: iso(1)}, NOW), false);
          assert.strictEqual(isStale({}, NOW), true);
          assert.strictEqual(isStale({updatedAt: "not a date"}, NOW), true);

          // a registry that stopped loading must not read as "no runs"
          assert.strictEqual(registryStatus(true, 0), "ok");
          assert.strictEqual(registryStatus(true, 2), "ok");
          assert.strictEqual(registryStatus(true, 3), "stale");
          assert.strictEqual(registryStatus(false, 3), "unavailable");

          // active first and newest first; finished bounded at MAX_FINISHED
          const runs = [];
          for (let i = 0; i < 25; i++)
            runs.push({runId: "f" + i, status: "finished",
                       startedAt: iso(100 - i), finishedAt: iso(90 - i)});
          runs.push({runId: "live-old", status: "active", startedAt: iso(5)});
          runs.push({runId: "live-new", status: "active", startedAt: iso(1)});

          const { live, done } = partition(runs, NOW);
          assert.deepStrictEqual(live.map(r => r.runId), ["live-new", "live-old"]);
          assert.strictEqual(done.length, MAX_FINISHED);
          assert.strictEqual(done[0].runId, "f24");        // newest finished first
          assert.strictEqual(partition(undefined, NOW).live.length, 0);
        """)

    def test_dashboard_wait_clock_arithmetic(self):
        """Working time leaves out every wait, closed or still open, and only once."""
        self._run_node("dashboard.html", """
          const M = 60 * 1000;
          const T0 = Date.parse("2026-10-19T12:00:00+03:00");
          const iso = t => new Date(t).toISOString();

          // no waits: the plain span
          assert.strictEqual(workedMs(T0, T0 + 10*M, []), 10*M);
          assert.strictEqual(workedMs(T0, T0 + 10*M, undefined), 10*M);
          // a wait inside the span is cut out; one across an edge is clipped to it
          assert.strictEqual(workedMs(T0, T0 + 60*M, [[T0 + 10*M, T0 + 25*M]]), 45*M);
          assert.strictEqual(workedMs(T0 + 20*M, T0 + 60*M, [[T0 + 10*M, T0 + 25*M]]), 35*M);
          assert.strictEqual(workedMs(T0, T0 + 20*M, [[T0 + 10*M, T0 + 25*M]]), 10*M);
          assert.strictEqual(workedMs(T0, T0 + 5*M, [[T0 + 10*M, T0 + 25*M]]), 5*M);
          // two overlapping records of one wait are not subtracted twice
          assert.strictEqual(workedMs(T0, T0 + 60*M,
            [[T0 + 20*M, T0 + 40*M], [T0 + 10*M, T0 + 30*M]]), 30*M);
          // all wait is zero, never negative; nonsense spans are zero
          assert.strictEqual(workedMs(T0, T0 + 10*M, [[T0 - M, T0 + 20*M]]), 0);
          assert.strictEqual(workedMs(null, T0, []), 0);
          assert.strictEqual(workedMs(T0 + M, T0, []), 0);

          // spans: the closed waits, plus the open one up to now
          const S = { startedAt: iso(T0),
            waits: [ {kind:"plan", since: iso(T0 + 10*M), until: iso(T0 + 25*M)},
                     {kind:"other", since: "garbage", until: iso(T0 + 26*M)},
                     {kind:"other", since: iso(T0 + 30*M), until: iso(T0 + 30*M)} ],
            waiting: {kind:"action", note:"approve", since: iso(T0 + 50*M)} };
          assert.deepStrictEqual(waitSpans(S, T0 + 60*M),
            [[T0 + 10*M, T0 + 25*M], [T0 + 50*M, T0 + 60*M]]);
          assert.strictEqual(workedMs(T0, T0 + 60*M, waitSpans(S, T0 + 60*M)), 35*M);
          // while the owner thinks, the clock stands still
          assert.strictEqual(workedMs(T0, T0 + 90*M, waitSpans(S, T0 + 90*M)), 35*M);
          // a stray open wait on a finished run ends at the finish, not at now
          const F = {...S, finishedAt: iso(T0 + 70*M)};
          assert.deepStrictEqual(waitSpans(F, T0 + 999*M).slice(-1), [[T0 + 50*M, T0 + 70*M]]);
          // states written before the wait state existed have no spans
          assert.deepStrictEqual(waitSpans({startedAt: iso(T0)}, T0 + M), []);
          assert.deepStrictEqual(waitSpans(null, T0), []);
          assert.deepStrictEqual(waitSpans({waits: "junk", waiting: "junk"}, T0), []);

          // waiting is a live-run state only
          assert.strictEqual(isWaiting(S), true);
          assert.strictEqual(isWaiting(F), false);
          assert.strictEqual(isWaiting({waiting: null}), false);
          assert.strictEqual(isWaiting({waiting: "junk"}), false);
          assert.strictEqual(isWaiting({waiting: {}}), false);     // the writer clears {} too
          assert.strictEqual(isWaiting({}), false);
          assert.strictEqual(isWaiting(null), false);

          // the run's own name comes first, so several tabs tell apart; a waiting run keeps
          // its dot in front, so a background tab still calls the owner
          assert.strictEqual(tabTitle({...S, title: "Search page"}, "Run"), "● Search page — waiting for you");
          assert.strictEqual(tabTitle({title: "Search page", stages: [{id: "design", status: "done"}]}, "Run"),
                             "Search page · 100%");
          assert.strictEqual(tabTitle({title: "Search page", stages: [{id: "design", status: "active"}]}, "Run"),
                             "Search page · 50%");
          assert.strictEqual(tabTitle({...F, title: "Search page"}, "Run"), "✓ Search page");
          assert.strictEqual(tabTitle({slug: "search-page"}, "Run"), "search-page · 0%");
          assert.strictEqual(tabTitle({title: "  "}, "Run"), "Run");
          assert.strictEqual(tabTitle({}, "Run"), "Run");
          assert.strictEqual(tabTitle(null, "Run"), "Run");
        """)

    def test_dashboard_finished_skipped_and_stale(self):
        """A finished run reads 100 %, skipped stages say so, a silent open run is badged."""
        self._run_node("dashboard.html", """
          const H = 3600 * 1000;
          const NOW = Date.parse("2026-10-29T12:00:00Z");
          const iso = h => new Date(NOW - h * H).toISOString();
          const st = (...s) => s.map((status, i) => ({id: ["context","interview","design","clarify",
            "contract","taskmap","implement","review","ship"][i], status}));

          // the pre-fix finish left stages pending; a finished run is still 100 %
          const old = {finishedAt: iso(1), stages: st("done","pending","pending","pending",
            "pending","pending","pending","pending","pending"), tasks: []};
          assert.strictEqual(progress(old), 100);
          assert.strictEqual(progress({...old, finishedAt: null}), 6);   // 1 of 16 weight units
          // skipped counts as travelled road on an open run
          assert.strictEqual(progress({stages: st("done","skipped"), tasks: []}), 100);

          // the ribbon caption: skipped is never "ahead"
          assert.strictEqual(stageCaption({status: "skipped"}, ""), "skipped");
          assert.strictEqual(stageCaption({status: "skipped", note: "full brief"}, "0:00"),
                             "skipped · full brief");
          assert.strictEqual(stageCaption({status: "pending"}, ""), "ahead");
          assert.strictEqual(stageCaption({status: "active"}, "3:00"), "3:00");
          assert.strictEqual(stageCaption({status: "done", note: "n"}, "3:00"), "n");
          assert.strictEqual(stageCaption({status: "failed"}, ""), "failed");

          // the badge: open and silent for more than 2 h; whole hours
          assert.strictEqual(staleBadge({updatedAt: iso(1)}, NOW), null);
          assert.strictEqual(staleBadge({updatedAt: iso(2)}, NOW), null);
          assert.strictEqual(staleBadge({updatedAt: iso(2.5)}, NOW), "not updated for 2 h");
          assert.strictEqual(staleBadge({updatedAt: iso(30)}, NOW), "not updated for 30 h");
          assert.strictEqual(staleBadge({updatedAt: iso(30), finishedAt: iso(29)}, NOW), null);
          assert.strictEqual(staleBadge({}, NOW), null);
          assert.strictEqual(staleBadge(null, NOW), null);
        """)

    def test_index_finished_word_and_stale_badge(self):
        self._run_node("index.html", """
          const H = 3600 * 1000;
          const NOW = Date.parse("2026-10-29T12:00:00Z");
          const iso = h => new Date(NOW - h * H).toISOString();
          assert.ok(ROW_STATE.finished[1].includes("Finished"), ROW_STATE.finished[1]);
          assert.ok(ROW_STATE.finished[1].includes("100"), ROW_STATE.finished[1]);
          assert.strictEqual(staleBadge({status: "active", updatedAt: iso(1)}, NOW), null);
          assert.strictEqual(staleBadge({status: "active", updatedAt: iso(3)}, NOW), "not updated for 3 h");
          assert.strictEqual(staleBadge({status: "active", startedAt: iso(5)}, NOW), "not updated for 5 h");
          assert.strictEqual(staleBadge({status: "finished", updatedAt: iso(50)}, NOW), null);
          assert.strictEqual(staleBadge({status: "active"}, NOW), null);
        """)

    def test_index_marks_runs_waiting_for_the_owner(self):
        self._run_node("index.html", """
          const NOW = Date.parse("2026-10-19T12:00:00Z");
          const iso = h => new Date(NOW - h * 3600 * 1000).toISOString();
          const wait = h => ({kind: "plan", since: iso(h)});

          assert.strictEqual(runState({status: "active", updatedAt: iso(1)}, NOW), "active");
          assert.strictEqual(runState({status: "active", updatedAt: iso(30)}, NOW), "stale");
          assert.strictEqual(runState({status: "active", updatedAt: iso(1), waiting: wait(1)}, NOW),
                             "waiting");
          // a day of silence after a question is the owner's turn, not an abandoned run
          assert.strictEqual(runState({status: "active", updatedAt: iso(30), waiting: wait(30)}, NOW),
                             "waiting");
          assert.strictEqual(runState({status: "active", updatedAt: iso(1), waiting: {}}, NOW), "active");
          // a finished run waits for nobody
          assert.strictEqual(runState({status: "finished", waiting: wait(1)}, NOW), "finished");
          assert.strictEqual(runState({status: "finished"}, NOW), "finished");

          const runs = [{status: "active", updatedAt: iso(1)},
                        {status: "active", updatedAt: iso(1), waiting: wait(1)}];
          const t = listTitle(runs, NOW, "Run");
          assert.ok(t.startsWith("● Waiting for you"), t);
          assert.strictEqual(listTitle([runs[0]], NOW, "Run"), "Run");
          assert.strictEqual(listTitle([{status: "finished", waiting: wait(1)}], NOW, "Run"),
                             "Run");
          assert.strictEqual(listTitle(undefined, NOW, "Run"), "Run");
        """)

    # Shared by the plain-words cases: nine stages, `active` active, the first `done` done.
    PLAIN_FIXTURE = """
      const M = 60 * 1000;
      const T0 = Date.parse("2026-10-29T10:00:00Z");
      const iso = t => new Date(t).toISOString();
      const IDS = ["context","interview","design","clarify","contract","taskmap","implement","review","ship"];
      const road = (active, done) => IDS.map((id, i) => i < done
        ? {id, status: "done", startedAt: iso(T0), finishedAt: iso(T0 + M)}
        : (id === active ? {id, status: "active", startedAt: iso(T0 + 2*M)} : {id, status: "pending"}));
      const tasks = (...st) => st.map((status, i) => ({id: "T" + (i + 1), title: "Task " + (i + 1),
        status, startedAt: status === "pending" ? undefined : iso(T0 + 3*M),
        finishedAt: status === "done" || status === "failed" ? iso(T0 + 13*M) : undefined}));
    """

    def test_dashboard_now_summary_in_plain_sentences(self):
        """What is happening now: built from the state, one idea per sentence, nothing invented."""
        self._run_node("dashboard.html", self.PLAIN_FIXTURE + """
          // an open run in implement, 3 of 5 tasks done, waiting on the plan
          const open = {startedAt: iso(T0), updatedAt: iso(T0 + 60*M), stages: road("implement", 6),
                        tasks: tasks("done","done","done","in-progress","pending"),
                        waiting: {kind: "plan", since: iso(T0 + 50*M)}};
          const s = nowSummary(open, T0 + 62*M);
          assert.deepStrictEqual(s, ["The autopilot is on the “Implement” stage now.", "3 of 5 tasks done.",
                                     "Waiting for you: plan approval."]);
          // plurals, and a failed task said out loud
          assert.ok(nowSummary({...open, waiting: null, tasks: tasks("done","pending")}, T0 + 62*M)
                    .includes("1 of 2 tasks done."));
          assert.ok(nowSummary({...open, waiting: null, tasks: tasks("done","done","done","done","done","failed")},
                    T0 + 62*M).includes("Failed: 1 task."));
          assert.ok(nowSummary({...open, waiting: null, tasks: tasks("done","done","done","done","done","pending")},
                    T0 + 62*M).includes("5 of 6 tasks done."));
          // an unknown wait kind is still a wait for the owner
          assert.ok(nowSummary({...open, waiting: {kind: "constructor", since: iso(T0)}}, T0 + 62*M)
                    .includes("Waiting for you: your answer."));
          // no tasks: the summary says nothing about tasks rather than "0 of 0"
          assert.deepStrictEqual(nowSummary({...open, waiting: null, tasks: []}, T0 + 62*M),
                                 ["The autopilot is on the “Implement” stage now."]);
          // a fresh run, and a run between two stages
          assert.deepStrictEqual(nowSummary({startedAt: iso(T0), updatedAt: iso(T0), stages: road(null, 0), tasks: []}, T0 + M),
                                 ["The run has just started."]);
          assert.deepStrictEqual(nowSummary({startedAt: iso(T0), updatedAt: iso(T0), stages: road(null, 3), tasks: []}, T0 + M),
                                 ["The autopilot is between stages."]);
          // silent for hours and not waiting: say so; waiting: the silence is the owner's turn
          const quiet = {...open, waiting: null, updatedAt: iso(T0)};
          assert.ok(nowSummary(quiet, T0 + 200*M).includes("Run not updated for 3 h. It may have been abandoned."));
          assert.ok(!nowSummary({...quiet, waiting: open.waiting}, T0 + 200*M).some(x => x.includes("abandoned")));

          // a finished run: when, what was done, the tests, the working time and the waits
          const fin = {startedAt: iso(T0), finishedAt: iso(T0 + 200*M), stages: road(null, 9),
                       tasks: tasks("done","done","done","done").map(t => ({...t, tests: {passed: 10, failed: 0}})),
                       waits: [{kind: "plan", since: iso(T0 + 10*M), until: iso(T0 + 30*M)}]};
          assert.deepStrictEqual(nowSummary(fin, T0 + 200*M),
            ["Run finished 29.10 at 13:20.", "4 tasks done, tests passed.",
             "The work took 3 h.", "The run also waited 20 min for you."]);
          // unfinished tasks, failing tests, no waits
          const rough = {...fin, waits: [], tasks: [...fin.tasks.slice(0, 3), {id: "T9", status: "failed",
                         tests: {passed: 4, failed: 2}}]};
          assert.deepStrictEqual(nowSummary(rough, T0 + 200*M),
            ["Run finished 29.10 at 13:20.", "3 of 4 tasks done, 2 tests failed.",
             "The work took 3 h 20 min."]);
          // a finished run with no tasks and no tests: no sentence about either
          assert.deepStrictEqual(nowSummary({...fin, tasks: [], waits: []}, T0 + 200*M),
            ["Run finished 29.10 at 13:20.", "The work took 3 h 20 min."]);
          // the run-level tests count when the tasks carry none
          assert.ok(nowSummary({...fin, tasks: [], waits: [], tests: {passed: 7, failed: 0}}, T0 + 200*M)
                    .includes("Tests passed."));
          // a test record of zero tests is not "the tests passed"; the tasks' own records count then
          assert.deepStrictEqual(nowSummary({...fin, tasks: [], waits: [], tests: {passed: 0, failed: 0}}, T0 + 200*M),
            ["Run finished 29.10 at 13:20.", "The work took 3 h 20 min."]);
          assert.ok(nowSummary({...fin, tests: {passed: 0, failed: 0}}, T0 + 200*M)
                    .includes("4 tasks done, tests passed."));
          // closed by finish-stale: its finish stamp is the cleanup, not the end of the work,
          // so there is no working time to tell
          assert.deepStrictEqual(nowSummary({...fin, closedAs: "stale"}, T0 + 200*M),
            ["Run closed automatically 29.10 at 13:20 because it was silent for too long.",
             "4 tasks done, tests passed."]);
          assert.strictEqual(humanSpan(50 * 60*M), "2 d 2 h");
          assert.strictEqual(humanSpan(48 * 60*M), "2 d");

          // the plain time words
          assert.strictEqual(humanSpan(30 * 1000), "less than a minute");
          assert.strictEqual(humanSpan(45 * M), "45 min");
          assert.strictEqual(humanSpan(60 * M), "1 h");
          assert.strictEqual(humanSpan(135 * M), "2 h 15 min");
        """)

    def test_dashboard_stage_task_and_card_explanations(self):
        """Every stage, task status and top card has a plain explanation; no-task runs say why."""
        self._run_node("dashboard.html", self.PLAIN_FIXTURE + """
          // every stage the writer knows has one plain sentence about what it is for
          for (const id of IDS) {
            const help = STAGE_HELP[id];
            assert.ok(typeof help === "string" && help.endsWith(".") && help.length < 120, id);
          }
          // a stage's status in words
          assert.strictEqual(stageWord({status: "done"}), "done");
          assert.strictEqual(stageWord({status: "active"}), "running now");
          assert.strictEqual(stageWord({status: "skipped"}), "skipped");
          assert.strictEqual(stageWord({status: "pending"}), "ahead");
          assert.strictEqual(stageWord({status: "failed"}), "failed");
          assert.strictEqual(stageWord({status: "weird"}), "weird");   // shown as written, not guessed

          // when it started and ended, in working time (the owner's waits are left out)
          const done = {status: "done", startedAt: iso(T0), finishedAt: iso(T0 + 45*M)};
          assert.strictEqual(stageTimes(done, T0 + 99*M, []), "Started at 10:00. Finished at 10:45. Took 45 min.");
          assert.strictEqual(stageTimes(done, T0 + 99*M, [[T0 + 10*M, T0 + 20*M]]),
                             "Started at 10:00. Finished at 10:45. Took 35 min.");
          assert.strictEqual(stageTimes({status: "active", startedAt: iso(T0)}, T0 + 12*M, []),
                             "Started at 10:00. Running for 12 min.");
          assert.strictEqual(stageTimes({status: "active", startedAt: iso(T0 - 11*60*M)}, T0 + 12*M, []),
                             "Started 28.10 at 23:00. Running for 11 h 12 min.");
          assert.strictEqual(stageTimes({status: "skipped"}, T0, []), "");
          assert.strictEqual(stageTimes({status: "pending"}, T0, []), "");

          // a task's status in plain words
          assert.strictEqual(taskWord({status: "pending"}), "not started yet");
          assert.strictEqual(taskWord({status: "in-progress"}), "being worked on");
          assert.strictEqual(taskWord({status: "review"}), "being checked");
          assert.strictEqual(taskWord({status: "repair"}), "being repaired");
          assert.strictEqual(taskWord({status: "done"}), "done");
          assert.strictEqual(taskWord({status: "failed"}), "failed");

          // tests, the commit, and repairs / retries / handoffs only when they happened
          assert.deepStrictEqual(taskFacts({tests: {passed: 431, failed: 0}, commit: "d4e5f6a",
                                            repairs: 2, retries: 1, handoffs: 0}),
            ["tests: 431 passed", "commit d4e5f6a", "repaired 2 times", "retried 1 time"]);
          assert.deepStrictEqual(taskFacts({tests: {passed: 4, failed: 2}, handoffs: 5}),
            ["tests: 4 passed, 2 failed", "handed to another agent 5 times"]);
          assert.deepStrictEqual(taskFacts({retries: 0, repairs: 0, commit: null, tests: null}), []);
          // counters are numbers by coercion: a string in the file is not markup and not a count
          assert.deepStrictEqual(taskFacts({repairs: "<b>x</b>"}), []);

          // no tasks: one line that says why, worded by where the run is
          assert.strictEqual(noTasksLine({stages: road("design", 2)}), "The plan is not split into tasks yet.");
          assert.strictEqual(noTasksLine({stages: road("implement", 6)}), "The plan was not split into tasks.");
          assert.strictEqual(noTasksLine({stages: road(null, 9), finishedAt: iso(T0)}), "The plan was not split into tasks.");

          // the six top cards each explain their number in one or two sentences
          for (const key of ["progress","coverage","stage","time","tasks","debt"]) {
            const help = CARD_HELP[key];
            assert.ok(typeof help === "string" && help.endsWith("."), key);
            assert.ok(help.split(/[.!?](\\s|$)/).filter(x => x && x.trim()).length <= 2, key + ": " + help);
          }
        """)

    def test_dashboard_page_renders_the_new_parts(self):
        """The page really draws the back link, the summary, the stage help and the no-task line,
        and keeps the card, cell and clock markup stable."""
        self._run_page("dashboard.html", self.PLAIN_FIXTURE + """
          Date.now = () => T0 + 62*M;
          const bare = {runId: "fixture", title: "Hand", startedAt: iso(T0), updatedAt: iso(T0 + 60*M),
                        stages: road("implement", 6), tasks: []};
          let html = render(bare);
          assert.ok(html.includes('href="index.html"'), "no way back to the run list");
          assert.ok(html.includes("← All runs"));
          assert.ok(html.includes("What is happening now"));
          assert.ok(html.includes("The autopilot is on the “Implement” stage now."));
          for (const id of IDS) assert.ok(html.includes(STAGE_HELP[id]), "stage help missing: " + id);
          assert.ok(html.includes("The plan was not split into tasks."));
          assert.ok(!html.includes("<table"), "an empty run still draws a table");
          assert.strictEqual((html.match(/class="help"/g) || []).length, 6, "one '?' per top card");

          // with tasks: plain statuses and facts; the markup survives
          const busy = {...bare, tasks: tasks("done","review","pending").map((t, i) =>
                        i ? t : {...t, tests: {passed: 12, failed: 0}, commit: "abc1234", repairs: 1})};
          html = render(busy);
          assert.ok(html.includes("<table"));
          for (const w of ["done", "being checked", "not started yet", "tests: 12 passed", "commit abc1234",
                           "repaired 1 time"]) assert.ok(html.includes(w), w);
          const W = waitSpans(busy, Date.now());
          assert.ok(html.includes(`<td class="num">${dur(busy.tasks[0].startedAt, busy.tasks[0].finishedAt, Date.now(), W)}</td>`));
          assert.ok(html.includes(`<div class="value">${dur(busy.startedAt, null, Date.now(), W)}</div>`));
          assert.ok(html.includes(`<div class="value">Implement</div>`));

          // waiting: the banner names the wait and keeps its clock
          html = render({...busy, waiting: {kind: "plan", note: "plan in chat", since: iso(T0 + 50*M)}});
          assert.ok(html.includes('<span class="clock">12:00</span>'), "wait clock");
          assert.ok(html.includes("12 min so far"));
          assert.ok(html.includes("plan in chat"));

          // a blocked page still leads back to the list
          fatal("Wrong run", "details", "hint");
          assert.ok(ROOT.innerHTML.includes('href="index.html"') && ROOT.innerHTML.includes("← All runs"),
                    ROOT.innerHTML);
        """)

    def test_detail_parts_and_journal_lines(self):
        """The three detail parts and every journal entry kind, in the exact plain words."""
        self._run_node("dashboard.html", self.PLAIN_FIXTURE + """
          assert.deepStrictEqual(aboutParts({about: {what: "a", did: "b", checked: "c"}}),
            [["What it is", "a"], ["What was done", "b"], ["How it was checked", "c"]]);
          assert.deepStrictEqual(aboutParts({about: {checked: "c", what: "a"}}),
            [["What it is", "a"], ["How it was checked", "c"]]);           // fixed order, missing parts left out
          assert.deepStrictEqual(aboutParts({about: {what: "  ", did: 5, extra: "x"}}), []);
          assert.deepStrictEqual(aboutParts({}), []);
          assert.deepStrictEqual(aboutParts(null), []);

          const st = {tasks: [{id: "P1A", title: "Input audit"}, {id: "02", title: "02"}]};
          const line = e => journalLine(e, st);
          assert.strictEqual(line({kind: "stage", id: "design", status: "active"}), "The “Design” stage started.");
          assert.strictEqual(line({kind: "stage", id: "design", status: "done"}), "The “Design” stage is done.");
          assert.strictEqual(line({kind: "stage", id: "review", status: "failed"}), "The “Review” stage failed.");
          assert.strictEqual(line({kind: "stage", id: "ship", status: "skipped"}), "The “Ship” stage was skipped.");
          assert.strictEqual(line({kind: "task", id: "P1A", status: "in-progress"}), "Task P1A “Input audit” started.");
          assert.strictEqual(line({kind: "task", id: "P1A", status: "review"}), "Task P1A “Input audit” is being checked.");
          assert.strictEqual(line({kind: "task", id: "P1A", status: "repair"}), "Task P1A “Input audit” is being repaired.");
          assert.strictEqual(line({kind: "task", id: "P1A", status: "done"}), "Task P1A “Input audit” is done.");
          assert.strictEqual(line({kind: "task", id: "02", status: "failed"}), "Task 02 failed.");
          assert.strictEqual(line({kind: "task", id: "zz", status: "done"}), "Task zz is done.");
          assert.strictEqual(line({kind: "ask", status: "plan"}), "The autopilot is waiting for you: plan approval.");
          assert.strictEqual(line({kind: "ask", status: "constructor"}), "The autopilot is waiting for you: your answer.");
          assert.strictEqual(line({kind: "answered"}), "Answer received, the work goes on.");
          assert.strictEqual(line({kind: "finish"}), "Run finished.");
          assert.strictEqual(line({kind: "finish", status: "stale"}), "Run closed automatically because it was silent for too long.");
          assert.strictEqual(line({kind: "note", text: "Found a bug."}), "Found a bug.");
          assert.strictEqual(line({kind: "note", text: "Found a bug.", ref: "P1A"}), "P1A: Found a bug.");
          assert.strictEqual(line({kind: "note", text: "  "}), "");
          assert.strictEqual(line({kind: "mystery"}), "");

          // newest first; entries without a readable time or words are left out
          const rows = journalRows({...st, journal: [
            {at: iso(T0), kind: "stage", id: "design", status: "active"},
            {at: "nonsense", kind: "answered"},
            {at: iso(T0 + 5*M), kind: "mystery"},
            {at: iso(T0 + 9*M), kind: "note", text: "x"},
            "junk", null]});
          assert.deepStrictEqual(rows.map(r => [r.t, r.text, r.note]),
            [[T0 + 9*M, "x", true], [T0, "The “Design” stage started.", false]]);
          assert.deepStrictEqual(journalRows({}), []);
          assert.deepStrictEqual(journalRows({journal: "junk"}), []);
        """)

    def test_dashboard_page_draws_details_and_journal(self):
        """Task and stage details open on a tap, the journal draws newest first, and text from
        the state file is escaped."""
        self._run_page("dashboard.html", self.PLAIN_FIXTURE + """
          Date.now = () => T0 + 62*M;
          const stages = road("implement", 6);
          stages[2] = {...stages[2], about: {what: "Wave plan <1>.", did: "Plan approved."}};
          const state = {runId: "fixture", title: "Hand", startedAt: iso(T0), updatedAt: iso(T0 + 60*M),
            stages, tasks: [{...tasks("done")[0], id: "P1A", title: "Audit",
                             about: {what: "What <script>", checked: "Tests 12 of 12."}}],
            journal: Array.from({length: 15}, (_, i) => ({at: iso(T0 + i*M), kind: "note", text: "entry " + i}))};
          const html = render(state);
          assert.ok(html.includes('data-k="task-P1A"'), "no task details");
          assert.ok(html.includes("What &lt;script&gt;"), "task text not escaped");
          assert.ok(!html.includes("<script>"));
          assert.ok(html.includes("Tests 12 of 12."));
          assert.ok(html.includes("Wave plan &lt;1&gt;."));
          assert.ok(html.includes("In general: " + STAGE_HELP.design), "the general help stays under the run's own words");
          assert.ok(html.includes("Journal"));
          assert.ok(html.indexOf("entry 14") < html.indexOf("entry 0"), "journal is not newest first");
          assert.ok(html.includes('data-k="journal-more"') && html.includes("Show 3 more"), "older entries not folded");

          // nothing written: no empty details, and the journal says so
          const bare = render({...state, stages: road("implement", 6), tasks: tasks("done"), journal: []});
          assert.ok(!bare.includes('data-k="task-T1"'), "an empty task still draws details");
          assert.ok(bare.includes("No entries yet."));
        """)

    def test_a_runs_own_stage_names_help_and_weights_win(self):
        """A flow's stages carry their label, help and weight; the page uses them, and an old
        state without them keeps the AutoPilot tables and words."""
        self._run_node("dashboard.html", """
          const fix = {id: "implement", status: "active", label: "Fix", help: "The agent fixes.", weight: 4};
          assert.strictEqual(stageLabel(fix), "Fix");
          assert.strictEqual(stageHelp(fix), "The agent fixes.");
          assert.strictEqual(stageWeight(fix), 4);
          const old = {id: "implement", status: "active"};
          assert.strictEqual(stageLabel(old), "Implement");
          assert.strictEqual(stageHelp(old), STAGE_HELP.implement);
          assert.strictEqual(stageWeight(old), 6);
          assert.strictEqual(stageLabel({id: "mystery"}), "mystery");
          assert.strictEqual(stageWeight({id: "mystery"}), 1);
          assert.strictEqual(stageWeight({id: "x", weight: "9"}), 1);     // only a real number counts
          assert.strictEqual(stageLabel({id: "design", label: "  "}), "Design");

          // weights come from the stage: done 2 of (2 + 6), implement at half its tasks
          const st = {stages: [{id: "investigate", status: "done", weight: 2},
                               {id: "implement", status: "active", weight: 6}],
                      tasks: [{status: "done"}, {status: "pending"}]};
          assert.strictEqual(progress(st), Math.round((2 + 3) / 8 * 100));

          // the summary names the stage by the run's own word, and the actor by the flow
          const diag = {flow: "diagnose", stages: [fix], tasks: []};
          assert.strictEqual(nowSummary(diag, 0)[0], "The agent is on the “Fix” stage now.");
          assert.strictEqual(nowSummary({stages: [old], tasks: []}, 0)[0], "The autopilot is on the “Implement” stage now.");
          assert.strictEqual(nowSummary({flow: "improve", stages: [{id: "a", status: "done"}], tasks: []}, 0)[0],
                             "The agent is between stages.");
          assert.strictEqual(journalLine({kind: "stage", id: "implement", status: "done"}, diag), "The “Fix” stage is done.");
          assert.strictEqual(journalLine({kind: "stage", id: "implement", status: "done"}, {}), "The “Implement” stage is done.");
          assert.strictEqual(journalLine({kind: "ask", status: "plan"}, diag), "The agent is waiting for you: plan approval.");
          assert.strictEqual(journalLine({kind: "ask", status: "plan"}, {flow: "autopilot"}), "The autopilot is waiting for you: plan approval.");
          // a note about a stage names the stage as the ribbon does; any other ref stays as written
          assert.strictEqual(journalLine({kind: "note", text: "Suspicion.", ref: "implement"}, diag), "Fix: Suspicion.");
          assert.strictEqual(journalLine({kind: "note", text: "Suspicion.", ref: "P1A"}, diag), "P1A: Suspicion.");
          assert.strictEqual(flowName(diag), "Fix");
          assert.strictEqual(flowName({flow: "autopilot"}), "");
          assert.strictEqual(flowName({flow: "constructor"}), "");
        """)

    def test_dashboard_page_draws_a_flows_stages(self):
        """The ribbon and the stage card show the run's own names and help."""
        self._run_page("dashboard.html", self.PLAIN_FIXTURE + """
          Date.now = () => T0 + 10*M;
          const state = {runId: "fixture", title: "Bug", flow: "diagnose", startedAt: iso(T0), updatedAt: iso(T0 + 9*M),
            stages: [{id: "investigate", status: "done", label: "Investigate", help: "The agent gathers <facts>.", weight: 2,
                      startedAt: iso(T0), finishedAt: iso(T0 + 5*M)},
                     {id: "cause", status: "active", label: "Cause", help: "The agent looks for the cause.", weight: 1, startedAt: iso(T0 + 5*M)}],
            tasks: [], journal: []};
          const html = render(state);
          assert.ok(html.includes("Investigate"), "no flow stage name");
          assert.ok(html.includes("The agent gathers &lt;facts&gt;."), "help missing or not escaped");
          assert.ok(html.includes(">Cause<"), "the stage card does not name the active stage");
          assert.ok(!/autopilot/i.test(html), "a diagnose run speaks of the autopilot");
          assert.ok(html.includes("kind <b>Fix</b>"), "no kind chip");
          assert.ok(!html.includes("mode <b>") && !html.includes("crew <b>"), "AutoPilot's knobs on a diagnose run");
          // an AutoPilot run keeps its chips and its words
          const ap = render({...state, flow: undefined, mode: "semi", crew: "standard",
                             stages: [{id: "context", status: "active", startedAt: iso(T0)}]});
          assert.ok(ap.includes("mode <b>") && ap.includes("The autopilot"));
        """)

    def test_index_tags_runs_by_flow(self):
        """The run list marks a run that is not AutoPilot's with a short word for its kind."""
        self._run_node("index.html", """
          assert.strictEqual(flowTag({flow: "improve"}), "Improvement");
          assert.strictEqual(flowTag({flow: "diagnose"}), "Fix");
          assert.strictEqual(flowTag({flow: "feature"}), "New design");
          assert.strictEqual(flowTag({flow: "review"}), "Review");
          assert.strictEqual(flowTag({flow: "autopilot"}), "");
          assert.strictEqual(flowTag({}), "");
          assert.strictEqual(flowTag({flow: "constructor"}), "");
        """)

    def test_index_one_line_summary(self):
        """The list page opens with one plain line: how many runs go and how many wait."""
        self._run_node("index.html", """
          const NOW = Date.parse("2026-10-29T12:00:00Z");
          const iso = h => new Date(NOW - h * 3600 * 1000).toISOString();
          const act = {status: "active", updatedAt: iso(1)};
          const wait = {...act, waiting: {kind: "plan", since: iso(1)}};
          const old = {status: "active", updatedAt: iso(30)};
          const fin = {status: "finished", finishedAt: iso(2)};
          assert.strictEqual(listSummary([], NOW), "No runs yet.");
          assert.strictEqual(listSummary(undefined, NOW), "No runs yet.");
          assert.strictEqual(listSummary([fin], NOW), "Nothing is running right now.");
          assert.strictEqual(listSummary([wait, fin], NOW), "1 run in progress. 1 is waiting for you.");
          assert.strictEqual(listSummary([act, wait, fin], NOW), "2 runs in progress. 1 is waiting for you.");
          assert.strictEqual(listSummary([act, act, act, act, act], NOW), "5 runs in progress.");
          assert.strictEqual(listSummary([act, wait, wait, old], NOW),
                             "4 runs in progress. 2 are waiting for you. 1 has been silent for a long time.");
        """)

    def test_index_page_shows_the_summary_and_keeps_the_links(self):
        self._run_page("index.html", """
          window.REGISTRY = {runs: [
            {runId: "a--1", title: "First", status: "active", startedAt: new Date().toISOString(),
             updatedAt: new Date().toISOString(), waiting: {kind: "plan", since: new Date().toISOString()}},
            {runId: "b--2", title: "Second", status: "finished", startedAt: "2026-10-28T10:00:00Z",
             finishedAt: "2026-10-28T12:00:00Z"}]};
          EVER_LOADED = true;
          render();
          const html = ROOT.innerHTML;
          assert.ok(html.includes("1 run in progress. 1 is waiting for you."), html);
          assert.ok(html.includes('href="dashboard.html?run=a--1"'));
          assert.ok(html.includes('href="dashboard.html?run=b--2"'));
          assert.ok(html.includes("Finished · 100 %"));
        """)


class StaticContractTests(unittest.TestCase):
    """What has no runtime here: console encoding and the pages' dependency freedom."""

    def test_console_output_is_ascii(self):
        # cp1252 console, and argparse prints __doc__ on --help (rule mcp-python 3b)
        source = MODULE_PATH.read_text(encoding="utf-8")
        bad = sorted({ch for ch in source if ord(ch) > 127})
        self.assertEqual(bad, [], "non-ASCII in run_state.py: %r" % bad)
        self.assertTrue(MOD.__doc__.isascii())

    def test_pages_stay_dependency_free(self):
        # no build step, no origin, works over file://
        for name in ("dashboard.html", "index.html"):
            with self.subTest(page=name):
                page = (TOOL_DIR / name).read_text(encoding="utf-8")
                self.assertNotIn("fetch(", page)
                self.assertNotIn('src="http', page)
                self.assertNotIn("<link", page)
                self.assertIn("registry.js", page)

    def test_pages_wire_the_tested_decisions_in(self):
        """The node tooth proves the decisions; this proves the page calls them."""
        page = (TOOL_DIR / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("identityVerdict(st, RUN_ID)", page)
        self.assertIn("pollFatal(FAILS)", page)
        self.assertIn("shouldRedirect(window.REGISTRY, true)", page)
        self.assertIn('"runs/" + encodeURIComponent(RUN_ID) + "/state.js"', page)
        self.assertIn('location.replace("index.html")', page)

        index = (TOOL_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("registryStatus(EVER_LOADED, REG_FAILS)", index)
        self.assertIn("partition(window.REGISTRY?.runs, Date.now())", index)
        self.assertIn("dashboard.html?run=${encodeURIComponent(id)}", index)
        self.assertIn("registry.js?t=", index)

    def test_every_elapsed_clock_on_the_page_leaves_the_waits_out(self):
        """The node tooth proves workedMs; this proves every clock the page draws uses it.
        The one exception is the wait's own clock, which measures the wait itself."""
        page = (TOOL_DIR / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("const W = waitSpans(state, nowMs)", page)
        self.assertIn("workedMs(a, b, spans)", page)
        calls = re.findall(r"(?<!function )\bdur\(([^()]*)\)", page)
        self.assertGreaterEqual(len(calls), 5, calls)     # run, stage card, ribbon x2, task
        for args in calls:
            with self.subTest(call=args):
                if args.startswith("waiting.since"):
                    continue
                self.assertEqual(args.split(",")[-1].strip(), "W")

    def test_pages_wire_the_wait_state_in(self):
        page = (TOOL_DIR / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("isWaiting(state)", page)
        self.assertIn("tabTitle(window.STATE, BASE_TITLE)", page)
        self.assertIn("esc(waiting.note)", page)              # the note is data, not markup
        self.assertIn("--wait:", page)                        # its own colour token
        index = (TOOL_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("runState(entry, Date.now())", index)
        self.assertIn("listTitle(window.REGISTRY?.runs, Date.now(), BASE_TITLE)", index)

    def test_pages_wire_the_consistency_decisions_in(self):
        page = (TOOL_DIR / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("staleBadge(state, Date.now())", page)
        self.assertIn("esc(stageCaption(s, t))", page)
        self.assertIn("progress(state)", page)
        index = (TOOL_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("staleBadge(entry, Date.now())", index)

    def test_counters_are_coerced_before_interpolation(self):
        """state.js is a file anything can write; a string there would be raw markup."""
        page = (TOOL_DIR / "dashboard.html").read_text(encoding="utf-8")
        for raw in ("${t.tests.passed}", "${t.tests.failed}",
                    "${state.tests.passed}", "${state.tests.failed}"):
            self.assertNotIn(raw, page)
        self.assertIn("num(t.tests.passed)", page)
        self.assertIn("num(state.tests.passed)", page)


if __name__ == "__main__":
    unittest.main()
