#!/usr/bin/env bash
# notify-build-done.sh — PostToolUse(Bash) hook, OPT-IN.
# Fires a Windows desktop toast when a long-running build / test command
# completes, so you can context-switch away while it runs.
# Silent for all other Bash commands. Non-blocking (background-spawns PowerShell).
# Exit 0 always.
#
# ============================================================================
# CONFIGURATION — set BUILD_COMMANDS to an ERE regex matching your long-running
# commands. Default matches nothing (no-op safety for new projects).
# ============================================================================
# Common presets:
#   BUILD_COMMANDS='npm run build|npm test|jest'                   # Node/TS
#   BUILD_COMMANDS='cargo build|cargo test|cargo check'            # Rust
#   BUILD_COMMANDS='go build|go test'                              # Go
#   BUILD_COMMANDS='make|ctest|cmake --build'                      # C/C++/Make
#   BUILD_COMMANDS='gradle build|mvn package|mvn test'             # JVM
#   BUILD_COMMANDS='dotnet build|dotnet test'                      # .NET
#   BUILD_COMMANDS='pytest|tox|python -m unittest'                 # Python
#   BUILD_COMMANDS='Build\.bat|run_tests\.bat'                     # Windows .bat
#
# Override per-user via env var; override project-wide by editing this line.
# Default '^$' matches only the empty string, which never appears in a shell
# command, so the hook is a silent no-op until you configure it.
BUILD_COMMANDS="${BUILD_COMMANDS:-^$}"
# ============================================================================
# Optional: customize the toast title prefix. Useful if you have multiple
# projects running simultaneously.
APP_NAME="${APP_NAME:-Claude Code}"
# ============================================================================

set +e

# Bail fast on non-Windows. PowerShell NotifyIcon is Windows-only.
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) ;;   # Git Bash / Cygwin on Windows — proceed
    *) exit 0 ;;               # Linux / macOS — no-op
esac

INPUT=$(cat)

# Parse command + exit code from stdin JSON. jq is often unavailable on
# Windows Git Bash — fall back to grep/sed.
# BUG FIX (2026-04-20): prior fallback didn't parse exit_code, so failed builds
# silently reported "OK". Now reads tool_response.exit_code correctly.
COMMAND=""
EXIT_CODE=""
if command -v jq >/dev/null 2>&1; then
    COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)
    EXIT_CODE=$(echo "$INPUT" | jq -r '.tool_response.exit_code // 0' 2>/dev/null)
fi
if [ -z "$COMMAND" ]; then
    COMMAND=$(echo "$INPUT" | grep -oE '"command"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/"command"[[:space:]]*:[[:space:]]*"//;s/"$//')
fi
if [ -z "$EXIT_CODE" ]; then
    # tool_response.exit_code is a number (no quotes) in Claude Code's PostToolUse JSON.
    EXIT_CODE=$(echo "$INPUT" | grep -oE '"exit_code"[[:space:]]*:[[:space:]]*-?[0-9]+' | head -1 | sed -E 's/.*:[[:space:]]*//')
    EXIT_CODE=${EXIT_CODE:-0}
fi

# Only fire for configured build / test commands.
if ! echo "$COMMAND" | grep -qE "$BUILD_COMMANDS"; then
    exit 0
fi

# Identify a human-readable label from the first ~40 chars of the command.
# Strip leading path separators for cleaner display.
LABEL=$(echo "$COMMAND" | sed -E 's|^[[:space:]]*([^[:space:]]+).*|\1|' | sed 's|.*[/\\]||')
[ -z "$LABEL" ] && LABEL="Command"

if [ "$EXIT_CODE" = "0" ]; then
    TITLE="$APP_NAME: $LABEL OK"
    MSG="$LABEL completed successfully."
    ICON="Info"
else
    TITLE="$APP_NAME: $LABEL FAILED"
    MSG="$LABEL exited with code $EXIT_CODE."
    ICON="Error"
fi

# Escape single quotes for PowerShell single-quoted literal.
PS_TITLE=$(echo "$TITLE" | sed "s/'/''/g")
PS_MSG=$(echo "$MSG" | sed "s/'/''/g")

# Spawn detached PowerShell toast via NotifyIcon (built-in, no BurntToast dependency).
# Backgrounded so we don't block PostToolUse hook completion.
powershell.exe -NoProfile -WindowStyle Hidden -Command "
    Add-Type -AssemblyName System.Windows.Forms;
    \$n = New-Object System.Windows.Forms.NotifyIcon;
    \$n.Icon = [System.Drawing.SystemIcons]::$ICON;
    \$n.Visible = \$true;
    \$n.BalloonTipTitle = '$PS_TITLE';
    \$n.BalloonTipText = '$PS_MSG';
    \$n.ShowBalloonTip(5000);
    Start-Sleep -Seconds 6;
    \$n.Dispose();
" >/dev/null 2>&1 &

exit 0
