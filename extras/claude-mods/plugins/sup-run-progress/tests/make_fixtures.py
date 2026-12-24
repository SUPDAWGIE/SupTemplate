"""Regenerate tests/fixtures.ts for the sup-run-progress mod.

The fixtures are the run dashboard's real files, written by the real writer: this drives
the run dashboard's run_state.py through its own CLI parser with its single BASE path
moved to a temp dir (the same seam the dashboard's own tests use), and with its clock and run-ID minting frozen so the output is byte-stable. Nothing is written under
production/run-dashboard/.

The expected numbers come from the dashboard page itself: the page's whole <script> runs
under node with a stub DOM, `Date.now` frozen at the fixture's NOW, and this script asks
its own functions (progress, waitSpans, workedMs, dur, coverage, isWaiting) the questions
its render() asks, then checks that render()'s HTML really shows those values. The mod's
tests compare their own arithmetic with these, so a change to the page's arithmetic shows
up as a failing mod test the next time this script runs.

Run from anywhere:  python <claude-mods>/plugins/sup-run-progress/tests/make_fixtures.py
It finds the dashboard as tools/run_dashboard in a project or extras/run-dashboard in the
template; RUN_DASHBOARD_DIR names another folder. Needs node on PATH and a run_state.py with
`ask`, `--flow` and session ids. Console output stays ASCII (cp1252 console).
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True     # no __pycache__ beside run_state.py from this script

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
OUT = HERE / "fixtures.ts"



def find_dashboard() -> Path:
    named = os.environ.get("RUN_DASHBOARD_DIR")
    places = [Path(named)] if named else [REPO / "tools" / "run_dashboard", REPO / "Tools" / "run_dashboard",
                                          REPO / "extras" / "run-dashboard"]
    for place in places:
        if (place / "run_state.py").is_file():
            return place
    sys.exit("no run_state.py in " + ", ".join(str(p) for p in places) + "; set RUN_DASHBOARD_DIR")


DASH = find_dashboard()

TZ = timezone(timedelta(hours=3))
T0 = datetime(2026, 10, 19, 12, 0, 0, tzinfo=TZ)
NOW_MIN = 75                       # the fixture's "now": T0 + 75 minutes

SESSIONS = {
    "live": "f3c9a52e-0b1d-4c2a-9e51-000000000001",
    "waiting": "f3c9a52e-0b1d-4c2a-9e51-000000000002",
    "other": "f3c9a52e-0b1d-4c2a-9e51-000000000003",
    "finished": "f3c9a52e-0b1d-4c2a-9e51-000000000005",
    "none": "f3c9a52e-0b1d-4c2a-9e51-000000000009",   # owns no run
}
RUN_IDS = {
    "live": "search-redesign--20261019T090000--b585",
    "waiting": "table-sort--20261019T090500--4c1e",
    "other": "login-fix--20261019T095000--77aa",
    "stale": "old-run--20261017T200000--0d0d",
    "finished": "done-run--20261019T090000--f1f1",
}
SERVE_PORT, WHOAMI_PORT, PID = 63100, 63101, 4242


def load_writer():
    spec = importlib.util.spec_from_file_location("run_state_fixture_writer", DASH / "run_state.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def stamp(minutes: float) -> str:
    return (T0 + timedelta(minutes=minutes)).isoformat(timespec="seconds")


class Writer:
    """One CLI call per line, each at a frozen local time, as the agent would make it."""

    def __init__(self, mod):
        self.mod = mod

    def at(self, minutes: float, *argv, session: str | None = None) -> None:
        env = {"CLAUDE_CODE_SESSION_ID": session} if session else {}
        with mock.patch.object(self.mod, "now", return_value=stamp(minutes)), \
                mock.patch.dict(os.environ, env, clear=False), \
                contextlib.redirect_stdout(io.StringIO()):
            if not session:
                os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
            args = self.mod.build_parser().parse_args([str(a) for a in argv])
            args.func(args)

    def init(self, minutes: float, key: str, slug: str, title: str, *extra, session=None):
        run_id = RUN_IDS[key]
        with mock.patch.object(self.mod, "mint_run_id", return_value=run_id):
            self.at(minutes, "init", "--slug", slug, "--title", title, *extra, session=session)
        return run_id


def write_runs(mod) -> None:
    w = Writer(mod)
    H = 60  # minutes per hour

    # an abandoned run from before session ids were recorded: unfinished, silent for 30 h
    r = w.init(-40 * H, "stale", "old-run", "Покинутий прогін")
    w.at(-30 * H, "stage", "context", "--status", "active", "--run", r)

    # a run another session started and finished
    r = w.init(-3 * H, "finished", "done-run", "Завершений прогін", session=SESSIONS["finished"])
    w.at(-2 * H, "stage", "context", "--status", "done", "--run", r)
    w.at(-1 * H, "finish", "--run", r)

    # the main fixture: implement under way, two answered waits in its history
    r = w.init(0, "live", "search-redesign", "Search redesign: plan B",
               "--mode", "semi", "--size", "L", "--crew", "standard", session=SESSIONS["live"])
    w.at(1, "stage", "context", "--status", "active", "--run", r)
    w.at(2, "stage", "context", "--status", "done", "--run", r)
    w.at(3, "ask", "briefing", "--note", "бриф у чаті: чотири питання", "--run", r)
    w.at(13, "answered", "--run", r)
    w.at(14, "stage", "interview", "--status", "done", "--note", "план B схвалено", "--run", r)
    w.at(15, "stage", "design", "--status", "active", "--run", r)
    w.at(25, "stage", "design", "--status", "done", "--note", "README, розділ 7", "--run", r)
    w.at(26, "stage", "clarify", "--status", "skipped", "--note", "звірено під час планування", "--run", r)
    w.at(26, "stage", "contract", "--status", "skipped", "--note", "контракти не змінюються", "--run", r)
    w.at(27, "stage", "taskmap", "--status", "done", "--run", r)
    w.at(28, "stage", "implement", "--status", "active", "--note", "хвиля 1: три делегати", "--run", r)
    w.at(29, "task", "T01", "--title", "Замір швидкості", "--wave", 1, "--zone", "src/metrics/",
         "--status", "in-progress", "--run", r)
    w.at(29, "task", "T02", "--title", "Індекс пошуку", "--wave", 1,
         "--zone", "src/search/index.py", "docs/search.md",
         "--status", "in-progress", "--run", r)
    w.at(29, "task", "T03", "--title", "Рядок пошуку", "--wave", 1, "--zone", "src/ui/search/",
         "--status", "in-progress", "--run", r)
    w.at(30, "task", "T04", "--title", "Панель фільтрів", "--wave", 2,
         "--zone", "src/filters/", "--run", r)
    w.at(30, "task", "T05", "--title", "Фінальне ревʼю", "--wave", 3, "--run", r)
    w.at(40, "task", "T01", "--status", "done", "--tests", "12/0", "--run", r)
    w.at(41, "ask", "plan", "--note", "план хвилі 2 у чаті — чекаю на «так»", "--run", r)
    w.at(56, "answered", "--run", r)
    w.at(57, "task", "T02", "--status", "repair", "--bump-repairs", "--run", r)
    w.at(58, "task", "T03", "--status", "review", "--tests", "78/0", "--run", r)
    w.at(60, "task", "T02", "--status", "review", "--tests", "55/0", "--run", r)
    w.at(61, "task", "T04", "--status", "in-progress", "--run", r)
    w.at(62, "set", "requirements.total", 8, "--run", r)
    w.at(62, "set", "requirements.done", 3, "--run", r)
    w.at(62, "set", "requirements.dropped", 1, "--run", r)
    w.at(63, "set", "blind", json.dumps({"findings": [
        {"text": "Кнопку «Дашборд» не перевірено в застосунку", "drift": True},
        {"text": "Смуга показує поточну хвилю", "drift": False},
    ], "checked": 2}, ensure_ascii=False), "--run", r)

    # another session's run, waiting for the owner right now
    r = w.init(5, "waiting", "table-sort", "Сортування таблиці",
               "--mode", "full", "--size", "M", "--crew", "light", session=SESSIONS["waiting"])
    w.at(6, "stage", "context", "--status", "done", "--run", r)
    w.at(7, "stage", "interview", "--status", "skipped", "--note", "бриф повний", "--run", r)
    w.at(30, "stage", "design", "--status", "active", "--run", r)
    w.at(60, "stage", "design", "--status", "done", "--run", r)
    w.at(61, "stage", "clarify", "--status", "done", "--run", r)
    w.at(62, "stage", "contract", "--status", "done", "--run", r)
    w.at(63, "stage", "taskmap", "--status", "active", "--run", r)
    w.at(64, "task", "A1", "--title", "Порядок сортування", "--wave", 1, "--zone", "src/ui/table/", "--run", r)
    w.at(64, "task", "A2", "--title", "Кнопка сортування", "--wave", 1,
         "--zone", "src/ui/", "--run", r)
    w.at(64, "task", "A3", "--title", "Тест сортування", "--wave", 2,
         "--zone", "tests/ui/", "--run", r)
    w.at(70, "ask", "plan", "--note", "план у чаті — чекаю на «так»", "--run", r)

    # the newest run in the registry, a third session's: a /sup-diagnose run, whose stages
    # carry their own names and weights
    r = w.init(50, "other", "login-fix", "Виправлення входу", "--flow", "diagnose",
               session=SESSIONS["other"])
    w.at(72, "stage", "investigate", "--status", "active", "--run", r)


def write_server_files(mod) -> None:
    """serve.pid and whoami.json as `serve` writes them, with different ports so a test can
    tell which file the port came from; the whoami repo is a neutral path, not this PC's."""
    with mock.patch.object(mod, "REPO", Path("C:/fixture/project")), \
            mock.patch.object(mod, "now", return_value=stamp(-2 * 60)):
        mod._stamp_pid(SERVE_PORT, PID)
        mod._write_whoami(WHOAMI_PORT, PID)


