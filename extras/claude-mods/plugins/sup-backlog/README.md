# sup-backlog

`/sup-backlog` opens a pane beside the transcript, **Що відкрито**, that answers "what is open, what
is next" without asking a session: the feedback reports no processing round has stamped, and the task
records still in progress. Each row shows its age and has **Взяти**, which hands it to Claude as your
own words; **Порадь** asks Claude to pick the three most useful items in plain words. The same `/sup-backlog` closes the pane.

The pane only reads files: it starts no process and writes nothing. It reads when it opens and on
**Оновити**, never on a timer, and nothing runs while it is closed.

| Section | Source | A row is open when |
|---|---|---|
| Звіти без обробки | `docs/feedback/*.md`, not `README.md` | the frontmatter has no `processed:` line |
| Задачі в роботі | `docs/tasks/<name>/README.md` and `design.md` | the frontmatter `status` is `wip`, `active`, `design` or `owner-review` |

The words on the pane are Ukrainian; they are in `hooks/model.ts` and `hooks/register.tsx`.

## What the owner sees

- Each section's title carries its number of open rows, `Звіти без обробки (16)`, and when it was
  read (`о 12:40:03`, or `оновлюю…` while a read runs). A dim line under it says the rule.
- Rows, newest first: `[ Взяти ] 2026-10-19-slow-search.md  вчора`. A section shows eight rows;
  when there are more it says `показано 8 з 74` and offers **Усі**, then **Менше**.
- The age counts from the date in the file name (reports) or the record's `updated:` (tasks), as of the
  read: `сьогодні`, `вчора`, `5 дн` for a date; `щойно`, `12 хв`, `3 год`, `2 дн` for an instant (an
  entry with no date at all is aged by its file's time).
- Under the rows: the folder is missing (`Теки docs/feedback немає (сесію відкрито не в корені
  проєкту?)`), the section is empty (`Необроблених звітів немає`), or entries could not be read
  (`не вдалося прочитати (2): ...`).
- A section whose read failed shows a red `помилка: ...` line, above its last good rows and their
  time when it had any; the other sections still draw.
- At the top, what the last button did (`Надіслано: Візьми в роботу: docs/...`), until the next read.

## The buttons

**Взяти** submits, as your own words, `Візьми в роботу: <repo-relative path>`: the report file or
the task record file (`design.md` or `README.md`, see below). The text goes through `$.prompt.submit`
as the person's own (`asUser`), so Claude reads it bare, without "a plugin sent a message". The API
queues it until the session is idle, so pressed while Claude is working it waits for the end of that
turn (the plugin docs say so). The same text pressed again within 10 seconds is not sent twice (`Вже надіслано`). A prompt the
session turns away shows `Не вдалося надіслати: <why>` and may be pressed again at once.

**Порадь** submits one message that starts `Порадь, що з відкритого взяти першим: вибери з цього
списку три найкорисніші пункти й поясни простими словами...` and lists every section with its count
and its ten newest rows (`- <path> · <status> · <age>`), then `- ще не показано: N` when
there are more. Nothing is sent when the pane has nothing open (`Нічого радити: відкритого немає`),
before the first read lands (`Список ще читається: спробуй за мить`) or after every read failed.

**Оновити** reads the two folders again. Two presses before the read starts make one read.

## The rules

**Reports.** A report is open until a processing round writes `processed:` into its frontmatter
(`docs/feedback/README.md`). This is the SessionStart banner's rule with two differences: the banner
counts only reports whose name starts with a date, and accepts a `processed:` line anywhere in the
file; the pane counts every `.md` but the README, and reads only the leading `---` block. Indented
keys (`  processed:` under another key), list items, comment lines and the body do not count; the key
counts with any value, or none. A file without a frontmatter block, or with one that never closes, is
open. A report is dated by the date that starts its file name, else by its `date:` or `created:`, else by the file's own time.

**Task records.** One row per folder under `docs/tasks/` (not `docs/_archive/`, and not folders
starting with `.` or `_`). Both `design.md` and `README.md` are read; those whose `status` is open
count, and the folder's row is the one updated last, `design.md` on a tie. The status is compared
without quotes, a trailing `# comment` and capitals. Any other word is not open, shipped and paused
included, and so are loose words such as `in-progress`, `investigating`, `awaiting-owner-review` or
`open`, which some records use. To list one, add it to `OPEN_STATUSES` in `hooks/model.ts`. A record
is dated by `updated:`, else `created:`, else `date:` (the first that holds a date), else by the
file's own time.

The 8 rows a section shows and the 10 rows **Порадь** sends are constants at the top of
`hooks/model.ts`.

## Try it

From the checkout root, in a terminal session (loads the mod for that session only):

```bash
claude --plugin-dir tools/claude-mods/plugins/sup-backlog
```

To install it, see [the mods README](../../README.md).

Then type `/sup-backlog`. Check that:

1. The pane opens beside the transcript as **Що відкрито** with two sections, and each title
   shows a count and a time a moment later.
2. The report count matches the SessionStart banner (`Field reports: N unprocessed`), but for the two
   differences above.
3. **Взяти** on a row puts `Візьми в роботу: ...` into the conversation as a message of yours and
   Claude starts on it; a quick second press does not send it again.
4. **Порадь** puts one message with the lists into the conversation, and Claude answers with three
   items in plain words.
5. **Оновити** moves the times. Left alone, nothing moves, even after minutes.
6. `/sup-backlog` again, or the pane's close mark, closes the pane. No console window flashes at any
   point: the mod starts no process.

## Turn it off

- `/sup-backlog` again, or the pane's close mark, closes the pane; a closed pane runs nothing.
- The whole mod: `/plugin`, the Installed tab, then Disable; or put
  `"sup-backlog@project-mods": false` in `.claude/settings.local.json`.

## Notes

- Read-only by construction: `claude plugin validate --strict` lists the calls the module makes
  (`$.fs.exists`, `$.fs.list`, `$.fs.read`, `$.session.root`, `$.clock`, `$.ui`, `$.prompt.submit`,
  `$.state`), and the tests answer `$.fs.write` and `$.process.run` with a refusal and assert that
  neither was asked.
- A refresh lists each task folder and reads every report and task record once, 8 at a time per section.
  The read starts on a timer, so the command and the buttons return at once.
- The ages are as of the read, not live: press **Оновити** after the pane has been open a while.
- Dates are read in the local time zone.

## Develop

```bash
claude plugin validate --strict tools/claude-mods/plugins/sup-backlog
claude plugin test tools/claude-mods/plugins/sup-backlog
```

`hooks/model.ts` holds the rules, the ages and the two submitted texts, `hooks/register.tsx` the
command, the reads and the drawing, `types/index.d.ts` the `$.state` contract. The tests run without
a real file system or process, so the "temp tree" is in memory: `tests/tree.ts` serves a tree of
files through the `$.fs` hooks and counts every list, read, write and process the mod asks for;
`tests/fixtures.ts` is the tree, in the shapes real checkouts have (CRLF and byte-order-marked
reports, quoted and commented statuses), with every date counted back from a fixed `NOW` so the
expected ages hold in any time zone. `tests/model.test.ts` checks the rules on those files and
`tests/pane.test.tsx` drives the hooks through the engine on the terminal and desktop surfaces. Expected texts are written out as literals in the tests.
