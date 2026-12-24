"""Teeth for the token measurement tool (scripts/measure_run.py).

Network-free. Every case builds a synthetic Claude Code session under a
temp directory: a main transcript plus `<session>/subagents/agent-<id>.jsonl` and `.meta.json`.
Nothing here reads the owner's real transcripts.

What each group protects:
  CountingTests     one model call = one assistant message id (Claude Code writes one call as
                    several lines; counting lines inflated the upstream totals 1.8 to 1.9 times)
  NormalisationTests the unit arithmetic and the inherited weights
  RoleTests         main / delegate / reviewer / scout split and its label rules
  FlagTests         the 125K and 250K context flags, including the exact boundaries
  WindowTests       --since / --until, half-open, time-zone aware
  ResolveTests      session id, id prefix and path lookup; subagent discovery
  HeaderTests       the upstream credit and MIT notice stay in the file header
  CliTests          text and JSON output, exit codes, and that no message text is ever printed

Run: python scripts/tests/test_measure_run.py   (or via discovery,
python -m unittest discover -s scripts/tests -p "test_measure_run.py").
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO / "scripts" / "measure_run.py"

CANARY = "CANARY-MESSAGE-TEXT-DO-NOT-PRINT"


def _load():
    spec = importlib.util.spec_from_file_location("measure_run_under_test", MODULE_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolve their module through sys.modules
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


# --------------------------------------------------------------------------- fixture builders


def usage(inp=0, out=0, cw=0, cr=0, cw_1h=0):
    return {
        "input_tokens": inp,
        "output_tokens": out,
        "cache_creation_input_tokens": cw,
        "cache_read_input_tokens": cr,
        "cache_creation": {"ephemeral_5m_input_tokens": cw - cw_1h, "ephemeral_1h_input_tokens": cw_1h},
        "service_tier": "standard",
    }


def ts(hour, minute=0, day=16):
    return f"2026-10-{day:02d}T{hour:02d}:{minute:02d}:00.000Z"


def call_lines(msg_id, final, when, model="claude-opus-5-5", lines=1, partial_out=8, finished=True):
    """One model call written as `lines` lines with the same message id.

    Like Claude Code's stream log: every line repeats input and cache usage, the early lines carry
    a partial output_tokens, and only the last line carries the final one and a stop_reason.
    With finished=False no line has a stop_reason and every line keeps the placeholder output, as
    most calls in a subagent transcript do.
    """
    out = []
    for i in range(lines):
        u = dict(final)
        last = i == lines - 1
        if not last or not finished:
            u["output_tokens"] = partial_out
        out.append(
            {
                "type": "assistant",
                "uuid": f"{msg_id}-line{i}",
                "timestamp": when,
                "isSidechain": False,
                "message": {
                    "id": msg_id,
                    "role": "assistant",
                    "model": model,
                    "stop_reason": "end_turn" if (last and finished) else None,
                    "content": [{"type": "text", "text": CANARY}],
                    "usage": u,
                },
            }
        )
    return out


def user_line(when="2026-10-16T18:00:00.000Z"):
    return {
        "type": "user",
        "uuid": "u-" + when,
        "timestamp": when,
        "message": {"role": "user", "content": CANARY},
    }


def write_jsonl(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write((r if isinstance(r, str) else json.dumps(r)) + "\n")


def write_session(root: Path, session_id, main_records, subagents=(), project="D--Fake-Project"):
    """subagents: iterable of (agent_id, meta_dict_or_None, records, relative_dir)."""
    folder = root / project
    main_path = folder / f"{session_id}.jsonl"
    write_jsonl(main_path, main_records)
    for agent_id, meta, records, rel in subagents:
        base = folder / session_id / "subagents" / rel
        write_jsonl(base / f"agent-{agent_id}.jsonl", records)
        if meta is not None:
            (base / f"agent-{agent_id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return main_path


def agent(agent_id, agent_type, description, records, rel=""):
    meta = {"agentType": agent_type, "spawnDepth": 1}
    if description is not None:
        meta["description"] = description
    return (agent_id, meta, records, rel)


class TempCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def report(self, main_records, subagents=(), since=None, until=None):
        path = write_session(self.root, "s1", main_records, subagents)
        run = MOD.load_run(path)
        return MOD.build_report(run, since=since, until=until)


def by_label(report, label):
    rows = [c for c in report["contexts"] if c["label"] == label]
    assert len(rows) == 1, f"expected one context labelled {label!r}, got {len(rows)}"
    return rows[0]


def by_role(report, role):
    return next(r for r in report["roles"] if r["role"] == role)


# --------------------------------------------------------------------------- counting


class CountingTests(TempCase):
    def test_streamed_lines_with_one_message_id_are_one_call(self):
        # three calls written as 3 + 2 + 1 lines; tokens are repeated on every line of a call
        records = (
            call_lines("m1", usage(inp=2, out=495, cw=50_000), ts(18), lines=3)
            + call_lines("m2", usage(inp=3, out=300, cw=100, cr=50_100), ts(18, 1), lines=2)
            + call_lines("m3", usage(inp=1, out=40, cr=50_300), ts(18, 2), lines=1)
        )
        rep = self.report(records)
        t = rep["totals"]
        self.assertEqual(t["calls"], 3, "three message ids are three calls, whatever the line count")
        self.assertEqual(t["assistant_lines"], 6)
        self.assertEqual(t["output"], 495 + 300 + 40, "final output of each call, not the partial lines")
        self.assertEqual(t["input"], 2 + 3 + 1)
        self.assertEqual(t["cache_write"], 50_000 + 100, "cache write is counted once per call")
        self.assertEqual(t["cache_read"], 50_100 + 50_300, "cache read is counted once per call")

    def test_the_line_with_the_most_output_is_the_final_usage(self):
        # the final line comes first in the file (out of order); it must still win
        final = call_lines("m1", usage(out=495, cw=1000), ts(18), lines=1)[0]
        partial = call_lines("m1", usage(out=8, cw=1000), ts(18), lines=1)[0]
        rep = self.report([final, partial])
        self.assertEqual(rep["totals"]["calls"], 1)
        self.assertEqual(rep["totals"]["output"], 495)

    def test_synthetic_empty_and_broken_lines_are_not_calls(self):
        synthetic = call_lines("syn", usage(), ts(18), model="<synthetic>")
        no_usage = {"type": "assistant", "uuid": "x", "timestamp": ts(18), "message": {"id": "nu", "role": "assistant"}}
        records = [
            user_line(),
            *synthetic,
            no_usage,
            "{this is not json",
            *call_lines("real", usage(inp=1, out=5, cr=100), ts(18, 5)),
        ]
        rep = self.report(records)
        self.assertEqual(rep["totals"]["calls"], 1)
        self.assertTrue(any("1 unreadable" in w for w in rep["warnings"]), rep["warnings"])

    def test_a_message_id_in_two_transcripts_is_counted_once_and_reported(self):
        shared = call_lines("shared", usage(inp=1, out=50, cr=1000), ts(18))
        own = call_lines("own", usage(inp=1, out=60, cr=2000), ts(18, 1))
        rep = self.report(
            shared + own,
            subagents=[agent("a1", "general-purpose", "Build a widget", shared)],
        )
        self.assertEqual(rep["totals"]["calls"], 2)
        main_row = by_label(rep, "main session")
        self.assertEqual(main_row["calls"], 2, "the first transcript that holds the id keeps it")
        self.assertTrue(any("also appear in another transcript" in w for w in rep["warnings"]), rep["warnings"])

    def test_calls_without_a_final_output_count_are_counted_and_disclosed(self):
        # a subagent transcript keeps the streaming placeholder on most calls: no stop_reason anywhere
        main = call_lines("m1", usage(out=500, cr=1000), ts(18)) + call_lines("m2", usage(out=900, cr=1000), ts(18, 1))
        sub = (
            call_lines("s1", usage(out=900, cr=1000), ts(18, 2), finished=False)
            + call_lines("s2", usage(out=900, cr=1000), ts(18, 3), finished=False, lines=3)
            + call_lines("s3", usage(out=300, cr=1000), ts(18, 4))
        )
        rep = self.report(main, [agent("a1", "general-purpose", "Build a widget", sub)])
        self.assertEqual(rep["totals"]["calls"], 5)
        self.assertEqual(rep["totals"]["calls_final_output"], 3)
        self.assertEqual(rep["output_final"], {"main": {"calls": 2, "final": 2}, "subagents": {"calls": 3, "final": 1}})
        sub_row = by_label(rep, "Build a widget")
        self.assertEqual(sub_row["calls_final_output"], 1)
        self.assertEqual(sub_row["output"], 8 + 8 + 300, "an unfinished call keeps its logged placeholder")
        self.assertEqual(len([w for w in rep["warnings"] if "logging placeholder" in w]), 1, rep["warnings"])
        self.assertTrue(any("2 of 3 subagent calls" in w for w in rep["warnings"]), rep["warnings"])

    def test_a_final_line_anywhere_in_the_call_finalises_it(self):
        lines = call_lines("m1", usage(out=495, cr=1000), ts(18), lines=3)  # last line has the stop_reason
        lines.reverse()  # the final line is read first
        rep = self.report(lines)
        self.assertEqual(rep["totals"]["calls_final_output"], 1)
        self.assertEqual(rep["warnings"], [])

    def test_lines_without_a_message_id_are_each_their_own_call(self):
        def bare(when):
            line = call_lines("x", usage(inp=1, out=10, cr=100), when)[0]
            del line["message"]["id"]
            return line

        rep = self.report([bare(ts(18)), bare(ts(18, 1)), *call_lines("m1", usage(out=5), ts(18, 2))])
        self.assertEqual(rep["totals"]["calls"], 3)

    def test_largest_context_is_input_plus_cache_write_plus_cache_read(self):
        records = (
            call_lines("m1", usage(inp=10, out=1, cw=1000, cr=10_000), ts(18))
            + call_lines("m2", usage(inp=5, out=1, cr=30_000), ts(18, 1))
            + call_lines("m3", usage(inp=5, out=1, cr=20_000), ts(18, 2))
        )
        rep = self.report(records)
        self.assertEqual(by_label(rep, "main session")["max_context"], 30_005)
        self.assertEqual(rep["totals"]["max_context"], 30_005)


# --------------------------------------------------------------------------- normalisation


class NormalisationTests(TempCase):
    def test_weights_are_the_inherited_ones(self):
        self.assertEqual(
            MOD.WEIGHTS,
            {"input": 1.0, "output": 5.0, "cache_write": 1.25, "cache_read": 0.1},
        )

    def test_units_arithmetic(self):
        # 10 x1 + 100 x5 + 1000 x1.25 + 10000 x0.1 = 10 + 500 + 1250 + 1000 = 2760
        self.assertAlmostEqual(MOD.units(input=10, output=100, cache_write=1000, cache_read=10_000), 2760.0)
        rep = self.report(call_lines("m1", usage(inp=10, out=100, cw=1000, cr=10_000), ts(18)))
        self.assertAlmostEqual(rep["totals"]["units"], 2760.0)
        self.assertAlmostEqual(by_label(rep, "main session")["units"], 2760.0)

    def test_each_weight_moves_units_on_its_own(self):
        self.assertAlmostEqual(MOD.units(input=1), 1.0)
        self.assertAlmostEqual(MOD.units(output=1), 5.0)
        self.assertAlmostEqual(MOD.units(cache_write=1), 1.25)
        self.assertAlmostEqual(MOD.units(cache_read=1), 0.1)

    def test_shares_are_fractions_of_the_run_total(self):
        main = call_lines("m1", usage(out=100), ts(18))  # 500 units
        sub = call_lines("s1", usage(out=300), ts(18, 1))  # 1500 units
        rep = self.report(main, subagents=[agent("a1", "general-purpose", "Build a widget", sub)])
        self.assertAlmostEqual(rep["totals"]["units"], 2000.0)
        self.assertAlmostEqual(by_label(rep, "main session")["share"], 0.25)
        self.assertAlmostEqual(by_label(rep, "Build a widget")["share"], 0.75)
        self.assertAlmostEqual(sum(c["share"] for c in rep["contexts"]), 1.0)

    def test_units_are_summed_per_model(self):
        records = (
            call_lines("m1", usage(out=100), ts(18), model="claude-opus-5-5")
            + call_lines("m2", usage(out=100), ts(18, 1), model="claude-sonnet-5-5")
            + call_lines("m3", usage(out=200), ts(18, 2), model="claude-sonnet-5-5")
        )
        rep = self.report(records)
        models = {m["model"]: m for m in rep["models"]}
        self.assertAlmostEqual(models["claude-opus-5-5"]["units"], 500.0)
        self.assertAlmostEqual(models["claude-sonnet-5-5"]["units"], 1500.0)
        self.assertEqual(models["claude-sonnet-5-5"]["calls"], 2)

    def test_one_hour_cache_writes_are_reported_but_not_reweighted(self):
        rep = self.report(call_lines("m1", usage(cw=1000, cw_1h=400), ts(18)))
        self.assertEqual(rep["totals"]["cache_write"], 1000)
        self.assertEqual(rep["totals"]["cache_write_1h"], 400)
        self.assertAlmostEqual(rep["totals"]["units"], 1250.0)


# --------------------------------------------------------------------------- roles


class RoleTests(TempCase):
    ROLE_TABLE = [
        # agent type, description, expected role
        ("general-purpose", "Model the login form and its validation", "delegate"),
        ("general-purpose", "Finish the settings page", "delegate"),
        ("general-purpose", "Load test of importer r08", "delegate"),
        ("backend-specialist", "Cache track: candidate, cost, gain", "delegate"),
        ("general-purpose", "Independent review of the diff", "reviewer"),
        ("general-purpose", "Independent review of risky code", "reviewer"),
        ("general-purpose", "Blind acceptance against the bug list", "reviewer"),
        ("general-purpose", "Review importer fixes and E1", "reviewer"),
        ("general-purpose", "Re-review of the repair", "reviewer"),
        ("general-purpose", "Fix review findings", "delegate"),
        ("general-purpose", "Repair after the review", "delegate"),
        ("design-critic", "Coherence pass", "reviewer"),
        ("design-clarifier", None, "reviewer"),
        ("Explore", "Map the session store setup", "scout"),
        ("Explore", "Check UI findings vs code", "scout"),
        ("Plan", "Outline the migration", "scout"),
        ("general-purpose", "Diagnose sync and flow bugs", "scout"),
        ("general-purpose", "Investigate UI issues", "scout"),
        ("general-purpose", "Query planner trial on the big table", "scout"),
        ("general-purpose", "Research queue and scheduling tools", "scout"),
        ("general-purpose", "Evaluate two parser libraries", "scout"),
        ("workflow-subagent", None, "delegate"),
        ("", "", "delegate"),
    ]

    def test_classify_role_table(self):
        for agent_type, description, expected in self.ROLE_TABLE:
            with self.subTest(agent_type=agent_type, description=description):
                self.assertEqual(MOD.classify_role(agent_type, description), expected)

    def test_role_split_adds_up(self):
        main = call_lines("m1", usage(out=100), ts(18)) + call_lines("m2", usage(out=100), ts(18, 1))  # 1000
        subs = [
            agent("a1", "general-purpose", "Model the schema", call_lines("d1", usage(out=200), ts(18, 2))),  # 1000
            agent("a2", "general-purpose", "Fix review findings", call_lines("d2", usage(out=100), ts(18, 3))),  # 500
            agent("a3", "general-purpose", "Independent review of the diff", call_lines("r1", usage(out=60), ts(18, 4))),  # 300
            agent("a4", "general-purpose", "Blind acceptance of the delivery", call_lines("r2", usage(out=40), ts(18, 5))),  # 200
            agent("a5", "Explore", "Map the session store setup", call_lines("s1", usage(out=20), ts(18, 6))),  # 100
        ]
        rep = self.report(main, subs)

        main_r, deleg, rev, scout = (by_role(rep, r) for r in ("main", "delegate", "reviewer", "scout"))
        self.assertEqual((main_r["contexts"], main_r["calls"]), (1, 2))
        self.assertEqual((deleg["contexts"], deleg["calls"]), (2, 2))
        self.assertEqual((rev["contexts"], rev["calls"]), (2, 2))
        self.assertEqual((scout["contexts"], scout["calls"]), (1, 1))
        self.assertAlmostEqual(main_r["units"], 1000.0)
        self.assertAlmostEqual(deleg["units"], 1500.0)
        self.assertAlmostEqual(rev["units"], 500.0)
        self.assertAlmostEqual(scout["units"], 100.0)
        self.assertAlmostEqual(sum(r["units"] for r in rep["roles"]), rep["totals"]["units"])
        self.assertAlmostEqual(sum(r["share"] for r in rep["roles"]), 1.0)
        self.assertEqual([r["role"] for r in rep["roles"]], ["main", "delegate", "reviewer", "scout"])

    def test_agent_types_are_grouped(self):
        subs = [
            agent("a1", "general-purpose", "Model the schema", call_lines("d1", usage(out=200), ts(18, 2))),
            agent("a2", "general-purpose", "Model the cache", call_lines("d2", usage(out=100), ts(18, 3))),
            agent("a3", "Explore", "Map the session store setup", call_lines("s1", usage(out=20), ts(18, 6))),
        ]
        rep = self.report(call_lines("m1", usage(out=10), ts(18)), subs)
        groups = {g["agent_type"]: g for g in rep["agent_types"]}
        self.assertEqual(groups["general-purpose"]["contexts"], 2)
        self.assertEqual(groups["general-purpose"]["calls"], 2)
        self.assertEqual(groups["Explore"]["contexts"], 1)
        self.assertEqual(groups["main"]["contexts"], 1)

    def test_a_subagent_without_meta_is_labelled_by_its_id(self):
        sub = ("a1b2c3d4e5f6a7b8c", None, call_lines("d1", usage(out=10), ts(18, 2)), "")
        rep = self.report(call_lines("m1", usage(out=10), ts(18)), [sub])
        labels = [c["label"] for c in rep["contexts"]]
        self.assertTrue(any("a7b8c" in label for label in labels), labels)
        self.assertEqual(rep["totals"]["contexts"], 2)

    def test_workflow_subagents_in_nested_folders_are_found(self):
        sub = agent("w1", "workflow-subagent", None, call_lines("w", usage(out=10), ts(18, 2)), rel="workflows/wf_1")
        rep = self.report(call_lines("m1", usage(out=10), ts(18)), [sub])
        self.assertEqual(rep["totals"]["contexts"], 2)
        self.assertEqual(rep["totals"]["calls"], 2)


# --------------------------------------------------------------------------- flags


class FlagTests(TempCase):
    def flags_for(self, agent_type, description, context):
        sub = agent("a1", agent_type, description, call_lines("c1", usage(cr=context, out=1), ts(18, 2)))
        rep = self.report(call_lines("m1", usage(cr=900_000, out=1), ts(18)), [sub])
        return by_label(rep, description)["flags"], rep

    def test_a_delegate_under_125k_is_flagged_low(self):
        flags, rep = self.flags_for("general-purpose", "Model the schema", 100_000)
        self.assertEqual(flags, ["under_125k"])
        self.assertEqual(rep["flags"]["under_125k"], ["Model the schema"])

    def test_the_125k_boundary_is_exact(self):
        self.assertEqual(self.flags_for("general-purpose", "Model A", 124_999)[0], ["under_125k"])
        self.assertEqual(self.flags_for("general-purpose", "Model B", 125_000)[0], [])

    def test_the_250k_boundary_is_exact(self):
        self.assertEqual(self.flags_for("general-purpose", "Model C", 250_000)[0], [])
        self.assertEqual(self.flags_for("general-purpose", "Model D", 250_001)[0], ["over_250k"])

    def test_a_reviewer_over_250k_is_flagged_but_never_low(self):
        self.assertEqual(self.flags_for("general-purpose", "Independent review of the diff", 300_000)[0], ["over_250k"])
        self.assertEqual(self.flags_for("general-purpose", "Independent review of the parser", 60_000)[0], [])

    def test_a_small_scout_is_not_flagged(self):
        self.assertEqual(self.flags_for("Explore", "Map the session store setup", 40_000)[0], [])

    def test_the_main_session_is_never_flagged(self):
        flags, rep = self.flags_for("general-purpose", "Model the schema", 200_000)
        self.assertEqual(by_label(rep, "main session")["flags"], [])
        self.assertNotIn("main session", rep["flags"]["over_250k"])


# --------------------------------------------------------------------------- window


class WindowTests(TempCase):
    def records(self):
        return (
            call_lines("m10", usage(out=10), ts(10))
            + call_lines("m11", usage(out=20), ts(11))
            + call_lines("m12", usage(out=40), ts(12))
        )

    def test_window_is_half_open(self):
        since = MOD.parse_when("2026-10-16T11:00:00Z")
        until = MOD.parse_when("2026-10-16T12:00:00Z")
        rep = self.report(self.records(), since=since, until=until)
        self.assertEqual(rep["totals"]["calls"], 1)
        self.assertEqual(rep["totals"]["output"], 20)

    def test_since_only_and_until_only(self):
        rep = self.report(self.records(), since=MOD.parse_when("2026-10-16T11:00:00Z"))
        self.assertEqual(rep["totals"]["output"], 60)
        rep = self.report(self.records(), until=MOD.parse_when("2026-10-16T11:00:00Z"))
        self.assertEqual(rep["totals"]["output"], 10)

    def test_parse_when_understands_offsets_and_z(self):
        utc = datetime(2026, 10, 16, 18, 0, tzinfo=timezone.utc)
        self.assertEqual(MOD.parse_when("2026-10-16T21:00:00+03:00"), utc)
        self.assertEqual(MOD.parse_when("2026-10-16T18:00:00Z"), utc)
        self.assertEqual(MOD.parse_when("2026-10-16T18:00:00.000Z"), utc)

    def test_a_naive_time_is_local_time(self):
        parsed = MOD.parse_when("2026-10-16T18:00:00")
        self.assertIsNotNone(parsed.tzinfo)
        self.assertEqual(parsed, datetime(2026, 10, 16, 18, 0).astimezone())

    def test_a_bad_time_is_refused(self):
        with self.assertRaises(ValueError):
            MOD.parse_when("yesterday")

    def test_a_context_with_no_call_in_the_window_is_left_out(self):
        early = agent("a1", "general-purpose", "Early work", call_lines("e1", usage(out=5), ts(8)))
        late = agent("a2", "general-purpose", "Late work", call_lines("l1", usage(out=5), ts(11, 30)))
        rep = self.report(
            self.records(),
            [early, late],
            since=MOD.parse_when("2026-10-16T11:00:00Z"),
            until=MOD.parse_when("2026-10-16T12:00:00Z"),
        )
        labels = {c["label"] for c in rep["contexts"]}
        self.assertEqual(labels, {"main session", "Late work"})
        self.assertEqual(rep["totals"]["contexts"], 2)

    def test_window_bounds_are_echoed_in_utc(self):
        rep = self.report(
            self.records(),
            since=MOD.parse_when("2026-10-16T14:00:00+03:00"),
            until=MOD.parse_when("2026-10-16T15:00:00+03:00"),
        )
        self.assertEqual(rep["window"]["since"], "2026-10-16T11:00:00Z")
        self.assertEqual(rep["window"]["until"], "2026-10-16T12:00:00Z")


# --------------------------------------------------------------------------- resolving a session


class ResolveTests(TempCase):
    def test_project_slug_matches_claude_code_folder_names(self):
        self.assertEqual(
            MOD.project_slug("D:\\Work\\Projects\\ExampleApp"),
            "D--Work-Projects-ExampleApp",
        )

    def test_id_prefix_resolves_in_the_project_folder(self):
        main = write_session(self.root, "a493ff0f-3117-48fa-951b-db428a08362e", call_lines("m", usage(out=1), ts(18)),
                             project=MOD.project_slug("D:\\Fake\\Proj"))
        found = MOD.resolve_session("a493ff0f", projects_root=self.root, project_path="D:\\Fake\\Proj")
        self.assertEqual(found.resolve(), main.resolve())

    def test_id_prefix_falls_back_to_every_project_folder(self):
        main = write_session(self.root, "bbbb1111-0000-0000-0000-000000000000", call_lines("m", usage(out=1), ts(18)),
                             project="D--Other-Project")
        found = MOD.resolve_session("bbbb1111", projects_root=self.root, project_path="D:\\Fake\\Proj")
        self.assertEqual(found.resolve(), main.resolve())

    def test_an_ambiguous_prefix_names_the_candidates(self):
        write_session(self.root, "cccc1111-0000-0000-0000-000000000001", call_lines("m1", usage(out=1), ts(18)))
        write_session(self.root, "cccc1111-0000-0000-0000-000000000002", call_lines("m2", usage(out=1), ts(18)))
        with self.assertRaises(MOD.SessionNotFound) as ctx:
            MOD.resolve_session("cccc1111", projects_root=self.root, project_path="D:\\Fake\\Proj")
        self.assertIn("ambiguous", str(ctx.exception))

    def test_an_unknown_id_is_refused(self):
        with self.assertRaises(MOD.SessionNotFound):
            MOD.resolve_session("deadbeef", projects_root=self.root, project_path="D:\\Fake\\Proj")

    def test_a_path_is_used_as_given(self):
        main = write_session(self.root, "s9", call_lines("m", usage(out=1), ts(18)))
        self.assertEqual(MOD.resolve_session(str(main), projects_root=self.root).resolve(), main.resolve())
        with self.assertRaises(MOD.SessionNotFound):
            MOD.resolve_session(str(main) + ".missing.jsonl", projects_root=self.root)

    def test_the_subagents_folder_belongs_to_the_session_stem(self):
        sub = agent("a1", "general-purpose", "Model the schema", call_lines("d1", usage(out=10), ts(18, 2)))
        other = write_session(self.root, "s2", call_lines("x", usage(out=1), ts(18)),
                              [agent("zz", "general-purpose", "Not mine", call_lines("z", usage(out=1), ts(18)))])
        main = write_session(self.root, "s1", call_lines("m", usage(out=10), ts(18)), [sub])
        run = MOD.load_run(main)
        self.assertEqual(len(run.contexts), 2)
        self.assertEqual({c.label for c in run.contexts}, {"main session", "Model the schema"})
        self.assertTrue(other.exists())


# --------------------------------------------------------------------------- provenance


class HeaderTests(unittest.TestCase):
    def test_the_file_header_credits_upstream_and_keeps_the_mit_notice(self):
        head = MODULE_PATH.read_text(encoding="utf-8")[:4000]
        for needle in ("github.com/nick-vels/skills", "9fc898c", "MIT License", "Copyright (c) 2026 Nick Vels"):
            self.assertIn(needle, head)


# --------------------------------------------------------------------------- CLI


class CliTests(TempCase):
    def make_session(self):
        main = call_lines("m1", usage(inp=2, out=100, cw=5000, cr=60_000), ts(18)) + [user_line()]
        subs = [
            agent("a1", "general-purpose", "Model the schema", call_lines("d1", usage(inp=2, out=200, cr=100_000), ts(18, 2))),
            agent("a2", "general-purpose", "Independent review of the diff", call_lines("r1", usage(inp=2, out=50, cr=300_000), ts(18, 3))),
        ]
        return write_session(self.root, "s1", main, subs)

    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = MOD.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_text_report_names_the_roles_the_total_and_the_flags(self):
        path = self.make_session()
        code, out, err = self.run_main([str(path)])
        self.assertEqual(code, 0, err)
        for needle in ("main", "delegate", "reviewer", "scout", "TOTAL", "Model the schema", "units", "under 125K", "over 250K",
                       "final output_tokens on 1 of 1 main calls and 2 of 2 subagent calls"):
            self.assertIn(needle, out)
        self.assertNotIn("placeholder", out)

    def test_text_report_discloses_placeholder_output(self):
        sub = call_lines("s1", usage(out=900, cr=1000), ts(18, 2), finished=False)
        path = write_session(self.root, "s5", call_lines("m1", usage(out=5), ts(18)),
                             [agent("a1", "general-purpose", "Build a widget", sub)])
        code, out, err = self.run_main([str(path)])
        self.assertEqual(code, 0, err)
        self.assertIn("1 of 1 main calls and 0 of 1 subagent calls; the others hold a logging placeholder", out)
        self.assertIn("Warnings", out)

    def test_json_report_parses_and_matches_the_text_totals(self):
        path = self.make_session()
        code, out, err = self.run_main([str(path), "--json"])
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(data["totals"]["contexts"], 3)
        self.assertEqual(data["totals"]["calls"], 3)
        self.assertEqual({r["role"] for r in data["roles"]}, {"main", "delegate", "reviewer", "scout"})
        self.assertEqual(data["weights"]["cache_read"], 0.1)

    def test_no_message_text_reaches_the_output(self):
        path = self.make_session()
        for argv in ([str(path)], [str(path), "--json"]):
            code, out, err = self.run_main(argv)
            self.assertEqual(code, 0, err)
            self.assertNotIn(CANARY, out)
            self.assertNotIn(CANARY, err)

    def test_session_id_with_projects_dir(self):
        write_session(self.root, "abcd1234-0000-0000-0000-000000000000", call_lines("m", usage(out=10), ts(18)))
        code, out, err = self.run_main(["abcd1234", "--projects-dir", str(self.root), "--project", "D:\\Nowhere"])
        self.assertEqual(code, 0, err)
        self.assertIn("abcd1234-0000-0000-0000-000000000000", out)

    def test_unknown_session_exits_2_and_says_so(self):
        code, out, err = self.run_main(["deadbeef", "--projects-dir", str(self.root), "--project", "D:\\Nowhere"])
        self.assertEqual(code, 2)
        self.assertIn("deadbeef", err)

    def test_an_empty_window_exits_3_rather_than_reporting_zero_as_success(self):
        path = self.make_session()
        code, out, err = self.run_main([str(path), "--since", "2030-01-01T00:00:00Z"])
        self.assertEqual(code, 3)
        self.assertIn("no model calls", err)

    def test_a_bad_time_exits_2(self):
        path = self.make_session()
        code, out, err = self.run_main([str(path), "--since", "yesterday"])
        self.assertEqual(code, 2)

    def test_no_subagents_flag_counts_the_main_transcript_only(self):
        path = self.make_session()
        code, out, err = self.run_main([str(path), "--json", "--no-subagents"])
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(data["totals"]["contexts"], 1)
        self.assertEqual(data["totals"]["calls"], 1)

    def test_text_report_is_ascii_for_ascii_labels(self):
        path = self.make_session()
        code, out, err = self.run_main([str(path)])
        self.assertEqual(code, 0, err)
        self.assertTrue(out.isascii(), [ch for ch in out if not ch.isascii()][:5])

    def test_a_session_without_a_subagents_folder_says_so(self):
        path = write_session(self.root, "s7", call_lines("m1", usage(out=10), ts(18)))
        code, out, err = self.run_main([str(path)])
        self.assertEqual(code, 0, err)
        self.assertIn("no subagents folder", out)

    def test_claude_config_dir_moves_the_default_projects_root(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.root / "cfg")}):
            self.assertEqual(MOD.default_projects_root(), self.root / "cfg" / "projects")

    def test_the_script_runs_on_a_cp1252_console_with_a_non_ascii_label(self):
        main = call_lines("m1", usage(out=10), ts(18))
        subs = [agent("a1", "general-purpose", "\u0412\u0438\u043f\u0440\u0430\u0432\u0438\u0442\u0438 \u043a\u0430\u0440\u0442\u0443", call_lines("d1", usage(out=10), ts(18, 1)))]
        path = write_session(self.root, "s1", main, subs)
        # no -I here: it would drop the two variables that make the console behave like cp1252
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0", PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(
            [sys.executable, str(MODULE_PATH), str(path)],
            capture_output=True,
            env=env,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("cp1252", "replace"))
        self.assertNotIn(b"Traceback", proc.stderr)
        self.assertIn(b"TOTAL", proc.stdout)


if __name__ == "__main__":
    unittest.main()
