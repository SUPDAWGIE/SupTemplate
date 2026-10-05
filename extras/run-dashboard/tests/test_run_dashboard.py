"""Teeth for the multi-run dashboard writer (run_state.py).

Editor-free, network-free, fast tier. Every case repoints the module's single BASE path at
a fresh temp dir, so nothing here can touch a live run under production/run-dashboard/.

The acceptance scenarios are named in the test names: 1 isolation, 3 finish-one,
4 same slug, 5 killed writer, 7 ambiguity refusal.

The pages' decision logic is EXECUTED, not grepped: both HTML files carry a pure
DECISIONS-BEGIN/END block, and NodeDecisionTests slices it out and runs it under node.
That block is the only JS with teeth, so routing and identity decisions belong in it.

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
            out = subprocess.run([node, str(js)], capture_output=True, text=True)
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


class StaticContractTests(unittest.TestCase):
    """What has no runtime here: console encoding and the pages' dependency freedom."""

    def test_console_output_is_ascii(self):
        # cp1252 console, and argparse prints __doc__ on --help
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
