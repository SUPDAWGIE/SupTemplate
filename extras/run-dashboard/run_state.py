#!/usr/bin/env python3
"""Run-dashboard state writer.

Every run owns an immutable ID and its own state file; nothing a second run does can
touch the first one's telemetry. One JSON file per run (`runs/<run-id>/state.js`) is the
truth, `registry.js` is the index over them, and the two HTML pages beside them are the
only human view. Every write goes through here rather than through a hand-edit, because a
mangled state file leaves the page showing "state not read yet" with a perfectly good run
behind it - the one failure mode the upstream framework names for this file.

    run_state.py init --slug search-filters --title "..." [--mode semi]   # prints RUN_ID=<id>
    run_state.py init --slug fix-login --flow diagnose               # improve|diagnose|feature|review
    run_state.py stage implement --status active --run <id> [--note "3 of 8"]
    run_state.py task  04 --status in-progress --run <id>
    run_state.py task  04 --status done --tests 420/0 --commit a1b2c3d --run <id>
    run_state.py task  04 --what "..." --did "..." --checked "..." --run <id>   # also `stage`
    run_state.py log   "what happened, one or two plain sentences" [--ref 04] --run <id>
    run_state.py set   requirements.done 9 --run <id>
    run_state.py ask   plan --note "plan posted in chat" --run <id>   # waiting for the owner
    run_state.py answered --run <id>                                 # the owner replied
    run_state.py adopt --run <id>     # this Claude Code session continues the run (after a handoff)
    run_state.py serve                          # one server for every run, prints the URL
    run_state.py finish --run <id>
    run_state.py check --run <id> | --all          # what a reader would find wrong; exit 1 if any
    run_state.py finish-stale --older-than 24 [--dry-run]   # close abandoned runs as "stale"
    run_state.py prune [--keep 20] [--close-stale 24]

A stage moved to active or done skips every earlier stage still pending, and `finish`
skips every stage still pending (the active one becomes done): a finished run reads as
the whole road travelled, not as a run stuck at 69 %.

`--flow` picks the stage list: AutoPilot's nine stages by default, or the own stages of
/sup-improve (improve), /sup-diagnose (diagnose), /sup-design-feature (feature), and a
review of a recording, report or test data (review). A flow's stages carry their name, help and weight.

A stage or task can carry three short plain-language parts, `--what` (what it is),
`--did` (what was done) and `--checked` (how it was checked), which the page opens on a
tap; an empty value clears a part. Every run keeps a `journal`: stage and task status
changes, waits, answers and the finish are recorded by the writer itself, and `log` adds
the agent's own note. The journal keeps the newest JOURNAL_MAX entries.

The run is resolved as `--run` > RUN_DASHBOARD_ID > the single unfinished run, and
never guessed among two: an ambiguous write is refused with the candidate IDs, because
writing the wrong run's telemetry is worse than writing none.

While the run waits for the owner (`ask`), the page's clocks leave that time out.
`answered` closes the wait, and so does any later stage, task or finish event, so a
forgotten `answered` cannot stop the clocks for good.

Timestamps in the state are written from the clock at the moment of the call, local time
with offset - a column of times all ending in :00 is the visible tell that they were
filled in from memory. The run-ID stamp is UTC instead, so IDs sort and survive DST.

Console output here stays ASCII: the Windows console is cp1252 and this docstring is
printed by `--help` (argparse `description=__doc__`), so it is console output too.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Windowless hosts (desktop panes, agents) must not flash a console per child process.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def _find_repo() -> Path:
    """First ancestor of this file holding `.git` or `CLAUDE.md`; else two levels up.

    The tool is installed as `<repo>/tools/run_dashboard/run_state.py`, so `parents[2]`
    is the normal answer; walking up keeps it right if the folder sits deeper.
    """
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".git").exists() or (parent / "CLAUDE.md").exists():
            return parent
    return here.parents[2]


REPO = _find_repo()
TEMPLATE_DIR = Path(__file__).resolve().parent
TEMPLATES = ("dashboard.html", "index.html")

# The one path everything else is derived from. Tests repoint this; nothing below caches
# a path at import time, so a monkeypatched BASE moves the whole tree in one assignment.
BASE = REPO / "production" / "run-dashboard"

DEFAULT_PORT = 63100
SLUG_RE = re.compile(r"^[a-z0-9-]{2,24}$")
FRESH_HOURS = 24        # older unfinished runs stop counting as "the current run"
KEEP_FINISHED = 20      # bounded retention, enforced on every init
LOCK_TIMEOUT = 5.0      # seconds to wait for the registry lock before refusing
LOCK_STALE = 30.0       # a lock older than this belonged to a process that died
JOURNAL_MAX = 300       # journal entries kept per run, newest last
ABOUT_PARTS = ("what", "did", "checked")


def base() -> Path:
    return BASE


def registry_path() -> Path:
    return base() / "registry.js"


def lock_path() -> Path:
    return base() / "registry.lock"


def runs_dir() -> Path:
    return base() / "runs"


def run_dir(run_id: str) -> Path:
    return runs_dir() / run_id


def state_path(run_id: str | None) -> Path:
    return base() / "state.js" if run_id is None else run_dir(run_id) / "state.js"


def pid_path() -> Path:
    return base() / "serve.pid"


def whoami_path() -> Path:
    return base() / "whoami.json"


# The pipeline's phases, in order, with the weight each carries in the progress bar.
# Weights are wall-clock shares, not importance: implementation dominates every real run.
STAGES = [
    ("context", 1), ("interview", 1), ("design", 2), ("clarify", 1), ("contract", 1),
    ("taskmap", 1), ("implement", 6), ("review", 2), ("ship", 1),
]
STAGE_IDS = [s for s, _ in STAGES]


# The everyday skills' own stage lists (flows.json beside this file), each stage with its
# page name, its progress weight and one plain sentence of what it is for. `init` copies
# them into the state, so a run describes itself and the page needs no table per flow.
# They live in JSON because this source stays ASCII (the console is cp1252). AutoPilot is
# not there: its runs keep bare stages named by the page's own tables, as before flows.
FLOWS = {k: v for k, v in json.loads((Path(__file__).resolve().parent / "flows.json")
                                     .read_text(encoding="utf-8")).items()
         if not k.startswith("_")}
FLOW_NAMES = ("autopilot", *FLOWS)


def flow_stages(flow: str) -> list[dict]:
    """A fresh run's stage list for `flow`."""
    if flow in FLOWS:
        return [{**stage, "status": "pending"} for stage in FLOWS[flow]]
    return [{"id": s, "status": "pending"} for s in STAGE_IDS]


