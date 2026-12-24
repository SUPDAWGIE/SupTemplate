# sup-decide

One-tap answers to Claude, on the band above the prompt: a **Простіше** button under Claude's latest
answer, and a checklist when that answer ends with numbered proposals. It saves typing the two
commonest replies: "explain that more simply", and approvals to a list of proposals.

The rules read Ukrainian and English answers, and every line it draws or sends is Ukrainian. The
strings and the word lists are in `hooks/model.ts`; a project that works in another language changes
them there, with their tests.

## What you see

When Claude's turn ends with an answer, the band above the prompt shows **Простіше**. Pressing it
sends, as your own message:

```
Перекажи свою останню відповідь простіше й коротше.
```

When the answer ends with a numbered list of proposals, a card comes above it:

```
Пропозиції з відповіді:
1. Додати тест на дуже довгу відповідь — хвилин 10.   [ Так ] [ Ні ] [ Окрема сесія ]
2. Прибрати старий скрипт Scripts/old_sync.py: …      [ Так ] [ Ні ] [ Окрема сесія ]
3. Переписати README простішими словами.              [ ✓ Так ] [ Ні ] [ Окрема сесія ]
[ Надіслати ] 3 — так                                                   [ Простіше ]
```

- Each press picks an answer for that item; the pick shows with `✓` as the highlighted button.
  Pressing the same answer again clears it; another answer replaces it.
- The line beside **Надіслати** is exactly what will be sent, for instance
  `1 — так, 2 — ні, 3 — окрема сесія`. Items you left unpicked are left out. With nothing picked,
  **Надіслати** sends nothing and a toast says to pick first.
- After a press of **Простіше** or **Надіслати** the band shows `Надіслано: «...»` until Claude
  starts working, so a second press sends nothing. If the prompt is refused, a toast says why and
  the buttons come back with your picks.
- The sent line holds only item numbers and the fixed words `так`, `ні`, `окрема сесія`, never the
  items' text.
- On a narrow terminal each item's buttons go under its label.

The band is drawn on the terminal and in the desktop app's Code tab. It is empty while Claude
works, while a survey holds the band, while a subagent's transcript is on screen, after an
interrupted turn and after `/clear`. On the phone and in VS Code nothing changes.

### Which lists get a card

The answer must end with the list: two to nine items numbered from 1 (`1.` or `1)`), each followed
only by indented lines (sub-points, a wrapped paragraph), and after the last item at most three
short lines with no table, heading, code or other list. Then the words around it decide:

- A card: a line before the list that offers, such as `Пропоную:`, `Що можна зробити далі:`,
  `Наступні кроки`, `Є два шляхи:`, `Next steps:`, `I could also:`; or a closing question that asks
  you to act, such as `Які пункти робимо?`, `Виправити всі три?`, `Який обираєш?`,
  `Want me to go ahead?`.
- No card: a list that reports (`Готово. Що зроблено:`, `Here's what I changed:`, `Перевірки:`),
  explains (`Як це працює:`) or instructs you (`Щоб спробувати:`); a list whose items are mostly in
  the past tense (`Додав ...`, `Fixed ...`); a list of open questions to you (`Який колір ...?`); a
  list inside a code block; a list with no offering or asking words around it.

`tests/fixtures.ts` holds the answers these rules are checked on.

### The question dialog: the recommended option cannot be focused

The mod was asked to give the option marked `(Recommended)` the focus in the AskUserQuestion
dialog, so that Enter accepts it. The render site does not allow it, so the dialog is left as the
engine draws it:

- The dialog's props carry the questions and nothing about focus or a default.
- The dialog is the engine's own drawing: a tree drawn there must hold exactly one engine node
  (`claude plugin test` on Claude Code 2.1.303 refused one without), so a plugin can only put
  something around the dialog, never inside it.
- `$.ui.focus` moves the focus only in a plugin's own pane or in the band, and a Button of the
  plugin's with `autoFocus` cannot answer the dialog: only answering the tool call itself could,
  and that would be answering for you.

What already holds: Claude Code asks for the recommended option first, and in a terminal the dialog's
cursor starts on the first option (not measured). How the desktop app's form starts is the app's own.

### What it never does

It never answers, approves or dismisses anything for you: every message it sends is one press of
yours, and it keeps no timer at all.

## Try it

1. Load it: see [the mods README](../../README.md). For one terminal session without installing:
   `claude --plugin-dir tools/claude-mods/plugins/sup-decide`.
2. Ask (Claude may otherwise use the question dialog):
   `Запропонуй три наступні кроки нумерованим списком прямо в тексті відповіді, без діалогу, і спитай, які робити.`
3. When the turn ends, the card shows three rows. Press **Так** on 1, **Ні** on 2 and
   **Окрема сесія** on 3; the line beside **Надіслати** reads `1 — так, 2 — ні, 3 — окрема сесія`.
4. Press **Надіслати**: that line appears in the transcript as your message and Claude answers it.
5. Under Claude's next answer press **Простіше**: its request (above) appears as your message.
6. Leave a card unanswered for a few minutes: nothing is sent.
7. In a terminal the band takes the keyboard after ctrl+x tab or a click; Tab moves between the
   buttons and Enter presses one. No button has a hotkey, so typing never presses one.

## Turn it off

- For now, in a terminal: collapse the band with its `[-]` mark or ctrl+x ctrl+a.
- The whole mod: `/plugin`, the Installed tab, then Disable; or put
  `"sup-decide@project-mods": false` in `.claude/settings.local.json`.

## How it works

`hooks/model.ts` holds the rules with no `$`: the list at the answer's end, the words that offer,
ask or report, the labels, the button keys and the sent texts. `hooks/register.tsx` holds the
hooks and the drawing; `types/index.d.ts` is the `$.state` contract.

- **Why the band.** The band above the prompt sits right under the latest answer, is drawn on the
  terminal and the desktop only, takes clicks and the keyboard, and needs no message id. An
  `AssistantMessage` decoration would have to find the latest answer's last block among every
  message row (its props carry no "last" mark) and is drawn on the phone too; the hint line is one
  line, and its `tail` is drawn by the terminal only.
- `turn.complete` of the main loop sets the answer (its `answer` text, the turn's id as the key);
  an interrupted or failed turn clears it, and a subagent's turn is ignored. `session.end` clears
  it. `session.start` reads the transcript's last message, so a session that starts or reloads the
  mod on a finished answer shows the band for it.
- The answer's view (its items, your picks, what was sent) lives in `$.state` only; nothing goes to
  `$.store` or to disk, and the answer's text is never sent anywhere.
- Presses are handled by the Button's key in a `ui.press` hook rather than by the closure drawn
  with it: another mod's band redraw (`sup-run-progress` redraws every 5 s while a run is live)
  between a click and its dispatch would leave that closure's handle behind.
- A send first marks the answer sent, so two presses at once send once, and then calls
  `$.prompt.submit({ text, asUser: true })` without holding the press: the model reads the line as
  your words, and the transcript still names the mod as its sender.

## Develop

```bash
claude plugin validate --strict tools/claude-mods/plugins/sup-decide
claude plugin test tools/claude-mods/plugins/sup-decide
```

`tests/model.test.ts` checks the rules on the answers in `tests/fixtures.ts` and the exact sent
words; `tests/band.test.ts` drives the band through the engine on the terminal and the desktop
surfaces: the card, the picks, both sends, the refused send, the empty band, the start on a
finished answer, the dialog left as drawn, and nothing sent without a press across answers,
redraws and a day on the mocked clock.
