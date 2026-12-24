# Claude Code mods

The project's own mods (Claude Code plugins with a TypeScript hooks module), kept in the repository as
one plugin marketplace, `project-mods`. Enable guide: `extras/claude-mods.md` in the template.

| Mod | What it does |
|---|---|
| [`sup-handoff`](plugins/sup-handoff/README.md) | At a context threshold (40 % by default) asks whether to hand off; `/sup-handoff` writes the task-local doc and the work continues, by default in a new session that Claude starts, leaving the old one for reading, its sessions a numbered chain in the doc; with `/sup-handoff-target clear`, in the same session after the mod clears the context. `/sup-handoff-now [cancel \| note]` any time. `/sup-handoff-auto off\|autopilot\|always`: hand off without asking, after a 30 s countdown. |
| [`sup-run-progress`](plugins/sup-run-progress/README.md) | While an autopilot run is live, a strip above the prompt with its stage, progress, units and waiting state, and a panel with the details; `/sup-run-progress show\|hide`. Needs the `run-dashboard` extra. |
| [`sup-decide`](plugins/sup-decide/README.md) | Under Claude's answer: "Простіше", and a так / ні / окрема сесія checklist for numbered proposals. Nothing is sent without a press. |
| [`sup-backlog`](plugins/sup-backlog/README.md) | `/sup-backlog`: unprocessed feedback reports and task records in progress. |
| [`sup-gauge`](plugins/sup-gauge/README.md) | Context, limits and cache countdown in the desktop status line; `/sup-gauge on\|off`. |

Every command a mod registers starts with `/sup-`, as the skills do, so typing `/sup` lists them all.
A new mod follows the same rule.

## Language

Everything the mods show on screen is **Ukrainian**, and so are the lines `sup-decide` and
`sup-backlog` send in your words; the text `sup-handoff` sends to the model is English. READMEs and
code comments are English. The strings live in:

| Mod | Files |
|---|---|
| `sup-handoff` | `hooks/flow.ts`, `hooks/register.ts` (command descriptions, a few replies); the old session's one-line answer in `skill-section/claude-mod.md` |
| `sup-run-progress` | `hooks/model.ts`, `hooks/register.tsx` |
| `sup-decide` | `hooks/model.ts` (also the Ukrainian and English word lists that find proposals) |
| `sup-backlog` | `hooks/model.ts`, `hooks/register.tsx` |
| `sup-gauge` | `hooks/model.ts`, one failure line in `hooks/register.ts` |

To translate a mod, change those files and the expected texts in its `tests/`, which are written out
as literals.

## Requirements

Claude Code 2.1.299 or later, in the desktop app and in a terminal: some panels use text weights, which
older builds cannot draw. `python` on `PATH` for `sup-handoff` (it deletes its marker file with it) and
for the **Дашборд** button of `sup-run-progress`.

A mod runs with your permissions and has no sandbox. What these do beyond reading files:

- `sup-handoff` runs `/sup-handoff` (which may start a new session), clears the context and submits the
  resume line when the work stays in the same session, and writes its mode, target, note and cancel
  files under `production/session-state/handoff/`;
- `sup-run-progress` starts the dashboard server and opens the browser, only behind **Дашборд**;
- `sup-decide` and `sup-backlog` send a line in your words, only when you press their button.

## Install

The mods load only once the marketplace is registered on each PC, from the repository root:

```bash
claude plugin marketplace add ./tools/claude-mods
```

Which mods are on is `enabledPlugins` in `.claude/settings.json` (for everyone) or
`.claude/settings.local.json` (for one PC), as `"<mod>@project-mods": true` or `false`. Then open a new
session. Without the registration nothing breaks: the mods just do not load. Never register it with
`--scope project`: that writes this PC's absolute path into the committed settings.

The name `project-mods` has to be unique per PC. Two projects on one PC that both register it collide,
so rename it per project; the enable guide says where.

Claude Code reads every mod in place from `tools/claude-mods/plugins/<mod>/` (`claude plugin list` shows
`Read from:` that folder). A pulled or edited mod therefore shows in the next session, or after
`/reload-plugins`, with no reinstall and no version bump.

## Develop

```bash
claude plugin validate --strict tools/claude-mods/plugins/<name>
claude plugin test tools/claude-mods/plugins/<name>
claude --plugin-dir tools/claude-mods/plugins/<name>
```

The last one loads a mod for one terminal session and reloads it when you save. `sup-handoff` also has
Python tests that hold its skill reference to what the mod needs:

```bash
python -m unittest discover -s tools/claude-mods/plugins/sup-handoff/tests -p "test_*.py"
```

Imports between a mod's own files carry no `.ts` extension: `validate --strict` refuses one.