STATUSES = ("pending", "active", "done", "skipped", "failed")
TASK_STATUSES = ("pending", "in-progress", "review", "repair", "done", "failed")
# What a run can be waiting for the owner about. `other` keeps the list closed without
# forcing a wrong label onto a question nobody foresaw.
WAIT_KINDS = ("briefing", "plan", "action", "stop", "other")


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _echo(what: str, value) -> None:
    """One short ASCII confirmation per mutating call.

    `task` / `set` / `stage` used to succeed in silence, so a mistyped command looked
    exactly like a working one. The already-parsed lines
    of `init` / `serve` / `list` / `finish` are untouched - other sessions grep them.
    """
    if not isinstance(value, str):
        try:
            value = json.dumps(value, separators=(",", ":"))
        except (TypeError, ValueError):
            value = str(value)
    value = value.encode("ascii", "replace").decode("ascii").replace("\n", " ")
    if len(value) > 60:
        value = value[:57] + "..."
    print(f"{what} -> {value}")


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        stamp = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.astimezone()


# ---------------------------------------------------------------- file plumbing

def _retry(fn, attempts: int = 25, delay: float = 0.04):
    """Windows has no FILE_SHARE_DELETE, so any concurrent reader breaks a rename.

    Every mutating file op goes through here - the poll loop reading `state.js` while we
    replace it is exactly the reader that turns a correct write into a PermissionError.
    """
    for attempt in range(attempts):
        try:
            return fn()
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)


def _write_js(path: Path, var: str, payload: dict) -> None:
    """Write a `window.<VAR> = {...}` file the way a polled file must be written.

    The body lands in a sibling `.tmp` first and arrives at `path` by rename. A reader
    that opens the file at any instant sees the whole previous version or the whole new
    one, and a writer killed mid-call leaves the old file intact plus a stray `.tmp`.
    Nothing here may ever open `path` for writing directly.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    body = f"window.{var} =\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    _retry(lambda: tmp.write_text(body, encoding="utf-8"))
    _retry(lambda: tmp.replace(path))


def _read_js(path: Path, var: str) -> dict | None:
    if not path.exists():
        return None
    text = _retry(lambda: path.read_text(encoding="utf-8"))
    body = re.sub(r"^\s*window\.%s\s*=\s*" % var, "", text, count=1)
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        sys.exit(f"{path} does not parse ({exc}) - fix or delete it")


# ---------------------------------------------------------------- registry + lock

class LockBusy(RuntimeError):
    pass


def _lock_holder(path: Path) -> str | None:
    """The token written into a lock file, or None if it is unreadable/gone."""
    try:
        return path.read_text(encoding="utf-8").splitlines()[0].strip() or None
    except (OSError, IndexError):
        return None


def _reap_stale(lock: Path, observed: str | None) -> bool:
    """Rename the stale lock away, THEN check we took the one we observed.

    A lock is only safe to break by identity. Renaming and re-reading is the only
    sequence that can tell "the dead holder I saw" from "a live holder that grabbed it
    in the microsecond between my stat and my rename" - if the token disagrees, the file
    goes straight back and the caller keeps waiting.
    """
    away = lock.with_name(f"{lock.name}.stale-{os.getpid()}-{secrets.token_hex(3)}")
    try:
        lock.rename(away)
    except OSError:
        return False
    if _lock_holder(away) != observed:
        try:
            away.rename(lock)          # not ours to break; put it back untouched
            return False
        except OSError:
            away.unlink(missing_ok=True)   # a third holder exists now; drop our copy
            return False
    away.unlink(missing_ok=True)
    return True


def _acquire_lock(timeout: float | None = None) -> str:
    """Take the registry lock; returns the holder token needed to release it."""
    # resolved at call time, not bound as a default: a default arg freezes the module
    # constant at import and silently ignores anyone who repoints it
    timeout = LOCK_TIMEOUT if timeout is None else timeout
    lock = lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)
    token = f"{os.getpid()}-{secrets.token_hex(4)}"
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{token}\n{now()}\n".encode("utf-8"))
            os.close(fd)
            return token
        except FileExistsError:
            observed = _lock_holder(lock)
            try:
                age = time.time() - lock.stat().st_mtime
            except OSError:
                age = 0.0
            if age > LOCK_STALE:
                _reap_stale(lock, observed)
                continue
            if time.monotonic() >= deadline:
                raise LockBusy(
                    f"registry lock held for more than {timeout:.0f}s by {observed or 'unknown'}: "
                    f"{lock} - delete it if no run_state.py is running"
                )
            time.sleep(0.05)


def _release_lock(token: str) -> None:
    """Release only OUR lock. Releasing one we no longer hold frees a live writer's."""
    lock = lock_path()
    holder = _lock_holder(lock)
    if holder is None:
        return
    if holder != token:
        print(f"warning: registry lock now held by {holder}, not releasing it")
        return
    # rename-then-delete: delete-on-close makes the very next acquire fail ACCESS_DENIED
    gone = lock.with_name(f"{lock.name}.done-{os.getpid()}-{secrets.token_hex(3)}")
    try:
        _retry(lambda: lock.rename(gone))
    except OSError:
        lock.unlink(missing_ok=True)
        return
    gone.unlink(missing_ok=True)


def read_registry() -> dict:
    reg = _read_js(registry_path(), "REGISTRY")
    if not isinstance(reg, dict):
        return {"runs": []}
    reg.setdefault("runs", [])
    return reg


def write_registry(reg: dict) -> None:
    _write_js(registry_path(), "REGISTRY", reg)


def edit_registry(mutate, soft: bool = False, timeout: float | None = None) -> bool:
    """Read-modify-write the registry under the lock. `soft` warns instead of exiting.

    Keep the critical section to the read, the mutation and the write. Anything slow -
    an rmtree, a subprocess - belongs outside it: a hold that outlives LOCK_STALE gets
    reaped under the holder, which is the one way two writers end up in here at once.
    """
    try:
        token = _acquire_lock(timeout)
    except LockBusy as exc:
        if soft:
            print(f"warning: registry not updated ({exc})")
            return False
        sys.exit(str(exc))
    try:
        reg = read_registry()
        mutate(reg)
        write_registry(reg)
    finally:
        _release_lock(token)
    return True


