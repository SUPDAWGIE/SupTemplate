#!/usr/bin/env bash
# statusline.sh — Custom Claude Code statusline.
# Output: ctx: 42%  sonnet  [Stage]  Feature > Task
# Parses JSON from stdin, reads production/session-state/active.md STATUS block.

input=$(cat)

if command -v jq >/dev/null 2>&1; then
    model=$(echo "$input" | jq -r '.model.display_name // "Unknown"')
    used_pct=$(echo "$input" | jq -r '.context_window.used_percentage // empty')
    cwd=$(echo "$input" | jq -r '.workspace.current_dir // .cwd // ""')
else
    model=$(echo "$input" | grep -oE '"display_name"\s*:\s*"[^"]*"' | head -1 | sed 's/.*: *"//;s/"//')
    [ -z "$model" ] && model=$(echo "$input" | grep -oE '"model"\s*:\s*"[^"]*"' | head -1 | sed 's/.*: *"//;s/"//')
    used_pct=$(echo "$input" | grep -oE '"used_percentage"\s*:\s*[0-9]+' | head -1 | sed 's/.*: *//')
    [ -z "$used_pct" ] && used_pct=$(echo "$input" | grep -oE '"context_used_percent"\s*:\s*[0-9.]*' | head -1 | sed 's/.*: *//')
    cwd=$(echo "$input" | grep -oE '"current_dir"\s*:\s*"[^"]*"' | head -1 | sed 's/.*: *"//;s/"//')
    [ -z "$model" ] && model="Unknown"
fi

cwd=$(echo "$cwd" | sed 's/\\/\//g')
[ -z "$cwd" ] && cwd="."

if [ -n "$used_pct" ]; then
    ctx_label="ctx: ${used_pct}%"
else
    ctx_label="ctx: --"
fi

case "$model" in
    *[Oo]pus*)   model_short="opus" ;;
    *[Ss]onnet*) model_short="sonnet" ;;
    *[Hh]aiku*)  model_short="haiku" ;;
    *)           model_short="$model" ;;
esac

stage=""
stage_file="$cwd/production/stage.txt"
if [ -f "$stage_file" ]; then
    stage=$(head -1 "$stage_file" | tr -d '\r\n')
fi

breadcrumb=""
state_file="$cwd/production/session-state/active.md"
if [ -f "$state_file" ]; then
    in_block=false
    feature="" task=""
    while IFS= read -r line; do
        case "$line" in
            *"<!-- STATUS -->"*) in_block=true; continue ;;
            *"<!-- /STATUS -->"*) break ;;
        esac
        if [ "$in_block" = true ]; then
            case "$line" in
                Feature:*) feature=$(echo "$line" | sed 's/^Feature: *//') ;;
                Task:*)    task=$(echo "$line" | sed 's/^Task: *//') ;;
            esac
        fi
    done < "$state_file"

    parts=""
    [ -n "$feature" ] && parts="$feature"
    [ -n "$task" ] && parts="${parts:+$parts > }$task"
    [ -n "$parts" ] && breadcrumb="  $parts"
fi

output="${ctx_label}  ${model_short}"
[ -n "$stage" ] && output="${output}  ${stage}"
output="${output}${breadcrumb}"

printf "%s" "$output"
