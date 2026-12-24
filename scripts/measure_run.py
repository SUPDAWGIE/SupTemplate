#!/usr/bin/env python3
"""Token measurement for a Claude Code session: who spent what, and how big each context grew.

Read-only. Reads the main transcript of a session and its subagent transcripts, counts ONE model
call per assistant message id, and reports calls, input, output, cache write and cache read tokens,
normalized units, the share of the run and the largest context, per role and per context.
It reads only usage numbers, message ids, timestamps, model names and the short subagent labels
from `*.meta.json`. It never prints message text.

Usage, from the repository root:
    python scripts/measure_run.py <session id, id prefix, or path to a .jsonl>
        [--since TIME] [--until TIME] [--json] [--no-subagents]
        [--projects-dir DIR] [--project PATH]

Where the transcripts live: <projects dir>/<project folder>/<session id>.jsonl is the main
transcript; its subagents are <session id>/subagents/**/agent-<id>.jsonl, each with an
agent-<id>.meta.json that names the agent type and the description the orchestrator gave it.

Upstream and license: a port of tools/measure-run.py from https://github.com/nick-vels/skills at
commit 9fc898c (MIT License, Copyright (c) 2026 Nick Vels; the notice is kept below). The counting
rule (one call per message id), the unit weights and the 125K / 250K executor size thresholds come
from there. This version is rewritten: it takes a session id or a path, splits spend into main,
delegate, reviewer and scout roles, supports a time window, and has JSON output.
"""

# MIT License
#
# Copyright (c) 2026 Nick Vels
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

# Relative cost of one token, against one uncached input token. Inherited from upstream
# measure-run.py, where they are ratios for comparing runs with each other, not prices. Upstream
# left the uncached input out of its sum; here it counts at x1 (it is a few tokens per call).
WEIGHTS = {"input": 1.0, "output": 5.0, "cache_write": 1.25, "cache_read": 0.1}

LOW_CONTEXT = 125_000  # a delegate that ended under this left room for a neighbouring unit
HIGH_CONTEXT = 250_000  # past this a long context costs more than a fresh agent would

ROLES = ("main", "delegate", "reviewer", "scout")
MAIN_LABEL = "main session"
TOKEN_FIELDS = ("input", "output", "cache_write", "cache_read")
FLAG_NAMES = {"under_125k": "LOW", "over_250k": "HIGH"}


class SessionNotFound(Exception):
    """The session id or path does not name exactly one transcript."""


def units(input=0, output=0, cache_write=0, cache_read=0):
    """Normalized units for a set of token counts."""
    return (
        input * WEIGHTS["input"]
        + output * WEIGHTS["output"]
        + cache_write * WEIGHTS["cache_write"]
        + cache_read * WEIGHTS["cache_read"]
    )


# --------------------------------------------------------------------------- roles

_REPAIR_START = re.compile(r"^\W*(fix|fixes|repair|rework|address|apply|resolve|patch|rebuild)\b", re.I)
_SCOUT_START = re.compile(
    r"^\W*(diagnos\w*|investigat\w*|research|explor\w*|survey|map|summari[sz]e|evaluat\w*|trial|check"
    r"|find|locate|scan|compare|analy[sz]e|inspect)\b",
    re.I,
)
_REVIEW_WORD = re.compile(
    r"\b(re-?review|review\w*|audit\w*|acceptance|blind|critic\w*|critique|adversarial|second opinion)\b",
    re.I,
)
_SCOUT_WORD = re.compile(r"\b(trial|research|evaluat\w*|diagnos\w*|investigat\w*|survey|explor\w*)\b", re.I)
_SCOUT_TYPES = {"explore", "plan", "claude-code-guide"}
_REVIEW_TYPES = {"design-critic", "design-clarifier"}


def classify_role(agent_type, description):
    """Role of a subagent: delegate (does the work), reviewer, or scout (read-only research).

    A heuristic on the label the orchestrator gave the agent. The description decides first: a
    leading repair verb makes a delegate ("Fix review findings"), a leading research verb a scout,
    a review word a reviewer. The agent type is the fallback. Everything else is a delegate.
    """
    text = (description or "").strip()
    kind = (agent_type or "").strip().lower()
    if text:
        if _REPAIR_START.search(text):
            return "delegate"
        if _SCOUT_START.search(text):
            return "scout"
        if _REVIEW_WORD.search(text):
            return "reviewer"
        if _SCOUT_WORD.search(text):
            return "scout"
    if kind in _REVIEW_TYPES or "review" in kind:
        return "reviewer"
    if kind in _SCOUT_TYPES:
        return "scout"
    return "delegate"


