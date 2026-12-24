#!/usr/bin/env bash
# validate-bash.sh — PreToolUse(Bash|PowerShell) hook (default template variant).
# Warns (non-blocking) on force-pushes and pushes to protected branches, on staged files
# with a UTF-8 BOM (BOMs break some compilers and diff tooling) and on backslash escapes in
# a python heredoc. Blocks (exit 2) only three Windows shapes that fail silently or damage
# history; see .claude/docs/windows-shell-traps.md. They do not occur on macOS/Linux.
# Warnings go to stderr (the user) and to additionalContext JSON on stdout (the model).
# bash 3.2+; jq optional (awk fallback).
#
# .claude/hooks/optional/validate-bash.sh adds a secret scan; wire it beside this one, not instead.

set +e

INPUT=$(cat)

# Decode tool_input.command from the hook JSON without jq. POSIX awk (BSD and GNU).
decode_command() {
    awk '
        { s = s (NR > 1 ? "\n" : "") $0 }
        END {
            if (!match(s, /"command"[ \t\r\n]*:[ \t\r\n]*"/)) exit
            s = substr(s, RSTART + RLENGTH)
            while (match(s, /["\\]/)) {
                printf "%s", substr(s, 1, RSTART - 1)
                c = substr(s, RSTART, 1)
                e = substr(s, RSTART + 1, 1)
                if (c == "\"") exit
                s = substr(s, RSTART + 2)
                if (e == "n") printf "\n"
                else if (e == "t") printf "\t"
                else if (e == "r") printf "\r"
                else if (e == "\"" || e == "\\" || e == "/") printf "%s", e
                else printf "\\%s", e
            }
        }'
}

# Parse the command once.
if command -v jq >/dev/null 2>&1; then
    COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)
else
    COMMAND=$(printf '%s' "$INPUT" | decode_command 2>/dev/null)
fi
COMMAND=${COMMAND//$'\r'/}   # jq on Windows writes CRLF

[ -z "$COMMAND" ] && exit 0

# Everything before the first heredoc. A heredoc body is data: a commit message that quotes
# one of the blocked shapes is not the shape.
CMD_HEAD=${COMMAND%%<<*}

# ============================================================================
# `cmd //c name.bat` — BLOCKING. When NoDefaultCurrentDirectoryInExePath is set (agent
# shells set it), cmd does not look in the current folder for a bare name: it prints "not
# recognized" and exits 1, which a pipe or redirect turns into a reported success.
# A name with any path separator still runs.
# The [[ ]] tests here and below only avoid starting grep for unrelated commands.
# ============================================================================
if [[ "$CMD_HEAD" == *//[cC]* ]] && \
   printf '%s\n' "$CMD_HEAD" | grep -qiE '(^|[[:space:]&|;(])cmd(\.exe)?[[:space:]]+//c[[:space:]]+"?[A-Za-z0-9_.-]+\.(bat|cmd)([[:space:]"]|$)'; then
    echo "BLOCKED: cmd //c with a bare .bat/.cmd name may run nothing (cmd does not search the" >&2
    echo "current folder in this shell) and a pipe or redirect hides its exit 1. Give a path:" >&2
    echo "cmd.exe //c \".\\\\name.bat\" or an absolute one, or run .\\name.bat from the PowerShell tool." >&2
    exit 2
fi

# ============================================================================
# A multi-line `-c "<code>"` through a .cmd/.bat wrapper — BLOCKING. cmd.exe reads its
# command line only to the first newline, so the program gets the first line and the run
# prints nothing with exit 0.
# ============================================================================
if [[ "$CMD_HEAD" == *-c* ]] && \
   printf '%s\n' "$CMD_HEAD" | grep -qiE "\.(cmd|bat)[\"']?[[:space:]](.*[[:space:]])?-c[[:space:]]+(\"[^\"]*|'[^']*)$"; then
    echo "BLOCKED: a multi-line -c script through a .cmd/.bat wrapper runs nothing (cmd stops at" >&2
    echo "the first newline) and exits 0. Write the script to a file and run '<wrapper> <file>'," >&2
    echo "or feed it on stdin: <wrapper> - <<'EOF' ... EOF" >&2
    exit 2
fi

WARNINGS=()

# ============================================================================
# git commit path — BOM check on staged files
# ============================================================================
if [[ "$COMMAND" == *git*commit* ]] && \
   printf '%s\n' "$COMMAND" | grep -qE '(^|[[:space:]&|;])git[[:space:]]+commit'; then
    # BLOCKING: Windows PowerShell 5.1 pipes text to a native program with a UTF-8 BOM and
    # CRLF, so `... | git commit -F -` puts U+FEFF into the subject line for good.
    if [[ "$INPUT" =~ \"tool_name\"[[:space:]]*:[[:space:]]*\"PowerShell\" ]] && \
       printf '%s\n' "$COMMAND" | grep -qE -- '(-F|--file)([[:space:]]*|=)-([[:space:]]|$)'; then
        echo "BLOCKED: a commit message piped from PowerShell gets a UTF-8 BOM and CRLF (the" >&2
        echo "subject line then starts with U+FEFF in history). Write the message to a file and" >&2
        echo "run 'git commit -F <file>', or use the Bash tool with a heredoc:" >&2
        echo "git commit -F - <<'EOF'" >&2
        exit 2
    fi

    STAGED=$(git --no-optional-locks diff --cached --name-only 2>/dev/null | head -50)
    while IFS= read -r FILE; do
        [ -z "$FILE" ] && continue
        [ -f "$FILE" ] || continue
        if head -c3 "$FILE" | od -An -tx1 2>/dev/null | grep -q "ef bb bf"; then
            WARNINGS+=("UTF-8 BOM in staged file: $FILE")
            WARNINGS+=("  strip:  perl -i -pe 'BEGIN{\$/=\\3} s/^\\xEF\\xBB\\xBF//' \"$FILE\"")
        fi
    done <<< "$STAGED"

# ============================================================================
# git push path — force-push + protected-branch reminder
# ============================================================================
elif [[ "$COMMAND" == *git*push* ]] && \
     printf '%s\n' "$COMMAND" | grep -qE '(^|[[:space:]&|;])git[[:space:]]+push'; then
    if echo "$COMMAND" | grep -qE '(--force([^-]|$)|--force-with-lease|(^|[[:space:]])-f([[:space:]]|$)|--mirror)'; then
        WARNINGS+=("Force-push detected. This can overwrite remote history irreversibly.")
        WARNINGS+=("The settings.json 'deny' list blocks force-pushes to every branch;")
        WARNINGS+=("if this is intentional, confirm the target branch is a personal branch.")
    fi
    CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
    for branch in main master develop trunk; do
        if [ "$CURRENT_BRANCH" = "$branch" ] || echo "$COMMAND" | grep -qE "[[:space:]]${branch}([[:space:]]|$)"; then
            WARNINGS+=("Push to protected branch '$branch' detected.")
            WARNINGS+=("Reminder: ensure the build succeeded and tests pass before pushing.")
            break
        fi
    done
fi

# ============================================================================
# python heredoc with a backslash escape — warning only. Python fed through
# `python - <<'EOF'` by an agent tool can lose `\n` / `\\` escapes, so the script that runs
# differs from the one typed.
# ============================================================================
if [[ "$COMMAND" == *python*"<<"* ]]; then
    # body = every line after the first one that starts a python heredoc (`<<<` excluded)
    PYBODY=$(printf '%s\n' "$COMMAND" | awk '
        f { print; next }
        /python[0-9.]*(\.exe)?[^|;&]*<<-?[[:space:]]*[^<[:space:]]/ { f = 1 }' 2>/dev/null)
    if [ -n "$PYBODY" ] && printf '%s' "$PYBODY" | grep -qE '\\[ntr0xu\\]'; then
        WARNINGS+=("Python heredoc body contains a backslash escape (\\n, \\t, \\\\, \\x...).")
        WARNINGS+=("  Backslashes can be lost on the way through the shell, so the script may not be what you typed.")
        WARNINGS+=("  Write the script to a file and run 'python <file>' instead.")
    fi
fi

# Emit once as a single block.
if [ ${#WARNINGS[@]} -gt 0 ]; then
    {
        echo ""
        echo "=== Bash Pre-Check ==="
        for W in "${WARNINGS[@]}"; do
            echo "  !  $W"
        done
        echo "======================"
        echo ""
    } >&2
    # stderr on exit 0 reaches only the user; additionalContext reaches the model.
    # Built in bash so it needs neither jq nor python.
    CONTEXT="Bash pre-check:"
    for W in "${WARNINGS[@]}"; do
        CONTEXT+=$'\n'"$W"
    done
    CONTEXT=${CONTEXT//\\/\\\\}
    CONTEXT=${CONTEXT//\"/\\\"}
    CONTEXT=${CONTEXT//$'\n'/\\n}
    CONTEXT=${CONTEXT//$'\t'/\\t}
    CONTEXT=${CONTEXT//[[:cntrl:]]/ }
    printf '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "%s"}}\n' "$CONTEXT"
fi

exit 0
