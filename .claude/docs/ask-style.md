# Asking the owner a question

Use this when a real unresolved decision needs the owner: one that changes scope, correctness or
taste and cannot safely be inferred. It does not by itself require an interview, a depth-selection
question or an approval pause. Honor `CLAUDE.md`, the selected `/sup-autopilot` mode and earlier
answers; existing approval persists, so do not re-ask what is already decided.

## How to ask

- **Explain what is being decided and the trade-off, in plain language.** Give the context needed to
  answer: the scenario to picture and the constraint that makes it a real choice.
- **Gloss an unfamiliar term when it affects the decision**, inline, on first use ("an idempotent
  write (safe to repeat without double-applying)"). Do not gloss familiar terms or pad a simple
  choice to a fixed sentence count.
- **Short, actionable labels.** A label names the next step ("Run it as a background job"), not
  "Option A" or a bare "Yes".
- **Concise consequences per option:** what happens, what is gained and lost. State a material
  hidden cost before the owner chooses ("only holds while the table stays small"), not in a
  follow-up.
- **Recommend the strongest option when justified**, and say why in a clause.
- **Ask about the product, not the bookkeeping.** Do not present internal agent mechanics as the
  owner's choice, and ask about behavior before implementation detail ("Should the cache expire
  after a few minutes, or only on write?" before "Which cache class?").
- **Match the format to the host's question tool** (`AskUserQuestion` in Claude Code).
- **Language:** the owner's conversation-language preference applies to questions; repository
  documents and identifiers keep the language the repo requires.

## Ask in rounds

One round carries the current frontier: every open decision whose answer does not depend on another
unanswered one, up to four. Each round is one interruption instead of several.

- Put the recommended option first with a half-line reason, so one reply can accept them all.
- Look facts up instead of asking them (what the repository uses, what a file or log says). Ask only
  decisions.
- Blocking externals go in the first round: accounts, paid services, data only the owner has.
- Build the next round from the answers, and only for what they opened. With nothing open, say so
  and continue. A `semi` run usually needs one or two rounds.

## When the record and the code disagree

Before asking a structural question (flow, layout, navigation, API shape), read the shipped code
and its design comments along with the relevant design doc. If a rule or design record disagrees
with the shipped code, ask about the conflict itself, naming both sides and their sources, rather
than recommending an option that silently picks one. Record the outcome as a dated exception in the
rule.

## Example

```
# Too dry: unanswerable without already knowing the persistence model
- label: "Async"
  description: "Asynchronous write."

# Useful: the step, the trade-off, the hidden cost
- label: "Write it in a background job (Recommended)"
  description: "The request returns at once and a worker persists the record. Gain: the request
    stays fast however slow the store is. Lose: the caller cannot assume the write landed, so the
    UI needs a pending state. Catch: a read right after the write may miss it unless we add
    read-your-writes handling."
```

## Interactive design sittings

When the owner explicitly asks for a section-by-section sitting, the actions are **Approve as-is**,
**Edit**, **Save as an open question** and **Drop**; their transitions and the edits-log live in
[`socratic-loop.md`](./socratic-loop.md). Ordinary questions need neither all four actions nor a
per-decision state machine. A deferred requirement stays unresolved; the agent cannot drop it on the
owner's behalf.