def flags_for(role, max_context):
    """Context flags of a subagent, judged on the largest context it reached.

    LOW applies to delegates only (a scout or reviewer is expected to be small). HIGH applies to
    every subagent. The main session is never flagged.
    """
    flags = []
    if role != "main":
        if role == "delegate" and max_context < LOW_CONTEXT:
            flags.append("under_125k")
        if max_context > HIGH_CONTEXT:
            flags.append("over_250k")
    return flags


# --------------------------------------------------------------------------- reading transcripts


@dataclass
class Call:
    """One model call: the final usage of one assistant message id."""

    msg_id: str
    ts: datetime | None
    model: str
    input: int
    output: int
    cache_write: int
    cache_read: int
    cache_write_1h: int = 0
    lines: int = 1  # log lines that carried this call's usage
    final: bool = False  # a line of this call has a stop_reason, so its output_tokens is final

    @property
    def context(self):
        return self.input + self.cache_write + self.cache_read

    @property
    def units(self):
        return units(self.input, self.output, self.cache_write, self.cache_read)


@dataclass
class Context:
    """One conversation: the main session or one subagent."""

    key: str
    label: str
    agent_type: str
    role: str
    path: Path
    calls: dict
    bad_lines: int = 0


@dataclass
class Run:
    session: str
    source: Path
    contexts: list
    subagent_dir: Path | None = None
    warnings: list = field(default_factory=list)


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def parse_ts(text):
    """A transcript timestamp as an aware UTC datetime, or None."""
    if not isinstance(text, str) or not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _call_from_record(rec):
    """The usage carried by one log line, or None when the line is not a model call."""
    if not isinstance(rec, dict):
        return None
    msg = rec.get("message")
    if not isinstance(msg, dict):
        return None
    if msg.get("role") != "assistant" and rec.get("type") != "assistant":
        return None
    usage = msg.get("usage")
    if not isinstance(usage, dict):
        return None
    model = msg.get("model") or ""
    if model == "<synthetic>":
        return None
    cache = usage.get("cache_creation")
    one_hour = _int(cache.get("ephemeral_1h_input_tokens")) if isinstance(cache, dict) else 0
    call = Call(
        msg_id=str(msg.get("id") or ""),
        ts=parse_ts(rec.get("timestamp")),
        model=str(model),
        input=_int(usage.get("input_tokens")),
        output=_int(usage.get("output_tokens")),
        cache_write=_int(usage.get("cache_creation_input_tokens")),
        cache_read=_int(usage.get("cache_read_input_tokens")),
        cache_write_1h=one_hour,
        final=msg.get("stop_reason") is not None,
    )
    if not (call.input or call.output or call.cache_write or call.cache_read):
        return None
    return call


def read_transcript(path):
    """(calls by message id, bad line count) for one .jsonl transcript.

    Claude Code writes one model call as several lines with the same message id. Input and cache
    usage repeat on every line; output_tokens grows while the reply streams and is final on the
    last line. The line with the most output (the last on a tie) stands for the call.

    Measured on Claude Code 2.1.288 to 2.1.299: main transcripts carry the final output_tokens on
    every call, but only about a fifth of the calls in subagent transcripts do. The others keep the
    streaming placeholder (about 8 tokens) because no line of the call has a stop_reason. Such a
    call has `final` False and its output is undercounted by an amount the log does not hold.
    """
    best = {}
    bad = 0
    anonymous = 0
    with open(path, encoding="utf-8-sig", errors="replace") as handle:
        for raw in handle:
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except ValueError:
                bad += 1
                continue
            call = _call_from_record(rec)
            if call is None:
                continue
            key = call.msg_id
            if not key:  # no id to merge on: every such line is its own call
                anonymous += 1
                key = f"<anonymous line {anonymous}>"
            prev = best.get(key)
            if prev is None:
                best[key] = call
                continue
            lines = prev.lines + 1
            final = prev.final or call.final
            if call.output >= prev.output:
                best[key] = call
            best[key].lines = lines
            best[key].final = final
    return best, bad