def entry_of(reg: dict, run_id: str) -> dict | None:
    return next((r for r in reg["runs"] if r.get("runId") == run_id), None)


# ---------------------------------------------------------------- run resolution

def mint_run_id(slug: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    return f"{slug}--{stamp}--{secrets.token_hex(2)}"


def claim_run_dir(slug: str, attempts: int = 8) -> str:
    """Mint an ID and CREATE its directory in one step.

    Checking `exists()` and then creating is two steps with a gap; two inits of the same
    slug in the same second that draw the same 4 hex digits would both pass the check and
    then share a directory. `mkdir(exist_ok=False)` is the atomic claim.
    """
    for _ in range(attempts):
        run_id = mint_run_id(slug)
        try:
            run_dir(run_id).mkdir(parents=True, exist_ok=False)
            return run_id
        except FileExistsError:
            continue
    sys.exit(f"could not mint a free run ID for slug {slug!r} after {attempts} tries")


def _is_stale(entry: dict) -> bool:
    stamp = _parse_iso(entry.get("updatedAt") or entry.get("startedAt"))
    if stamp is None:
        return True
    return datetime.now().astimezone() - stamp > timedelta(hours=FRESH_HOURS)


def legacy_singleton_live() -> bool:
    """True when the root state.js is a pre-run-ID run that has not been closed."""
    state = _read_js(state_path(None), "STATE")
    if not isinstance(state, dict):
        return False
    return not state.get("runId") and not state.get("finishedAt")


def _refuse(reg: dict, why: str) -> None:
    lines = [why, "candidates:"]
    unfinished = [r for r in reg["runs"] if r.get("status") != "finished"]
    if not unfinished:
        lines.append("  (none unfinished - run `init` first)")
    for entry in sorted(unfinished, key=lambda r: r.get("startedAt") or ""):
        lines.append(f"  {entry['runId']}" + ("  (stale?)" if _is_stale(entry) else ""))
    lines.append("pass --run <id> or set RUN_DASHBOARD_ID=<id>")
    sys.exit("\n".join(lines))


def resolve_run(requested: str | None) -> str | None:
    """Return the run ID a write belongs to, or None for the legacy singleton.

    Order: --run > RUN_DASHBOARD_ID > exactly one fresh unfinished run > refuse.
    """
    reg = read_registry()
    asked = requested or os.environ.get("RUN_DASHBOARD_ID") or None

    if asked:
        if entry_of(reg, asked):
            return asked
        by_slug = [r for r in reg["runs"]
                   if r.get("slug") == asked and r.get("status") != "finished"]
        if len(by_slug) == 1:
            return by_slug[0]["runId"]
        if len(by_slug) > 1:
            _refuse(reg, f"slug {asked!r} matches {len(by_slug)} unfinished runs")
        sys.exit(f"no run {asked!r} in {registry_path()}")

    if not reg["runs"]:
        # The one narrow legacy step: an untouched tree that still holds a pre-run-ID
        # singleton keeps working. Once ANY run is registered, writers never fall back.
        if state_path(None).exists():
            print("warning: writing the legacy singleton state.js (no runs registered yet)")
            return None
        sys.exit(f"no runs registered in {registry_path()} - run `init` first")

    # A shell that started on the singleton and never learned about run IDs would
    # otherwise be handed the NEXT session's run and quietly overwrite its telemetry -
    # the exact swap this rework exists to kill, just one level up.
    if legacy_singleton_live():
        _refuse(reg, "an unfinished legacy singleton is still open at "
                     f"{state_path(None)}, and per-run entries exist too - "
                     "refusing to guess whether this write is the old run or a new one")

    fresh = [r for r in reg["runs"]
             if r.get("status") != "finished" and not _is_stale(r)]
    if len(fresh) == 1:
        return fresh[0]["runId"]
    if not fresh:
        _refuse(reg, "no unfinished run updated in the last "
                     f"{FRESH_HOURS}h - say which run this write belongs to")
    _refuse(reg, f"{len(fresh)} runs are active - refusing to guess which one this write is for")
    return None  # unreachable; _refuse exits


# ---------------------------------------------------------------- state io

def load(run_id: str | None) -> dict:
    path = state_path(run_id)
    state = _read_js(path, "STATE")
    if state is None:
        sys.exit(f"no run state at {path} - run `init` first")
    return state


def save(run_id: str | None, state: dict) -> None:
    stamp = now()
    state["updatedAt"] = stamp
    _write_js(state_path(run_id), "STATE", state)
    if run_id is None:
        return
    waiting = state.get("waiting")

    def touch(reg: dict) -> None:
        entry = entry_of(reg, run_id)
        if entry is not None:
            entry["updatedAt"] = stamp
            # the run list reads only the registry, so an open wait is mirrored here; no
            # key at all when nothing waits, so older entries keep their exact shape
            if isinstance(waiting, dict) and waiting:
                entry["waiting"] = {"kind": waiting.get("kind"), "since": waiting.get("since")}
            else:
                entry.pop("waiting", None)

    # soft: the state write already landed, and a missed registry touch costs one stale
    # column on the index page, not the write
    edit_registry(touch, soft=True)


def guard_writable(run_id: str | None) -> None:
    if run_id is None:
        return
    entry = entry_of(read_registry(), run_id)
    if entry is not None and entry.get("status") == "finished":
        sys.exit(f"run {run_id} is finished - it is a record now, start a new run with `init`")


def copy_templates() -> None:
    """Refresh the pages beside the runs, tmp-then-replace, never fatally.

    A live page being polled by a browser is a reader; copying onto it in place both
    truncates it mid-read and fails on Windows. And a template that cannot be refreshed
    is not a reason to lose a run - the copy already there still works.
    """
    base().mkdir(parents=True, exist_ok=True)
    for name in TEMPLATES:
        src = TEMPLATE_DIR / name
        if not src.exists():
            continue
        dst = base() / name
        tmp = dst.with_name(dst.name + ".tmp")
        try:
            _retry(lambda s=src, t=tmp: shutil.copyfile(s, t))
            _retry(lambda t=tmp, d=dst: t.replace(d))
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            print(f"warning: could not refresh {name} ({exc}); keeping the copy already there")


# ---------------------------------------------------------------- server identity

def _process_alive(pid: int) -> bool:
    if sys.platform == "win32":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                             capture_output=True, text=True, creationflags=_NO_WINDOW)
        return str(pid) in (out.stdout or "")
    try:
        os.kill(pid, 0)
    except (OSError, ProcessLookupError):
        return False
    return True


