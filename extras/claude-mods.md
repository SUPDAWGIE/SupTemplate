# Extra: Claude Code mods (handoff, run progress, one-tap answers, backlog, gauge)

Five small plugins with a TypeScript hooks module, kept in the repository as one plugin marketplace.
They add what a skill or a shell hook cannot: a question when the context fills up, a strip above the
prompt, buttons under an answer, a side panel, a line under the prompt.

| Mod | What you get |
|---|---|
| `sup-handoff` | At 40 % context it asks whether to hand the work on; `/sup-handoff` writes the doc and the work continues in a new session (default) or in this one after a `/clear`. `/sup-handoff-now`, `/sup-handoff-target`, `/sup-handoff-auto`. |
| `sup-run-progress` | A live strip and a panel for the current `/sup-autopilot` run. |
| `sup-decide` | **Простіше** under an answer, and a yes / no / separate-session checklist for numbered proposals. |
| `sup-backlog` | `/sup-backlog`: feedback reports without `processed:` and task records in progress. |
| `sup-gauge` | Context, 5-hour and weekly limits, cache countdown under the prompt. |

Full mechanics: [claude-mods/README.md](claude-mods/README.md).

---

## Why you might want it

- Long sessions run past the point where a fresh context would do better, and nobody notices in time.
- You want to see where a run is, or what is open, without asking the session.

## Why you might NOT want it

- **The on-screen text is Ukrainian.** The README names the files that hold the strings if you need
  another language.
- A mod runs with your permissions and has no sandbox; it is code to keep, not a setting.
- Every PC needs one registration command.

---

## Prerequisites

- **Claude Code 2.1.299 or later**, desktop app or terminal. Checked on 2.1.334.
- `python` on `PATH` (standard library only).
- `sup-run-progress`, and the `autopilot` mode of `/sup-handoff-auto`, read the
  [run-dashboard extra](run-dashboard.md) (`tools/run_dashboard/`). Without it the strip never appears
  and the mod asks before a handoff.
- A new session on handoff needs the desktop app. In a terminal `sup-handoff` clears the context instead.
- The **Дашборд** button opens the browser on Windows only; elsewhere it shows the address.

---

## Enable

### 1. Copy the mods in

```bash
mkdir -p tools
cp -r extras/claude-mods tools/claude-mods
```

If your project keeps tooling in `Tools/`, copy to `Tools/claude-mods` and use that spelling below. On a
case-sensitive file system also change `tools/run_dashboard` in
`plugins/sup-run-progress/hooks/register.tsx` and in the skill reference of step 3.

Leave out the folder and the marketplace entry of any mod you do not want.

### 2. Give the marketplace its own name

`project-mods` must be unique on a PC: two projects that both register it collide, and only one
checkout's mods can load under the name. Pick a name such as `<project>-mods` and replace `project-mods`
with it in:

- `tools/claude-mods/.claude-plugin/marketplace.json`, the top `"name"`;
- every `<mod>@project-mods` you write in settings (step 4);
- the mods' READMEs, so their commands stay right (`grep -rl "project-mods" tools/claude-mods` lists
  every file; the author names in `plugin.json` are cosmetic).

### 3. Install the skill reference (`sup-handoff` only)

```bash
mkdir -p .claude/skills/sup-handoff/references
cp tools/claude-mods/plugins/sup-handoff/skill-section/claude-mod.md .claude/skills/sup-handoff/references/claude-mod.md
```

The template's `SKILL.md` already points to that file for a marker path. If yours does not, add this
sentence before its first section:

```markdown
If the argument is a marker path from the `sup-handoff` mod (`extras/claude-mods.md`), read
`references/claude-mod.md` (installed with the mod) before doing anything else.
```

To avoid permission prompts in the handoff turn, add
`ToolSearch, mcp__ccd_session_mgmt__get_session, mcp__ccd_session__start_session` to the skill's
`allowed-tools`. If the project mirrors its skills for other clients, run `scripts/sync-agent-skills.sh`
(or `.ps1`) afterwards.

### 4. Turn the mods on

In `.claude/settings.json`, for the whole project (or `.claude/settings.local.json`, for one PC):

```json
{
  "enabledPlugins": {
    "sup-handoff@project-mods": true,
    "sup-run-progress@project-mods": true,
    "sup-decide@project-mods": true,
    "sup-backlog@project-mods": true
  }
}
```

`sup-gauge` is a personal status line: better in `settings.local.json`.

### 5. Register the marketplace, once per PC

```bash
claude plugin marketplace add ./tools/claude-mods
```

It goes to your user settings with this PC's absolute path. Never register it with `--scope project`:
that writes the path into the committed settings. Then open a new session.

---

## Verify it works

```bash
claude plugin list                                             # the mods, "Read from:" this checkout
claude plugin validate --strict tools/claude-mods/plugins/sup-handoff
claude plugin test tools/claude-mods/plugins/sup-handoff       # and each other mod
python -m unittest discover -s tools/claude-mods/plugins/sup-handoff/tests -p "test_*.py"
```

The Python tests fail when the reference of step 3 or the pointer to it is missing. Then, in a new
session, type `/sup`: the list holds `/sup-handoff-now`, `/sup-handoff-auto`, `/sup-handoff-target`,
`/sup-run-progress`, `/sup-backlog` and `/sup-gauge`. Run `/sup-backlog` for a pane, and
`/sup-handoff-now` on a small task for a full handoff.

---

## Disable / remove

One mod: set its line in `enabledPlugins` to `false`.

Everything: drop the `enabledPlugins` lines, unregister the marketplace on each PC with the name you gave
it, and delete `tools/claude-mods/`, `.claude/skills/sup-handoff/references/claude-mod.md` and
`production/session-state/handoff/`:

```bash
claude plugin marketplace remove project-mods
```

`/sup-handoff` keeps working by hand.