def read_meta(transcript):
    """The agent-<id>.meta.json beside a subagent transcript, or {}."""
    meta_path = transcript.with_name(transcript.stem + ".meta.json")
    try:
        with open(meta_path, encoding="utf-8-sig") as handle:
            meta = json.load(handle)
    except (OSError, ValueError):
        return {}
    return meta if isinstance(meta, dict) else {}


def agent_label(meta, agent_id):
    description = str(meta.get("description") or "").strip()
    if description:
        return description
    phase = str(meta.get("workflowPhase") or "").strip()
    if phase:
        return f"workflow {phase} {agent_id[-8:]}"
    return f"{meta.get('agentType') or 'agent'} {agent_id[-8:]}"


def load_run(main_path, subagents=True):
    """The main transcript and every subagent transcript that belongs to it."""
    main_path = Path(main_path)
    calls, bad = read_transcript(main_path)
    contexts = [Context("main", MAIN_LABEL, "main", "main", main_path, calls, bad)]
    warnings = []
    sub_dir = main_path.parent / main_path.stem / "subagents"
    if subagents and sub_dir.is_dir():
        for transcript in sorted(sub_dir.rglob("*.jsonl")):
            meta = read_meta(transcript)
            stem = transcript.stem
            agent_id = stem[len("agent-"):] if stem.startswith("agent-") else stem
            try:
                sub_calls, sub_bad = read_transcript(transcript)
            except OSError as exc:
                warnings.append(f"could not read {transcript.name}: {exc.strerror or exc}")
                continue
            contexts.append(
                Context(
                    stem,
                    agent_label(meta, agent_id),
                    str(meta.get("agentType") or "?"),
                    classify_role(meta.get("agentType"), meta.get("description")),
                    transcript,
                    sub_calls,
                    sub_bad,
                )
            )
    return Run(main_path.stem, main_path, contexts, sub_dir if sub_dir.is_dir() else None, warnings)


# --------------------------------------------------------------------------- locating a session