def _probe_whoami(port: int) -> dict | None:
    """GET whoami.json off the port. A port answering is not the same as OUR server
    answering - another checkout's dashboard on 63100 would serve someone else's runs."""
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/whoami.json?t={int(time.time())}", timeout=1.5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
        return None


def _is_ours(who: dict | None) -> bool:
    return bool(who) and who.get("repo") == str(REPO)


def _write_whoami(port: int, pid: int) -> None:
    _retry(lambda: whoami_path().write_text(
        json.dumps({"repo": str(REPO), "port": port, "pid": pid, "startedAt": now()},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8"))


def _stamp_pid(port: int, pid: int) -> None:
    _retry(lambda: pid_path().write_text(f"{port} {pid}\n", encoding="utf-8"))


def read_pid_file() -> tuple[int, int] | None:
    path = pid_path()
    if not path.exists():
        return None
    try:
        port, _, pid = path.read_text(encoding="utf-8").strip().partition(" ")
        return int(port), int(pid)
    except (OSError, ValueError):
        return None


def live_server() -> int | None:
    """The port of a verified-ours running server, or None (deleting a stale pid file).

    Both halves matter: a PID alone is recycled by the OS after a reboot, and a port
    alone can be anything. Only alive AND identified counts as our server.
    """
    found = read_pid_file()
    if found is None:
        return None
    port, pid = found
    if _process_alive(pid) and _is_ours(_probe_whoami(port)):
        return port
    pid_path().unlink(missing_ok=True)
    return None


def _port_free(port: int) -> bool:
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _ephemeral_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _serving(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/index.html", timeout=1) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError):
        return False


def run_url(port: int, run_id: str | None) -> str:
    tail = "dashboard.html" if run_id is None else f"dashboard.html?run={run_id}"
    return f"http://localhost:{port}/{tail}"


# ---------------------------------------------------------------- wait state

def session_id() -> str | None:
    """The Claude Code session running this command, if any.

    Recorded at `init` so tooling inside a session can find the run that session started. A
    shell outside Claude Code has none, and its run simply belongs to no session.
    """
    return (os.environ.get("CLAUDE_CODE_SESSION_ID") or "").strip() or None


def _close_wait(state: dict, stamp: str, by: str) -> dict | None:
    """End an open wait for the owner: the interval moves to `waits`, the clocks resume.

    Returns the closed interval, or None when it recorded nothing. A state written before
    the wait state existed carries no `waiting` key and is left exactly as it is.
    """
    open_wait = state.get("waiting")
    if open_wait is None:
        return None
    state["waiting"] = None
    if not isinstance(open_wait, dict) or not open_wait:
        return None          # hand-written junk or {}: cleared, but there is no interval
    closed = dict(open_wait, until=stamp, closedBy=by)
    waits = state.get("waits")
    if not isinstance(waits, list):
        waits = state["waits"] = []
    waits.append(closed)
    return closed


def _journal(state: dict, kind: str, stamp: str | None = None, **fields) -> None:
    """Append one journal entry. The page turns kind/id/status into plain words."""
    journal = state.get("journal")
    if not isinstance(journal, list):
        journal = state["journal"] = []
    entry = {"at": stamp or now(), "kind": kind}
    entry.update({k: v for k, v in fields.items() if v is not None})
    journal.append(entry)
    if len(journal) > JOURNAL_MAX:
        del journal[:len(journal) - JOURNAL_MAX]


def _set_about(item: dict, args) -> None:
    """Write the --what/--did/--checked parts given; an empty value removes that part."""
    about = item.get("about") if isinstance(item.get("about"), dict) else {}
    for part in ABOUT_PARTS:
        value = getattr(args, part, None)
        if value is None:
            continue
        value = value.strip()
        if value:
            about[part] = value
        else:
            about.pop(part, None)
    if about:
        item["about"] = about
    else:
        item.pop("about", None)


# ---------------------------------------------------------------- commands

def new_state(args, run_id: str, stamp: str) -> dict:
    return {
        "runId": run_id,
        "slug": args.slug,
        "title": args.title or args.slug,
        "mode": args.mode,
        "size": args.size,
        "crew": args.crew,
        "briefFile": args.brief,
        "designFile": args.design,
        "sessionId": session_id(),
        "startedAt": stamp,
        "updatedAt": stamp,
        "finishedAt": None,
        "waiting": None,
        "waits": [],
        "flow": args.flow,
        "stages": flow_stages(args.flow),
        "requirements": {"total": 0, "done": 0, "inTask": 0, "inDesign": 0,
                         "placeholder": 0, "deferred": 0, "dropped": 0},
        "tasks": [],
        "tests": None,
        "debt": {"placeholders": [], "assumptions": [], "ownerDeferred": []},
        "blind": None,
        "concerns": [],
        "journal": [],
    }


def cmd_init(args) -> None:
    if getattr(args, "force", False):
        sys.exit("--force is gone: every `init` mints its own run ID and its own state "
                 "directory, so a new run never overwrites an old one. Drop the flag.")
    if not SLUG_RE.match(args.slug or ""):
        sys.exit(f"slug {args.slug!r} is not [a-z0-9-]{{2,24}} - it becomes a directory name")

    run_id = claim_run_dir(args.slug)
    stamp = now()
    copy_templates()
    state = new_state(args, run_id, stamp)
    _write_js(state_path(run_id), "STATE", state)

    def register(reg: dict) -> None:
        reg["runs"].append({
            "runId": run_id,
            "slug": args.slug,
            "title": args.title or args.slug,
            "status": "active",
            "startedAt": stamp,
            "updatedAt": stamp,
            "finishedAt": None,
            "flow": args.flow,
            # here as well as in the state, so a session finds its run in one read
            "sessionId": state["sessionId"],
            "state": f"runs/{run_id}/state.js",
        })

    edit_registry(register)
    prune_runs()

    print(f"RUN_ID={run_id}")
    print(f"run state: {state_path(run_id)}")
    port = live_server()
    if port is not None:
        print(run_url(port, run_id))
    else:
        print("no server running - `run_state.py serve` prints the URL")


def cmd_stage(args) -> None:
    run_id = resolve_run(args.run)
    guard_writable(run_id)
    state = load(run_id)
    # the run's own stage list is the authority: a diagnose run has no `interview`
    ids = [s.get("id") for s in state.get("stages") or [] if isinstance(s, dict)]
    if args.id not in ids:
        sys.exit(f"unknown stage {args.id!r} for this run ({state.get('flow') or 'autopilot'}); "
                 f"one of {', '.join(str(i) for i in ids)}")
    for index, stage in enumerate(state["stages"]):
        if stage["id"] != args.id:
            continue
        if args.status in ("active", "done"):
            # the run has moved past every stage before this one that never started: it
            # skipped them, and a stage left `pending` behind the work reads as a stuck run
            _skip_pending(state["stages"][:index])
        if args.status and args.status != stage.get("status"):
            _journal(state, "stage", id=args.id, status=args.status)
        if args.status:
            stage["status"] = args.status
            if args.status == "active":
                stage.setdefault("startedAt", now())
            elif args.status in ("done", "failed", "skipped"):
                stage.setdefault("startedAt", now())
                stage["finishedAt"] = now()
        if args.note:
            stage["note"] = args.note
        _set_about(stage, args)
        # a stage event means the work moved on, so an unanswered wait ends here
        closed = _close_wait(state, now(), f"stage {args.id}")
        save(run_id, state)
        _echo(f"stage {args.id}", stage["status"])
        if closed:
            _echo("wait closed", closed.get("kind") or "?")
        return
    sys.exit(f"stage {args.id} missing from state")


def _parse_tests(raw: str | None) -> dict | None:
    if not raw:
        return None
    passed, _, failed = raw.partition("/")
    return {"passed": int(passed), "failed": int(failed or 0)}


def cmd_task(args) -> None:
    run_id = resolve_run(args.run)
    guard_writable(run_id)
    state = load(run_id)
    task = next((t for t in state["tasks"] if t["id"] == args.id), None)
    if task is None:
        task = {"id": args.id, "title": args.title or args.id, "requirements": [],
                "deps": [], "wave": args.wave or 1, "zone": args.zone or [],
                "layer": args.layer, "status": "pending",
                "retries": 0, "repairs": 0, "handoffs": 0,
                "tests": None, "commit": None, "concerns": []}
        state["tasks"].append(task)
    for key, value in (("title", args.title), ("wave", args.wave), ("layer", args.layer),
                       ("commit", args.commit)):
        if value is not None:
            task[key] = value
    if args.zone:
        task["zone"] = args.zone
    if args.deps is not None:
        task["deps"] = args.deps
    if args.requirements is not None:
        task["requirements"] = args.requirements
    if args.tests:
        task["tests"] = _parse_tests(args.tests)
    for counter in ("retries", "repairs", "handoffs"):
        if getattr(args, f"bump_{counter}"):
            task[counter] = task.get(counter, 0) + 1
    _set_about(task, args)
    if args.status and args.status != task.get("status"):
        _journal(state, "task", id=args.id, status=args.status)
    if args.status:
        task["status"] = args.status
        # review and repair are running states too - a task sitting in review for twenty
        # minutes did not take four, and a row with no clock reads as nothing happening.
        if args.status in ("in-progress", "review", "repair"):
            task.setdefault("startedAt", now())
        elif args.status in ("done", "failed"):
            task.setdefault("startedAt", now())
            task["finishedAt"] = now()
    state["tasks"].sort(key=lambda t: (t.get("wave") or 0, t["id"]))
    # a task event means the work moved on, so an unanswered wait ends here
    closed = _close_wait(state, now(), f"task {args.id}")
    save(run_id, state)
    _echo(f"task {args.id}", task["status"])
    if closed:
        _echo("wait closed", closed.get("kind") or "?")


def cmd_set(args) -> None:
    run_id = resolve_run(args.run)
    guard_writable(run_id)
    state = load(run_id)
    node = state
    *path, leaf = args.path.split(".")
    for key in path:
        step = node.get(key)
        # `tests` and `blind` are born None, and setdefault walks straight into that -
        # `set tests.passed 420` used to die on NoneType instead of filling the field in
        if not isinstance(step, dict):
            step = {}
            node[key] = step
        node = step
    try:
        node[leaf] = json.loads(args.value)
    except json.JSONDecodeError:
        node[leaf] = args.value
    save(run_id, state)
    _echo(f"set {args.path}", node[leaf])


def cmd_adopt(args) -> None:
    """Make the Claude Code session running this command the run's owner.

    A session that continues another session's run (after a handoff) is another process
    with another id, and tooling finds "its" run by the registry's `sessionId`. `set sessionId` would write only the state, so this writes `sessionId` into
    the state and then the registry entry, both while it holds the registry lock, and checks
    there that the run is not finished. Writers that touch only the state (`set`, `stage`,
    `task`) do not take that lock. If the registry write fails after the state write, the
    state has moved and the entry has not: run `adopt` again.
    """
    sid = session_id()
    if sid is None:
        sys.exit("adopt needs CLAUDE_CODE_SESSION_ID: run it from the Claude Code session "
                 "that continues the run")
    run_id = resolve_run(args.run)
    if run_id is None:
        sys.exit("adopt needs a registered run; the legacy singleton has no registry entry")
    guard_writable(run_id)      # an early, friendly refusal; the binding check is under the lock
    stamp = now()
    previous: dict = {}

    def move(reg: dict) -> None:
        entry = entry_of(reg, run_id)
        if entry is None:
            sys.exit(f"no run {run_id!r} in {registry_path()}")
        state = load(run_id)
        # checked again here: the run may have finished since the early check
        if entry.get("status") == "finished" or state.get("finishedAt"):
            sys.exit(f"run {run_id} is finished - it is a record now, start a new run with `init`")
        previous["id"] = state.get("sessionId")
        state["sessionId"] = sid
        state["updatedAt"] = stamp
        _write_js(state_path(run_id), "STATE", state)
        entry["sessionId"] = sid
        entry["updatedAt"] = stamp

    edit_registry(move)
    print(f"run {run_id} now belongs to session {sid} (was {previous.get('id') or 'none'})")


def cmd_ask(args) -> None:
    """The run stops for the owner: a briefing round, a plan to approve, an action only
    they can take, a stop condition. The page leaves this time out of every clock."""
    run_id = resolve_run(args.run)
    guard_writable(run_id)
    state = load(run_id)
    stamp = now()
    open_wait = state.get("waiting")
    if isinstance(open_wait, dict) and open_wait.get("kind") == args.kind:
        # the same question again (a second briefing round) is one continuous wait: the
        # clocks stopped at the first ask and stay stopped
        if args.note:
            open_wait["note"] = args.note
    else:
        _close_wait(state, stamp, "ask")
        state["waiting"] = {"kind": args.kind, "note": args.note, "since": stamp}
        _journal(state, "ask", stamp=stamp, status=args.kind)
    save(run_id, state)
    _echo("ask", args.kind)


def cmd_answered(args) -> None:
    run_id = resolve_run(args.run)
    guard_writable(run_id)
    state = load(run_id)
    if state.get("waiting") is None:
        # nothing to close, so nothing to write: a stray `answered` leaves no trace
        _echo("answered", "nothing was waiting")
        return
    closed = _close_wait(state, now(), "answered")
    _journal(state, "answered")
    save(run_id, state)
    _echo("answered", (closed or {}).get("kind") or "?")


def cmd_log(args) -> None:
    """The agent's own journal note: what happened, in one or two plain sentences."""
    text = (args.text or "").strip()
    if not text:
        sys.exit("log needs the note text - one or two plain sentences")
    run_id = resolve_run(args.run)
    guard_writable(run_id)
    state = load(run_id)
    _journal(state, "note", text=text, ref=(args.ref or "").strip() or None)
    save(run_id, state)
    _echo("log", f"{len(state['journal'])} entries")


def _skip_pending(stages: list) -> None:
    """Mark every never-started stage in `stages` skipped. No clocks: it never ran."""
    for stage in stages:
        if stage.get("status") == "pending":
            stage["status"] = "skipped"


def close_state(run_id: str | None, closed_as: str | None = None) -> bool:
    """Stop the clocks in the state file. False when they were already stopped.

    The active stage becomes done and every pending one skipped, so a finished run reads
    as the whole road travelled. `closed_as` ("stale") records why a run was closed by
    someone other than its own session.
    """
    state = load(run_id)
    if state.get("finishedAt"):
        return False
    for stage in state["stages"]:
        if stage["status"] == "active":
            stage["status"] = "done"
            stage["finishedAt"] = now()
    _skip_pending(state["stages"])
    if closed_as:
        state["closedAs"] = closed_as
    state["finishedAt"] = now()
    _journal(state, "finish", stamp=state["finishedAt"], status=closed_as)
    # a run that ends while waiting stops waiting at the instant its clocks stop
    _close_wait(state, state["finishedAt"], "finish")
    save(run_id, state)
    return True


def mark_finished(run_id: str, stamp: str | None, closed_as: str | None = None) -> bool:
    def mark(reg: dict) -> None:
        entry = entry_of(reg, run_id)
        if entry is not None:
            entry["status"] = "finished"
            entry["finishedAt"] = stamp or now()
            entry["updatedAt"] = entry["finishedAt"]
            entry.pop("waiting", None)     # a finished run waits for nobody
            if closed_as:
                entry["closedAs"] = closed_as

    # a finish is rare and important enough to wait longer than a routine touch
    return edit_registry(mark, soft=True, timeout=LOCK_TIMEOUT * 2)


def cmd_finish(args) -> None:
    run_id = resolve_run(args.run)
    closed = close_state(run_id)
    if run_id is None:
        print("legacy singleton closed; clocks stopped" if closed
              else "legacy singleton was already closed - nothing to do")
        return

    entry = entry_of(read_registry(), run_id)
    if entry is not None and entry.get("status") == "finished":
        print(f"run {run_id} is already finished - nothing to do")
        return

    # Reached whether or not the state was already closed: a run whose state says
    # finished while the registry still says active is the half-closed shape a lost lock
    # used to leave behind, and it keeps poisoning `--run`-less resolution until fixed.
    state = load(run_id)
    if not mark_finished(run_id, state.get("finishedAt")):
        sys.exit(f"run {run_id} is closed in {state_path(run_id)} but the registry still "
                 f"says active. Re-run `run_state.py finish --run {run_id}` once the lock "
                 f"at {lock_path()} is free; the retry is safe.")
    print(f"run {run_id} closed; clocks stopped" if closed
          else f"run {run_id} was closed already; registry reconciled")
    # The server is deliberately left running: finished runs stay reviewable, and other
    # runs may still be writing. Only `stop` stops it.


def prune_runs(keep: int | None = None) -> list[str]:
    """Delete the oldest FINISHED run directories beyond `keep`. Never touches live ones."""
    keep = KEEP_FINISHED if keep is None else keep
    doomed: list[str] = []

    def sweep(reg: dict) -> None:
        finished = [r for r in reg["runs"] if r.get("status") == "finished"]
        finished.sort(key=lambda r: r.get("finishedAt") or r.get("startedAt") or "")
        doomed.extend(e["runId"] for e in finished[:max(0, len(finished) - keep)])
        reg["runs"] = [r for r in reg["runs"] if r.get("runId") not in doomed]

    edit_registry(sweep, soft=True)

    # rmtree runs OUTSIDE the lock on purpose: deleting a fat run directory can take
    # longer than LOCK_STALE, and a hold that outlives it gets reaped under the holder
    dropped: list[str] = []
    for run_id in doomed:
        target = run_dir(run_id)
        try:
            if target.exists():
                _retry(lambda t=target: shutil.rmtree(t))
            dropped.append(run_id)
        except OSError as exc:
            print(f"warning: {target} could not be deleted ({exc}); its registry entry is gone")
    return dropped


def _last_seen(entry: dict, state: dict | None) -> datetime | None:
    """The run's last sign of life: the later of the registry's and the state's clock.

    The registry touch is soft (a busy lock skips it), so the state file can be newer;
    reading only the registry would call a live run abandoned.
    """
    stamps = [_parse_iso(entry.get("updatedAt") or entry.get("startedAt"))]
    if isinstance(state, dict):
        stamps.append(_parse_iso(state.get("updatedAt") or state.get("startedAt")))
    stamps = [s for s in stamps if s is not None]
    return max(stamps) if stamps else None


def _read_state_quiet(run_id: str) -> dict | None:
    """A run's state, or None when it is missing or does not parse (never exits)."""
    path = state_path(run_id)
    if not path.exists():
        return None
    try:
        text = _retry(lambda: path.read_text(encoding="utf-8"))
        state = json.loads(re.sub(r"^\s*window\.STATE\s*=\s*", "", text, count=1))
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) else None


def stale_runs(hours: float) -> list[tuple[dict, datetime | None]]:
    """Open runs with no sign of life for `hours`, as (registry entry, last seen)."""
    cutoff = datetime.now().astimezone() - timedelta(hours=hours)
    found = []
    for entry in read_registry()["runs"]:
        if entry.get("status") == "finished" or not entry.get("runId"):
            continue
        # a half-closed run (state finished, registry not) counts: closing it is the
        # same registry reconcile `finish` does
        state = _read_state_quiet(entry["runId"])
        seen = _last_seen(entry, state)
        if seen is None or seen < cutoff:
            found.append((entry, seen))
    return found


def close_stale(hours: float, closed_as: str = "stale") -> list[str]:
    """Close abandoned runs through `finish`'s own path, recorded as `closedAs`."""
    victims = [entry["runId"] for entry, _ in stale_runs(hours)]
    for run_id in victims:
        stamp = None
        if state_path(run_id).exists():
            close_state(run_id, closed_as=closed_as)
            stamp = load(run_id).get("finishedAt")
        mark_finished(run_id, stamp, closed_as=closed_as)
    return victims


def cmd_finish_stale(args) -> None:
    found = stale_runs(args.older_than)
    if args.dry_run:
        now_dt = datetime.now().astimezone()
        for entry, seen in found:
            age = f"{(now_dt - seen).total_seconds() / 3600:.0f}h ago" if seen else "never updated"
            title = str(entry.get("title") or "").encode("ascii", "replace").decode("ascii")
            print(f"{entry['runId']}  last update {seen.isoformat(timespec='seconds') if seen else '-'}"
                  f"  ({age})  {title}")
        print(f"would close {len(found)} stale run(s) older than {args.older_than:g}h (dry run)")
        return
    closed = close_stale(args.older_than)
    print(f"closed {len(closed)} stale run(s)" + (": " + ", ".join(closed) if closed else ""))


SILENT_HOURS = 2        # an open run this long without an update reads as abandoned
WAIT_HOURS = 24         # an open wait for the owner this long is a forgotten `answered`


def run_findings(run_id: str, entry: dict | None, state: dict | None,
                 now_dt: datetime | None = None) -> list[str]:
    """What a reader of the dashboard would find wrong with one run, one line each."""
    now_dt = now_dt or datetime.now().astimezone()
    if state is None:
        return [f"{run_id}: state file missing or unreadable ({state_path(run_id)})"]
    out: list[str] = []
    stages = [s for s in state.get("stages") or [] if isinstance(s, dict)]
    finished = bool(state.get("finishedAt")) or (entry or {}).get("status") == "finished"
    if finished:
        for stage in stages:
            if stage.get("status") in ("pending", "active"):
                out.append(f"{run_id}: finished run, stage {stage.get('id')} is still "
                           f"{stage.get('status')}")
        for task in state.get("tasks") or []:
            if isinstance(task, dict) and task.get("status") != "done":
                out.append(f"{run_id}: finished run, task {task.get('id')} is "
                           f"{task.get('status')}, not done")
        return out
    for index, stage in enumerate(stages):
        if stage.get("status") != "pending":
            continue
        later = next((s for s in stages[index + 1:] if s.get("status") in ("done", "active")), None)
        if later is not None:
            out.append(f"{run_id}: stage {stage.get('id')} is pending, but later stage "
                       f"{later.get('id')} is {later.get('status')}")
    seen = _last_seen(entry or {}, state)
    if seen is None:
        out.append(f"{run_id}: open run with no update time")
    elif now_dt - seen >= timedelta(hours=SILENT_HOURS):
        hours = int((now_dt - seen).total_seconds() // 3600)
        out.append(f"{run_id}: open run, no update for {hours}h "
                   f"(since {seen.isoformat(timespec='seconds')}) - finish it or move it on")
    waiting = state.get("waiting")
    if isinstance(waiting, dict) and waiting:
        since = _parse_iso(waiting.get("since"))
        if since is not None and now_dt - since > timedelta(hours=WAIT_HOURS):
            hours = int((now_dt - since).total_seconds() // 3600)
            out.append(f"{run_id}: waiting ({waiting.get('kind') or '?'}) for {hours}h - "
                       f"`answered` was probably forgotten")
    return out


def cmd_check(args) -> None:
    """Read-only. Exit 0 when every checked run is consistent, 1 with one line per finding."""
    reg = read_registry()
    if args.all:
        targets = [e["runId"] for e in reg["runs"] if e.get("runId")]
    else:
        run_id = resolve_run(args.run)
        if run_id is None:
            sys.exit("check needs a registered run; the legacy singleton has no registry entry")
        targets = [run_id]
    findings: list[str] = []
    for run_id in targets:
        findings += run_findings(run_id, entry_of(reg, run_id), _read_state_quiet(run_id))
    for line in findings:
        print(line.encode("ascii", "replace").decode("ascii"))
    print(f"checked {len(targets)} run(s), {len(findings)} finding(s)", file=sys.stderr)
    if findings:
        sys.exit(1)


def cmd_prune(args) -> None:
    if args.close_stale is not None:
        closed = close_stale(args.close_stale)
        print(f"closed {len(closed)} stale run(s)" + (": " + ", ".join(closed) if closed else ""))
    dropped = prune_runs(args.keep)
    print(f"pruned {len(dropped)} finished run(s)" + (": " + ", ".join(dropped) if dropped else ""))


def _reuse(port: int, who: dict | None, why: str) -> None:
    """Adopt a server that is already ours, and re-stamp the pid file it may have lost."""
    pid = (who or {}).get("pid")
    if isinstance(pid, int) and pid > 0:
        _stamp_pid(port, pid)
    else:
        # an older server that never recorded its pid: say so rather than leave `stop`
        # silently unable to reach it
        print("note: the running server did not record its pid; `stop` cannot reach it")
    print(f"http://localhost:{port}/index.html  ({why})")


def cmd_serve(args) -> None:
    copy_templates()

    port = live_server()
    if port is not None:
        _reuse(port, _probe_whoami(port), "already serving")
        return

    port = args.port
    if not _port_free(port):
        who = _probe_whoami(port)
        if _is_ours(who):
            _reuse(port, who, f"reusing the server already on {port}")
            return
        port = _ephemeral_port()
        print(f"note: port {args.port} is held by something else - using {port} instead")

    proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port),
         "--bind", "127.0.0.1", "--directory", str(base())],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=_NO_WINDOW,
    )

    # _port_free answered about a socket we then closed, so between the probe and this
    # Popen somebody else may have taken the port and our child died on bind. Stamping
    # serve.pid before checking is how a dead pid ends up in the file.
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            break
        if _serving(port):
            _write_whoami(port, proc.pid)
            if _is_ours(_probe_whoami(port)):
                _stamp_pid(port, proc.pid)
                print(f"http://localhost:{port}/index.html")
                return
        time.sleep(0.15)

    if proc.poll() is None:
        proc.terminate()
    who = _probe_whoami(port)
    if _is_ours(who):
        _reuse(port, who, f"another shell won the race for {port}")
        return
    sys.exit(f"could not start the dashboard server on port {port} - "
             f"something else took it; re-run `serve` to pick a free port")


def cmd_stop(args) -> None:
    # the same ladder init and serve use: a pid we cannot verify is a pid the OS may
    # have recycled onto somebody else's process, and killing that is unforgivable
    port = live_server()
    if port is None:
        print("no verified dashboard server to stop")
        return
    found = read_pid_file()
    if found is None:
        return
    _, pid = found
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True,
                           creationflags=_NO_WINDOW)
        else:
            subprocess.run(["kill", str(pid)], capture_output=True)
    finally:
        pid_path().unlink(missing_ok=True)
        whoami_path().unlink(missing_ok=True)


def cmd_list(args) -> None:
    reg = read_registry()
    if not reg["runs"]:
        print("no runs registered")
        return
    for entry in sorted(reg["runs"], key=lambda r: r.get("startedAt") or "", reverse=True):
        mark = "stale?" if entry.get("status") != "finished" and _is_stale(entry) else entry.get("status", "?")
        print(f"{entry['runId']}  [{mark}]  {entry.get('title', '')}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="start a fresh run (mints a run ID, copies the templates)")
    p.add_argument("--slug", required=True)
    p.add_argument("--title")
    p.add_argument("--mode", default="semi", choices=["full", "semi", "manual"])
    p.add_argument("--size", default="M", choices=["XS", "S", "M", "L"])
    p.add_argument("--crew", default="standard", choices=["light", "standard", "heavy"])
    p.add_argument("--flow", default="autopilot", choices=FLOW_NAMES,
                   help="which skill's stage list the run gets (default autopilot)")
    p.add_argument("--brief"), p.add_argument("--design")
    # kept only to say what replaced it: silently accepting it would invite the old
    # "replace the dashboard" semantics back
    p.add_argument("--force", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_init)

    about_help = {"what": "what this is, one or two plain sentences",
                  "did": "what was done", "checked": "how it was checked"}

    p = sub.add_parser("stage", help="move a phase")
    p.add_argument("id"), p.add_argument("--status", choices=STATUSES), p.add_argument("--note")
    for part in ABOUT_PARTS:
        p.add_argument(f"--{part}", help=about_help[part])
    p.add_argument("--run")
    p.set_defaults(func=cmd_stage)

    p = sub.add_parser("task", help="create or update a task row")
    p.add_argument("id")
    p.add_argument("--title"), p.add_argument("--status", choices=TASK_STATUSES)
    p.add_argument("--wave", type=int), p.add_argument("--layer")
    p.add_argument("--zone", nargs="*"), p.add_argument("--deps", nargs="*")
    p.add_argument("--requirements", nargs="*")
    p.add_argument("--tests", metavar="PASSED/FAILED"), p.add_argument("--commit")
    for part in ABOUT_PARTS:
        p.add_argument(f"--{part}", help=about_help[part])
    p.add_argument("--run")
    for counter in ("retries", "repairs", "handoffs"):
        p.add_argument(f"--bump-{counter}", action="store_true")
    p.set_defaults(func=cmd_task)

    p = sub.add_parser("log", help="add a note to the run's journal")
    p.add_argument("text"), p.add_argument("--ref", help="the task or stage it is about")
    p.add_argument("--run")
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("set", help="set any field by dot-path (JSON value)")
    p.add_argument("path"), p.add_argument("value"), p.add_argument("--run")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("adopt", help="make this Claude Code session the run's owner "
                                     "(sessionId from CLAUDE_CODE_SESSION_ID, state and registry)")
    p.add_argument("--run")
    p.set_defaults(func=cmd_adopt)

    p = sub.add_parser("ask", help="the run waits for the owner; the page's clocks pause")
    p.add_argument("kind", choices=WAIT_KINDS)
    p.add_argument("--note", help="what the owner is asked, one line")
    p.add_argument("--run")
    p.set_defaults(func=cmd_ask)

    p = sub.add_parser("answered", help="the owner replied; the clocks run again")
    p.add_argument("--run")
    p.set_defaults(func=cmd_answered)

    p = sub.add_parser("finish", help="close one run and stop its clocks")
    p.add_argument("--run")
    p.set_defaults(func=cmd_finish)

    p = sub.add_parser("check", help="list what a reader of the dashboard would find wrong "
                                     "(read-only; exit 1 with one line per finding)")
    which = p.add_mutually_exclusive_group()
    which.add_argument("--run")
    which.add_argument("--all", action="store_true", help="check every registered run")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("finish-stale", help="close open runs silent for HOURS, as `finish` "
                                            "does, marked closedAs=stale")
    p.add_argument("--older-than", type=float, required=True, metavar="HOURS")
    p.add_argument("--dry-run", action="store_true", help="only list them")
    p.set_defaults(func=cmd_finish_stale)

    p = sub.add_parser("serve", help="start the shared local static server")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("stop", help="stop the shared server")
    p.set_defaults(func=cmd_stop)

    p = sub.add_parser("prune", help="drop old finished runs / close abandoned ones")
    # None, not KEEP_FINISHED: a default bound here freezes the constant at import
    p.add_argument("--keep", type=int, default=None,
                   help=f"finished runs to keep (default {KEEP_FINISHED})")
    p.add_argument("--close-stale", type=float, metavar="HOURS", default=None)
    p.set_defaults(func=cmd_prune)

    p = sub.add_parser("list", help="show every registered run")
    p.set_defaults(func=cmd_list)

    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
