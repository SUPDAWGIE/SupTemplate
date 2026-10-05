---
name: sup-claude-checkpoint-doctor
description: "Use when a file-history viewer shows stale or missing Claude edits for CLI sessions, or to audit the claude-checkpoint.sh hook's health after a hook change. Produces a pass/fail status table."
argument-hint: ""
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-claude-checkpoint-doctor`:

## Why this skill exists

`claude-checkpoint.sh` is the PreToolUse(Edit|MultiEdit|Write) hook that writes
`~/.claude/file-history/<sid>/<hash>@v<n>` before-state backups plus `file-history-snapshot` lines in
the session JSONL for CLI Claude sessions. Without it, file-history stays empty for CLI work, because
only the desktop app and IDE-plugin sessions populate checkpoints natively; file-history viewers
(e.g. the claude-changes VS Code extension) then show nothing.

When this hook breaks, the failure is **silent**: file-history just doesn't grow, the viewer shows no
sessions, and no error appears anywhere. This skill turns the silent failure into a loud one. Every
test runs against a sandboxed `HOME`, so it never writes to real session data.

The template ships the hook in two shapes (see [`hooks-reference.md`](../../../docs/hooks-reference.md)):
- **shim** (default, `.claude/hooks/claude-checkpoint.sh`): forwards to the canonical
  `~/.claude/hooks/claude-checkpoint.sh` and **exits 0 when that file is missing**, so a machine
  without the canonical gets no checkpoints and no error.
- **full variant** (`.claude/hooks/optional/claude-checkpoint.sh`, copied over the shim): the logic
  lives in the project.

## Phase 1: Hook registration and implementation

Read `.claude/settings.json` and verify:

1. A `PreToolUse` block with `matcher: "Edit|MultiEdit|Write"` whose command is
   `bash .claude/hooks/claude-checkpoint.sh`.
2. The script exists at `.claude/hooks/claude-checkpoint.sh` and passes `bash -n`.
3. Which shape it is: a script that `exec`s `$HOME/.claude/hooks/claude-checkpoint.sh` is the shim.
   For the shim, the canonical must exist and pass `bash -n`; a missing canonical is the most common
   silent failure.

Set `IMPL` to the script that actually does the work (the canonical for the shim, the project script
for the full variant); Phases 3-4 test `IMPL` directly.

```bash
IMPL=.claude/hooks/claude-checkpoint.sh
grep -q 'exec bash "\$CANON"' "$IMPL" && IMPL="$HOME/.claude/hooks/claude-checkpoint.sh"
[ -f "$IMPL" ] && bash -n "$IMPL" && echo "IMPL OK: $IMPL" || echo "IMPL MISSING/BROKEN: $IMPL"
```

Report each item as PASS / FAIL with the offending JSON or line on failure.

## Phase 2: Recent activity (read-only)

Identify the active CLI session and its file-history dir. Claude Code names the project dir from the
native absolute path with every non-alphanumeric character replaced by `-` (on Windows Git Bash use
`pwd -W`, which gives the `D:/...` form; elsewhere `pwd`):

```bash
NATIVE_PWD=$(pwd -W 2>/dev/null || pwd)
PROJ_DIR="$HOME/.claude/projects/$(printf '%s' "$NATIVE_PWD" | sed 's|[^a-zA-Z0-9]|-|g')"
SID=$(ls -t "$PROJ_DIR"/*.jsonl 2>/dev/null | head -1 | xargs -r basename | sed 's/\.jsonl$//')
```

Then check:

1. `$PROJ_DIR` exists. If it does not, compare against `ls ~/.claude/projects/` (a dir-name mismatch
   means the hook writes snapshots where no viewer looks).
2. `~/.claude/file-history/$SID/` exists and contains files matching `*@v*`.
3. The newest `*@v*` backup is not older than the session's latest edit by more than ~30 seconds
   (older means the hook silently stopped firing for recent edits).
4. `$SID.jsonl` contains at least one `"type":"file-history-snapshot"` line.

Report counts: `N sessions, M backups in active session, last backup K min ago`.

## Phase 3: Smoke test (sandboxed HOME)

Run `IMPL` against a throw-away `HOME` under the scratchpad, so neither the real JSONL nor the real
file-history is touched and no cleanup of real data is ever needed. The test also exercises the
Write-to-a-new-file path (an empty backup).

```bash
SANDBOX="<scratchpad>/checkpoint-doctor-$$"
NATIVE_PWD=$(pwd -W 2>/dev/null || pwd)
DIRNAME=$(printf '%s' "$NATIVE_PWD" | sed 's|[^a-zA-Z0-9]|-|g')
TEST_SID="checkpoint-doctor-smoke"
mkdir -p "$SANDBOX/.claude/projects/$DIRNAME"
JSONL="$SANDBOX/.claude/projects/$DIRNAME/$TEST_SID.jsonl"
printf '{"type":"summary","summary":"smoketest"}\n' > "$JSONL"   # the hook only appends to an existing JSONL

run_hook() {  # $1 = file path relative to the checkout
  printf '{"session_id":"%s","tool_name":"Edit","tool_input":{"file_path":"%s/%s"}}' \
    "$TEST_SID" "$NATIVE_PWD" "$1" | HOME="$SANDBOX" bash "$IMPL"
}

run_hook CLAUDE.md; HOOK_EXIT=$?
echo "Hook exit: $HOOK_EXIT (expect 0)"
echo "Backups: $(ls "$SANDBOX/.claude/file-history/$TEST_SID" 2>/dev/null | wc -l) (expect 1)"
echo "Snapshot lines: $(grep -c '"type":"file-history-snapshot"' "$JSONL") (expect 1)"

run_hook CLAUDE.md
echo "Second edit of the same file -> versions: $(ls "$SANDBOX/.claude/file-history/$TEST_SID" | sed 's/.*@//' | sort | tr '\n' ' ') (expect v1 v2)"
```

If any expectation fails, the hook is broken: surface the exact mismatch.

## Phase 4: Concurrency test (append-only snapshots)

The hook is append-only and lock-free: one self-contained snapshot line per edit, written with a
single `>>` (atomic for a sub-4 KB line under `O_APPEND`), so parallel agents firing it at once can
neither interleave nor drop lines. Several edits therefore yield several snapshot lines; that is
expected, not a coalescing bug. Verify it with parallel invocations on distinct files:

```bash
BEFORE=$(grep -c '"type":"file-history-snapshot"' "$JSONL")
run_hook README.md & run_hook AGENTS.md & run_hook checkpoint-doctor-new-file.txt & wait
AFTER=$(grep -c '"type":"file-history-snapshot"' "$JSONL")
echo "Parallel edits -> new snapshot lines: $((AFTER - BEFORE)) (expect 3)"
# every line must still parse as one JSON object (an interleaved write would break this)
if command -v jq >/dev/null 2>&1; then
  jq -c . "$JSONL" >/dev/null && echo "JSONL parses: OK" || echo "JSONL parses: FAIL"
else
  python -c "import json,sys; [json.loads(l) for l in open(sys.argv[1])]; print('JSONL parses: OK')" "$JSONL"
fi
```

A missing file in the list is fine: the hook records an empty "added" backup for a Write to a new
file. If fewer lines appear than edits, or a line fails to parse, the append path is not atomic (a
read-modify-write step crept in, or the line exceeded the atomic-append size).

## Phase 5: Retention

`~/.claude/file-history` gains one before-image per edit. Check whether `IMPL` bounds it
(`grep -n RETENTION_DAYS "$IMPL"`) and report `du -sh ~/.claude/file-history`. No retention plus a
multi-GB store is a WARN; a retention window shorter than the viewer's activity window would prune
backups a visible session still needs.

## Phase 6: Final report

```
Check                                    | Status | Detail
-----------------------------------------|--------|----------------------------------
1. Hook wired in settings.json           | PASS   | matcher Edit|MultiEdit|Write
2. Hook script exists + syntax           | PASS   | .claude/hooks/claude-checkpoint.sh, bash -n OK
3. Implementation present (shim target)  | PASS   | ~/.claude/hooks/claude-checkpoint.sh
4. Active session has file-history dir   | PASS   | 8 backups, last 2 min ago
5. JSONL has snapshot lines              | PASS   | 12 snapshots, last 2 min ago
6. Smoke: backup + snapshot + versioning | PASS   | 1/1, 1/1, v1 v2
7. Parallel edits: lines + JSON parse    | PASS   | 3/3, parses
8. Retention                             | PASS   | 14 days, 210 MB
```

Any FAIL row → recommend the specific fix (file path, settings entry, etc.). The sandbox under the
scratchpad may be left in place or removed; it holds no real data.

## Common failure modes + fixes

| Symptom | Likely cause | Fix |
|---|---|---|
| `~/.claude/file-history/<sid>/` is empty | Hook not registered, or shim target missing | Add the PreToolUse(Edit\|MultiEdit\|Write) entry; install the canonical or copy the full variant from `.claude/hooks/optional/` |
| Backups exist but the JSONL has no snapshot lines | JSONL not present yet at hook time (very early in a session) | Ignorable: the hook skips when the JSONL is missing; later edits catch up |
| Backups exist but no viewer shows them | Project dir-name mismatch (`pwd -W` vs `pwd`) | Compare the computed dir name with `ls ~/.claude/projects/` |
| Parallel edits lose snapshot lines | A non-atomic read-modify-write (truncate + rewrite) in the append path | Restore a single `>>` append of one line per edit |
| Session id falls back to "latest JSONL" | `jq` missing and the grep fallback failed to parse `session_id` | Install `jq` with the platform's package manager, then restart Claude Code |
| Smoke test hook exits non-zero | Genuine bug in the hook | `bash -x "$IMPL" < <payload-file>` for a trace |
| file-history grows to many GB | No retention step | Add a throttled background prune with a window >= the viewer's activity window |

## Notes

- Read-only for real data: every write goes to the sandboxed `HOME` under the scratchpad.
- Run it whenever a file-history viewer shows stale or missing data, or after editing the hook.
- Companion skill: `/sup-hook-check` (verifies all hooks fire, broader scope).