NODE_STUBS = """
const window = globalThis;
const document = {
  title: "project",
  getElementById: () => ({ innerHTML: "" }),
  createElement: () => ({ remove() {} }),
  head: { appendChild() {} },
};
const location = { search: "?run=fixture", replace() {} };
globalThis.setInterval = () => 0;
"""

NODE_QUESTIONS = """
;(() => {
  const FIX = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
  Date.now = () => FIX.now;
  const load = text => { const w = {}; new Function("window", text)(w); return w.STATE; };
  const out = { labels: { STAGE_LABELS, STAGE_WEIGHT, TASK_LABELS, WAIT_LABELS }, runs: {} };
  for (const [id, text] of Object.entries(FIX.states)) {
    const state = load(text);
    // the same expressions render() evaluates, with the same arguments
    const nowMs = state.finishedAt ? ms(state.finishedAt) : Date.now();
    const W = waitSpans(state, nowMs);
    const startMs = ms(state.startedAt);
    const stages = state.stages ?? [];
    const tasks = state.tasks ?? [];
    const active = stages.find(s => s.status === "active");
    const doneCount = stages.filter(s => s.status === "done" || s.status === "skipped").length;
    const worked = startMs === null ? 0 : workedMs(startMs, nowMs, W);
    const waited = startMs === null ? 0 : Math.max(0, (nowMs - startMs) - worked);
    const row = {
      progress: progress(state),
      workedMs: worked,
      waitedMs: waited,
      runClock: dur(state.startedAt, state.finishedAt, nowMs, W) || "—",
      waitedClock: clock(waited),
      activeStage: active ? active.id : null,
      activeClock: active ? dur(active.startedAt, null, nowMs, W) : null,
      stagePosition: `${active ? doneCount + 1 : doneCount}/${stages.length}`,
      stageTimes: Object.fromEntries(stages.map(s => [s.id,
        s.status === "active" ? dur(s.startedAt, null, nowMs, W)
          : (s.finishedAt ? dur(s.startedAt, s.finishedAt, nowMs, W) : "")])),
      taskTimes: Object.fromEntries(tasks.map(t => [t.id,
        t.status === "pending" ? "" : dur(t.startedAt, t.finishedAt, nowMs, W)])),
      tasksDone: tasks.filter(t => t.status === "done").length,
      tasksTotal: tasks.length,
      coverage: coverage(state.requirements),
      isWaiting: isWaiting(state),
      waitClock: isWaiting(state) ? (dur(state.waiting.since, null, nowMs) || "—") : null,
    };
    // and render() really draws them: a drift between these expressions and the page fails here.
    // Only numbers and markup are looked for, so the page may be in any language.
    const html = render(state);
    const shown = [`${row.progress}<small>%</small>`, `<div class="value">${row.runClock}</div>`];
    if (active) shown.push(`<div class="value">${esc(stageLabel(active))}</div>`, ` ${stages.length} · ${row.activeClock}`);
    if (row.coverage) shown.push(`${row.coverage.pct}<small>%</small>`);
    if (row.waitedMs >= 1000 && !row.isWaiting) shown.push(`(${row.waitedClock})`);
    for (const t of Object.values(row.taskTimes)) if (t) shown.push(`<td class="num">${t}</td>`);
    for (const s of stages) if (!s.note && row.stageTimes[s.id]) shown.push(`<div class="t">${row.stageTimes[s.id]}</div>`);
    if (row.isWaiting) shown.push(`<span class="clock">${row.waitClock}</span>`);
    const missing = shown.filter(x => !html.includes(x));
    if (missing.length) throw new Error(`render() of ${id} does not show ${JSON.stringify(missing)}`);
    out.runs[id] = row;
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


def page_script() -> str:
    html = (DASH / "dashboard.html").read_text(encoding="utf-8")
    begin = html.index("<script>") + len("<script>")
    end = html.index("</script>", begin)
    return html[begin:end]


def ask_the_page(states: dict[str, str], now_ms: int) -> dict:
    node = shutil.which("node")
    if node is None:
        sys.exit("node is not on PATH - the expected numbers come from the page's own code")
    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "page.js"
        data = Path(tmp) / "states.json"
        js.write_text(NODE_STUBS + page_script() + NODE_QUESTIONS, encoding="utf-8")
        data.write_text(json.dumps({"now": now_ms, "states": states}, ensure_ascii=False), encoding="utf-8")
        out = subprocess.run([node, str(js), str(data)], capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        sys.exit(f"node rejected the page questions:\n{out.stdout}\n{out.stderr}")
    return json.loads(out.stdout)


def ts(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def main() -> None:
    mod = load_writer()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "run-dashboard"
        with mock.patch.object(mod, "BASE", base):
            os.environ.pop("RUN_DASHBOARD_ID", None)
            write_runs(mod)
            write_server_files(mod)
        files = {"registry.js": (base / "registry.js").read_text(encoding="utf-8"),
                 "serve.pid": (base / "serve.pid").read_text(encoding="utf-8"),
                 "whoami.json": (base / "whoami.json").read_text(encoding="utf-8")}
        for run_id in RUN_IDS.values():
            rel = f"runs/{run_id}/state.js"
            files[rel] = (base / rel).read_text(encoding="utf-8")

    now_ms = int((T0 + timedelta(minutes=NOW_MIN)).timestamp() * 1000)
    asked = {k: files[f"runs/{RUN_IDS[k]}/state.js"] for k in ("live", "waiting", "other", "finished")}
    page = ask_the_page({RUN_IDS[k]: v for k, v in asked.items()}, now_ms)

    body = [
        "// GENERATED by tests/make_fixtures.py - do not edit by hand; run that script instead.",
        "// FILES are production/run-dashboard files exactly as tools/run_dashboard/run_state.py",
        "// wrote them in a temp tree; PAGE is what tools/run_dashboard/dashboard.html computes",
        "// and draws for each run at NOW. Keys of FILES are relative to the dashboard folder.",
        "",
        f"export const NOW = {now_ms}",
        f"export const SESSIONS = {ts(SESSIONS)} as const",
        f"export const RUNS = {ts(RUN_IDS)} as const",
        f"export const PORTS = {ts({'servePid': SERVE_PORT, 'whoami': WHOAMI_PORT})} as const",
        f"export const FILES: Record<string, string> = {ts(files)}",
        f"export const PAGE_LABELS = {ts(page['labels'])}",
        "export type PageRun = {",
        "  progress: number; workedMs: number; waitedMs: number; runClock: string; waitedClock: string",
        "  activeStage: string | null; activeClock: string | null; stagePosition: string",
        "  stageTimes: Record<string, string>; taskTimes: Record<string, string>",
        "  tasksDone: number; tasksTotal: number",
        "  coverage: { pct: number; done: number; live: number } | null",
        "  isWaiting: boolean; waitClock: string | null",
        "}",
        f"export const PAGE: Record<string, PageRun> = {ts(page['runs'])}",
        "",
    ]
    OUT.write_text("\n".join(body), encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(REPO).as_posix()}: {len(files)} files, {len(page['runs'])} runs asked of the page")


if __name__ == "__main__":
    main()
