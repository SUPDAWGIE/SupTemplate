"""Judge, and only when provably stale move aside, this checkout's `index.lock`.

A lock is stale only if no git process runs and the lock's mtime and size stay unchanged across a
wait; then it is MOVED ASIDE (never deleted) and the move is reported.

    python scripts/git_index_lock.py check                # report only
    python scripts/git_index_lock.py clear-if-stale       # wait, judge, move aside if stale

Close a Git GUI that polls before judging: it keeps short-lived git processes alive, and this script
then correctly refuses. A process list that cannot be read counts as a running git.

Exit: 0 no lock, or a stale lock moved aside * 1 lock present and live (or unproven) * 2 error.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

EXIT_OK, EXIT_LIVE, EXIT_ERROR = 0, 1, 2
DEFAULT_WAIT_S = 10.0


def lock_path(cwd: Path) -> Path:
    """The lock of the index this checkout uses (a linked worktree has its own)."""
    out = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--git-path", "index.lock"],
                         capture_output=True, text=True, check=True).stdout.strip()
    path = Path(out)
    return path if path.is_absolute() else (cwd / path)


def _run(cmd: list[str]) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None


def git_processes() -> list[str]:
    """PIDs of running git processes; ["unknown"] when that cannot be established."""
    if sys.platform in ("win32", "cygwin", "msys"):
        proc = _run(["tasklist", "/FI", "IMAGENAME eq git.exe", "/FO", "CSV", "/NH"])
        if proc is None or proc.returncode != 0:
            return ["unknown"]               # cannot prove none run: treat as live
        return [line.split('","')[1] for line in proc.stdout.splitlines()
                if line.lower().startswith('"git.exe"') and '","' in line]
    proc = _run(["pgrep", "-x", "git"])
    if proc is not None and proc.returncode in (0, 1):   # 1 = no match
        return proc.stdout.split()
    proc = _run(["ps", "-A", "-o", "pid=", "-o", "comm="])
    if proc is None or proc.returncode != 0 or not proc.stdout.strip():
        return ["unknown"]
    rows = (line.split(None, 1) for line in proc.stdout.splitlines())
    return [row[0] for row in rows if len(row) == 2 and row[1].strip().rsplit("/", 1)[-1] == "git"]


def stamp(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except FileNotFoundError:
        return None
    return st.st_mtime_ns, st.st_size


def verdict(before: tuple[int, int] | None, after: tuple[int, int] | None,
            git_pids: list[str]) -> tuple[str, str]:
    """Pure. ('none' | 'gone' | 'live' | 'stale', reason)."""
    if before is None:
        return "none", "no index.lock"
    if after is None:
        return "gone", "the lock disappeared during the wait: its owner finished"
    if git_pids:
        return "live", f"git is running (pid {', '.join(git_pids)}); a lock may be in use"
    if after != before:
        return "live", "the lock changed during the wait: something is writing it"
    return "stale", "no git process runs and the lock did not change during the wait"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("action", choices=("check", "clear-if-stale"))
    ap.add_argument("--wait", type=float, default=DEFAULT_WAIT_S,
                    help=f"seconds to watch the lock (default {DEFAULT_WAIT_S:.0f})")
    ap.add_argument("--cwd", type=Path, default=Path.cwd())
    args = ap.parse_args(argv)

    try:
        path = lock_path(args.cwd)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"[index-lock] cannot resolve the lock path: {exc}", file=sys.stderr)
        return EXIT_ERROR
    before = stamp(path)
    if before is None:
        print(f"[index-lock] none: {path}")
        return EXIT_OK
    age_s = time.time() - before[0] / 1e9
    print(f"[index-lock] {path}: {before[1]} bytes, last written {age_s:.0f} s ago")
    if args.action == "check":
        pids = git_processes()
        print(f"[index-lock] git running: {', '.join(pids) if pids else 'none'}")
        return EXIT_LIVE

    time.sleep(max(args.wait, 0.0))
    state, reason = verdict(before, stamp(path), git_processes())
    print(f"[index-lock] {state}: {reason}")
    if state == "gone":
        return EXIT_OK
    if state != "stale":
        print("[index-lock] left in place. Close a polling Git GUI and retry, or wait for the "
              "running git to finish.", file=sys.stderr)
        return EXIT_LIVE
    aside = path.with_name(f"index.lock.stale-{datetime.now():%Y%m%dT%H%M%S}")
    try:
        path.rename(aside)
    except OSError as exc:
        print(f"[index-lock] could not move it aside: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(f"[index-lock] moved aside -> {aside}")
    print(f"[index-lock] record: stale index.lock ({before[1]} bytes, {age_s:.0f} s old, no git process, "
          f"unchanged over {args.wait:.0f} s) moved to {aside.name}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
