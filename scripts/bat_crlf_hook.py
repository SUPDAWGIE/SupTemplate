"""PostToolUse hook: give a batch file (.bat, .cmd) written by an agent CRLF line endings.

cmd.exe misparses a batch file with bare LF. A `*.bat text eol=crlf` attribute only acts when Git
writes the file at checkout; an agent's Write and Edit tools write LF, and `git add` normalizes the
index, so the commit looks clean while the working copy stays broken.

A file holding NUL bytes (UTF-16) is left alone. Never blocks a tool call; any problem is reported
on stderr and the hook exits 0. Wired through .claude/hooks/bat-crlf.sh.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def to_crlf(raw: bytes) -> bytes | None:
    """The CRLF form of raw, or None when it has no bare LF."""
    if not raw.replace(b"\r\n", b"").count(b"\n"):
        return None
    return raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def handle(payload: dict) -> str | None:
    path = (payload.get("tool_input") or {}).get("file_path") or ""
    if not path.lower().endswith((".bat", ".cmd")):
        return None
    target = Path(path)
    if not target.is_file():
        return None
    raw = target.read_bytes()
    fixed = None if b"\0" in raw else to_crlf(raw)
    if fixed is None:
        return None
    target.write_bytes(fixed)
    return f"bat_crlf_hook: converted {target.name} to CRLF line endings (cmd.exe needs them)"


def main() -> int:
    try:
        note = handle(json.loads(sys.stdin.read() or "{}"))
    except Exception as exc:                            # never break the tool call
        print(f"bat_crlf_hook: skipped ({exc})", file=sys.stderr)
        return 0
    if note:
        print(note, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