def project_slug(path_text):
    """The folder name Claude Code gives a project: every non-alphanumeric character becomes '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path_text))


def default_projects_root():
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "projects"


def _transcripts_starting_with(folder, wanted):
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.jsonl") if p.stem.lower().startswith(wanted))


def resolve_session(arg, projects_root=None, project_path=None):
    """The main transcript for a .jsonl path, a full session id, or a unique id prefix."""
    candidate = Path(arg)
    if arg.lower().endswith(".jsonl") or candidate.is_file():
        if candidate.is_file():
            return candidate
        raise SessionNotFound(f"transcript file not found: {arg}")
    wanted = arg.strip().lower()
    if not re.fullmatch(r"[0-9a-f][0-9a-f-]{3,}", wanted):
        raise SessionNotFound(f"not a session id or a .jsonl path: {arg!r}")
    root = Path(projects_root) if projects_root else default_projects_root()
    if not root.is_dir():
        raise SessionNotFound(f"transcript folder not found: {root}")
    home = root / project_slug(project_path if project_path else Path.cwd())
    matches = _transcripts_starting_with(home, wanted)
    if not matches:
        for folder in sorted(root.iterdir()):
            matches.extend(_transcripts_starting_with(folder, wanted))
    if not matches:
        raise SessionNotFound(f"no session starting with {arg!r} under {root}")
    if len(matches) > 1:
        names = ", ".join(p.stem for p in matches[:6])
        raise SessionNotFound(f"ambiguous session prefix {arg!r}: {names}")
    return matches[0]


def parse_when(text):
    """An ISO 8601 time as an aware UTC datetime. A time without an offset is local time."""
    try:
        parsed = datetime.fromisoformat(text.strip())
    except ValueError:
        raise ValueError(f"not an ISO 8601 time: {text!r} (for example 2026-10-16T21:00:00+03:00)") from None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.astimezone(timezone.utc)


def _aware(moment):
    if moment is not None and moment.tzinfo is None:
        moment = moment.astimezone()
    return moment


def _z(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None


# --------------------------------------------------------------------------- report


def _short_model(name):
    return name[len("claude-"):] if name.startswith("claude-") else name


def build_report(run, since=None, until=None):
    """Aggregate a run into plain data. The window is half open: since <= call time < until."""
    since, until = _aware(since), _aware(until)
    windowed = since is not None or until is not None
    warnings = list(run.warnings)
    seen_ids = set()
    duplicates = 0
    untimed = 0
    rows = []
    model_totals = {}  # model name -> [calls, units]

    for ctx in run.contexts:
        if ctx.bad_lines:
            warnings.append(f"{ctx.bad_lines} unreadable line(s) skipped in {ctx.label}")
        counted = []
        for call in ctx.calls.values():
            if windowed:
                if call.ts is None:
                    untimed += 1
                    continue
                if (since is not None and call.ts < since) or (until is not None and call.ts >= until):
                    continue
            if call.msg_id:
                if call.msg_id in seen_ids:
                    duplicates += 1
                    continue
                seen_ids.add(call.msg_id)
            counted.append(call)
        if not counted:
            continue

        by_model = {}
        for call in counted:
            name = call.model or "unknown"
            by_model[name] = by_model.get(name, 0.0) + call.units
            tally = model_totals.setdefault(name, [0, 0.0])
            tally[0] += 1
            tally[1] += call.units
        top = max(by_model, key=by_model.get)
        stamps = sorted(c.ts for c in counted if c.ts)
        max_context = max(c.context for c in counted)
        rows.append(
            {
                "key": ctx.key,
                "label": ctx.label,
                "agent_type": ctx.agent_type,
                "role": ctx.role,
                "model": _short_model(top) + ("+" if len(by_model) > 1 else ""),
                "models": by_model,
                "calls": len(counted),
                "assistant_lines": sum(c.lines for c in counted),
                "input": sum(c.input for c in counted),
                "output": sum(c.output for c in counted),
                "cache_write": sum(c.cache_write for c in counted),
                "cache_read": sum(c.cache_read for c in counted),
                "cache_write_1h": sum(c.cache_write_1h for c in counted),
                "calls_final_output": sum(1 for c in counted if c.final),
                "units": sum(c.units for c in counted),
                "max_context": max_context,
                "first_ts": _z(stamps[0]) if stamps else None,
                "last_ts": _z(stamps[-1]) if stamps else None,
                "flags": flags_for(ctx.role, max_context),
            }
        )

    if duplicates:
        warnings.append(f"{duplicates} message id(s) also appear in another transcript; counted once")
    if untimed:
        warnings.append(f"{untimed} call(s) without a timestamp left out by the time window")

    total_units = sum(r["units"] for r in rows)
    for row in rows:
        row["share"] = row["units"] / total_units if total_units else 0.0
    rows.sort(key=lambda r: (-r["units"], r["label"]))

    def summarise(selected):
        out = {name: sum(r[name] for r in selected) for name in TOKEN_FIELDS}
        out["contexts"] = len(selected)
        out["calls"] = sum(r["calls"] for r in selected)
        out["units"] = sum(r["units"] for r in selected)
        out["share"] = out["units"] / total_units if total_units else 0.0
        out["max_context"] = max((r["max_context"] for r in selected), default=0)
        return out

    totals = summarise(rows)
    totals["assistant_lines"] = sum(r["assistant_lines"] for r in rows)
    totals["cache_write_1h"] = sum(r["cache_write_1h"] for r in rows)
    totals["calls_final_output"] = sum(r["calls_final_output"] for r in rows)

    # How many calls carry a final output_tokens (see read_transcript); the others hold a placeholder.
    output_final = {}
    for group, selected in (
        ("main", [r for r in rows if r["role"] == "main"]),
        ("subagents", [r for r in rows if r["role"] != "main"]),
    ):
        calls = sum(r["calls"] for r in selected)
        final = sum(r["calls_final_output"] for r in selected)
        output_final[group] = {"calls": calls, "final": final}
        if calls > final:
            noun = "main" if group == "main" else "subagent"
            warnings.append(
                f"output_tokens is a logging placeholder (about 8 tokens) for {calls - final} of {calls} "
                f"{noun} calls; their output, and so their units, is undercounted"
            )

    roles = [dict(role=name, **summarise([r for r in rows if r["role"] == name])) for name in ROLES]

    grouped = {}
    for row in rows:
        grouped.setdefault(row["agent_type"], []).append(row)
    agent_types = [dict(agent_type=name, **summarise(sel)) for name, sel in grouped.items()]
    agent_types.sort(key=lambda g: -g["units"])

    models = [
        {"model": name, "calls": tally[0], "units": tally[1], "share": tally[1] / total_units if total_units else 0.0}
        for name, tally in model_totals.items()
    ]
    models.sort(key=lambda m: -m["units"])

    return {
        "session": run.session,
        "source": str(run.source),
        "subagent_dir": str(run.subagent_dir) if run.subagent_dir else None,
        "subagent_transcripts": len(run.contexts) - 1,
        "window": {"since": _z(since), "until": _z(until)},
        "weights": dict(WEIGHTS),
        "thresholds": {"low_context": LOW_CONTEXT, "high_context": HIGH_CONTEXT},
        "totals": totals,
        "output_final": output_final,
        "roles": roles,
        "agent_types": agent_types,
        "models": models,
        "contexts": rows,
        "flags": {
            "under_125k": [r["label"] for r in rows if "under_125k" in r["flags"]],
            "over_250k": [r["label"] for r in rows if "over_250k" in r["flags"]],
        },
        "warnings": warnings,
    }


# --------------------------------------------------------------------------- text output


def _fmt(value):
    value = float(value)
    if abs(value) >= 1_000_000:
        return f"{value / 1e6:.2f}M"
    if abs(value) >= 10_000:
        return f"{value / 1e3:.0f}K"
    if abs(value) >= 1_000:
        return f"{value / 1e3:.1f}K"
    return f"{value:.0f}"


def _pct(fraction):
    return f"{fraction * 100:.1f}%"


def _k(count):
    return f"{count / 1000:.0f}K"


def _cut(text, width):
    return text if len(text) <= width else text[: width - 3] + "..."


def render_text(rep):
    """The report as a plain-text, fixed-width table. Labels are the only free text it prints."""
    t = rep["totals"]
    out = []
    count = rep["subagent_transcripts"]
    noun = "transcript" if count == 1 else "transcripts"
    tail = "" if rep["subagent_dir"] or count else ", no subagents folder"
    out.append(f"Run       {rep['session']}")
    out.append(f"Source    {rep['source']}  (+ {count} subagent {noun} read{tail})")
    since, until = rep["window"]["since"], rep["window"]["until"]
    if since or until:
        out.append(f"Window    {since or 'start'} .. {until or 'end'}  (UTC, since included, until excluded)")
    else:
        out.append("Window    whole transcripts")
    ratio = t["assistant_lines"] / t["calls"] if t["calls"] else 0.0
    out.append(
        f"Calls     {t['calls']} model calls, one per message id "
        f"({t['assistant_lines']} log lines, {ratio:.2f} lines per call)"
    )
    parts = [
        f"{g['final']} of {g['calls']} {noun} calls"
        for key, noun in (("main", "main"), ("subagents", "subagent"))
        for g in [rep["output_final"][key]]
        if g["calls"]
    ]
    unfinal = sum(g["calls"] - g["final"] for g in rep["output_final"].values())
    out.append(
        f"Output    final output_tokens on {' and '.join(parts)}"
        + ("; the others hold a logging placeholder" if unfinal else "")
    )
    w = rep["weights"]
    out.append(
        f"Units     input x{w['input']:g} + output x{w['output']:g} + cache write x{w['cache_write']:g} "
        f"+ cache read x{w['cache_read']:g}"
    )
    out.append("          (weights inherited from upstream measure-run.py: ratios for comparing runs, not prices)")

    out.append("")
    out.append("By role")
    out.append(
        f"  {'role':<9}{'ctx':>4}{'calls':>8}{'input':>9}{'output':>9}{'cache wr':>10}{'cache rd':>10}"
        f"{'units':>10}{'share':>8}{'max ctx':>9}"
    )
    for r in rep["roles"] + [dict(t, role="TOTAL", share=1.0 if t["units"] else 0.0)]:
        out.append(
            f"  {r['role']:<9}{r['contexts']:>4}{r['calls']:>8}{_fmt(r['input']):>9}{_fmt(r['output']):>9}"
            f"{_fmt(r['cache_write']):>10}{_fmt(r['cache_read']):>10}{_fmt(r['units']):>10}"
            f"{_pct(r['share']):>8}{_k(r['max_context']):>9}"
        )

    out.append("")
    out.append("By context (largest first)")
    out.append(
        f"  {'context':<38}{'type':<17}{'role':<10}{'model':<13}{'calls':>6}{'max ctx':>9}"
        f"{'units':>9}{'share':>8}  flags"
    )
    for r in rep["contexts"]:
        flags = " ".join(FLAG_NAMES[f] for f in r["flags"])
        out.append(
            f"  {_cut(r['label'], 37):<38}{_cut(r['agent_type'], 16):<17}{r['role']:<10}"
            f"{_cut(r['model'], 12):<13}{r['calls']:>6}{_k(r['max_context']):>9}"
            f"{_fmt(r['units']):>9}{_pct(r['share']):>8}  {flags}"
        )

    out.append("")
    out.append("By agent type")
    out.append(f"  {'type':<24}{'ctx':>4}{'calls':>8}{'units':>10}{'share':>8}")
    for g in rep["agent_types"]:
        out.append(
            f"  {_cut(g['agent_type'], 23):<24}{g['contexts']:>4}{g['calls']:>8}"
            f"{_fmt(g['units']):>10}{_pct(g['share']):>8}"
        )

    out.append("")
    out.append("By model")
    out.append(f"  {'model':<24}{'calls':>8}{'units':>10}{'share':>8}")
    for m in rep["models"]:
        out.append(f"  {_cut(_short_model(m['model']), 23):<24}{m['calls']:>8}{_fmt(m['units']):>10}{_pct(m['share']):>8}")

    out.append("")
    out.append("Subagent context flags (judged on the largest context each reached)")
    low = [f"{r['label']} ({_k(r['max_context'])})" for r in rep["contexts"] if "under_125k" in r["flags"]]
    high = [f"{r['label']} ({_k(r['max_context'])})" for r in rep["contexts"] if "over_250k" in r["flags"]]
    out.append(f"  under 125K, delegates only:  {len(low)}" + (" - " + "; ".join(low) if low else ""))
    out.append(f"  over 250K, any subagent:     {len(high)}" + (" - " + "; ".join(high) if high else ""))

    if rep["warnings"]:
        out.append("")
        out.append("Warnings")
        out.extend(f"  {w_}" for w_ in rep["warnings"])
    return "\n".join(out)


# --------------------------------------------------------------------------- command line


def build_parser():
    parser = argparse.ArgumentParser(
        prog="measure_run.py",
        description="Read-only token measurement of a Claude Code session and its subagents.",
    )
    parser.add_argument("session", help="session id, unique id prefix, or path to a transcript .jsonl")
    parser.add_argument("--since", help="count calls at or after this ISO 8601 time (no offset means local time)")
    parser.add_argument("--until", help="count calls before this ISO 8601 time (excluded)")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--no-subagents", action="store_true", help="count the main transcript only")
    parser.add_argument("--projects-dir", help="folder holding the per-project transcript folders")
    parser.add_argument("--project", help="project path whose transcript folder is searched first")
    return parser


def main(argv=None):
    """Exit codes: 0 report printed, 2 bad arguments or session not found, 3 no model calls counted."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 0
    try:
        since = parse_when(args.since) if args.since else None
        until = parse_when(args.until) if args.until else None
    except ValueError as exc:
        print(f"measure_run: {exc}", file=sys.stderr)
        return 2
    if since and until and until <= since:
        print("measure_run: --until must be later than --since", file=sys.stderr)
        return 2
    try:
        main_path = resolve_session(args.session, args.projects_dir, args.project)
    except SessionNotFound as exc:
        print(f"measure_run: {exc}", file=sys.stderr)
        return 2
    run = load_run(main_path, subagents=not args.no_subagents)
    report = build_report(run, since, until)
    if not report["totals"]["calls"]:
        window = " in that time window" if since or until else ""
        print(f"measure_run: no model calls found in {main_path}{window}", file=sys.stderr)
        return 3
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))
    return 0


def _configure_console():
    """A cp1252 console cannot print every label; show '?' instead of failing."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


if __name__ == "__main__":
    _configure_console()
    sys.exit(main())
