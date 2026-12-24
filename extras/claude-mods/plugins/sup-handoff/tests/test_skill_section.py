"""The contract between the sup-handoff mod and the /sup-handoff skill text.

The mod runs the skill with a marker path and relies on the reference "When the sup-handoff mod runs
you" for what the handoff turn does: the marker, what the handoff lists, the new session, and that
the turn never ends on a plain question (the mod cancels a handoff turn that ends without the marker).

The reference ships beside the mod as skill-section/claude-mod.md and is installed into the project
as .claude/skills/sup-handoff/references/claude-mod.md. Every contract test reads the shipped text,
and the installed copy too when there is one, so a project may adapt its copy as long as it still
says what the mod needs. The mods' folder decides what else must hold:

  <root>/extras/claude-mods/   the template's opt-in copy: nothing has to be installed
  <root>/<tools>/claude-mods/  a project: the installed copy and SKILL.md's pointer must be there

Run:  python -m unittest discover -s <claude-mods>/plugins/sup-handoff/tests -p "test_*.py"
"""
from __future__ import annotations

import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
PLUGIN = HERE.parents[1]
MODS = HERE.parents[3]
ROOT = HERE.parents[5]
SHIPPED = PLUGIN / "skill-section" / "claude-mod.md"
SKILL_DIR = ROOT / ".claude" / "skills" / "sup-handoff"
SKILL = SKILL_DIR / "SKILL.md"
INSTALLED = SKILL_DIR / "references" / "claude-mod.md"
IS_PROJECT = MODS.parent.name.lower() != "extras"
HEADING = "# When the sup-handoff mod runs you"
STATE = "production/session-state/handoff"
START = "Start the new session** with `mcp__ccd_session__start_session`"


def flat(text: str) -> str:
    return " ".join(text.split())


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class Contract(unittest.TestCase):
    """Runs each check on the shipped reference and on the installed copy when there is one."""

    def each(self, check) -> None:
        for path in (SHIPPED, INSTALLED):
            if path is INSTALLED and not path.exists():
                continue
            with self.subTest(file=str(path)):
                check(flat(read(path)))

    def says(self, *words: str) -> None:
        def check(section: str) -> None:
            for one in words:
                self.assertIn(one, section)
        self.each(check)

    def never_says(self, *words: str) -> None:
        def check(section: str) -> None:
            for one in words:
                self.assertNotIn(one, section)
        self.each(check)


class Installation(unittest.TestCase):
    def test_the_shipped_reference_is_the_section_the_mod_names(self) -> None:
        self.assertTrue(read(SHIPPED).startswith(HEADING + "\n"))

    @unittest.skipUnless(IS_PROJECT, "the template's opt-in copy: nothing is installed yet")
    def test_a_project_has_the_reference_beside_its_skill(self) -> None:
        self.assertTrue(INSTALLED.is_file(), f"copy {SHIPPED} to {INSTALLED}")

    @unittest.skipUnless(IS_PROJECT or SKILL.is_file(), "no sup-handoff skill beside this copy")
    def test_the_skill_sends_a_marker_path_to_the_reference(self) -> None:
        text = flat(read(SKILL))
        self.assertIn("marker path from the `sup-handoff` mod", text, f"{SKILL} does not name the marker path")
        self.assertIn("references/claude-mod.md", text, f"{SKILL} does not point to the reference")

    @unittest.skipUnless(IS_PROJECT or SKILL.is_file(), "no sup-handoff skill beside this copy")
    def test_the_status_block_stays_the_spine(self) -> None:
        self.assertIn("STATUS block is the spine of the handoff", flat(read(SKILL)))


class MarkerContract(Contract):
    def test_names_the_marker_and_what_goes_into_it(self) -> None:
        self.says(f"{STATE}/<session-id>.path", "alone on one line", "not a topic label")

    def test_the_session_is_left_to_the_mod(self) -> None:
        self.says("Do not clear or end the session yourself")


class HandoffContents(Contract):
    def test_lists_uncommitted_files_and_running_work(self) -> None:
        self.says("git status --short", "subagent", "background job", "still running")

    def test_lists_the_run_this_session_updates(self) -> None:
        self.says("run-dashboard run ID", "tools/run_dashboard/run_state.py")


class NoPlainQuestion(Contract):
    def test_an_unresolved_slug_comes_from_the_active_task_record(self) -> None:
        self.says("production/session-state/active.md", "AskUserQuestion")

    def test_the_turn_never_ends_on_a_plain_question(self) -> None:
        self.says("Never end the turn on a plain question")


class SwitchWindow(Contract):
    def test_names_the_refused_switches_and_the_way_out(self) -> None:
        self.says("/resume", "/branch", "/teleport", "/sup-handoff-now cancel")
        self.never_says("/handoff-now")

    def test_names_the_window_that_remains(self) -> None:
        # The rewind menu and the owner's own /clear stay open: the section must name both and the
        # way back, not claim that none is known.
        self.says("rewind", "own `/clear`", "its id for `/resume`")
        self.never_says("none is known")


class SessionTarget(Contract):
    """The `.session.path` marker: the handoff turn continues the work in a new session."""

    def test_names_the_session_marker(self) -> None:
        self.says(f"{STATE}/<session-id>.session.path")

    def test_writes_the_session_chain(self) -> None:
        self.says("Session chain", "mcp__ccd_session_mgmt__get_session", '"self"')

    def test_starts_the_new_session_as_the_owner_chose(self) -> None:
        self.says(START, 'initiation "user_asked"', 'context "fresh"', "use_worktree false", "background",
                  "80 characters")

    def test_the_prompt_uses_no_shell_variable(self) -> None:
        # A variable written for one shell reads as an empty string in another.
        self.never_says("$CLAUDE_CODE_SESSION_ID", "$env:")
        self.says("continue the work")

    def test_the_old_session_goes_quiet_after_the_start(self) -> None:
        self.says("Роботу продовжено в сесії", "does not resume the work", "writes no files")

    def test_a_cancel_file_stops_the_start(self) -> None:
        self.says(f"{STATE}/<session-id>.cancel", "new-session: none (cancelled)")
        self.each(lambda section: self.assertLess(section.index("<session-id>.cancel"), section.index(START)))

    def test_the_reason_for_user_asked_is_the_owners_own_act(self) -> None:
        self.never_says("the owner chose this through the mod's setting")
        self.says("«Передати»", "/sup-handoff-auto", "never on a manual `/sup-handoff`")

    def test_the_new_session_learns_about_work_still_running(self) -> None:
        self.says("Still running in the previous session", "No message about it will come here")

    def test_the_quiet_session_resumes_on_the_owners_word(self) -> None:
        self.says("«продовжуй»", "local_")

    def test_a_blank_note_adds_no_line(self) -> None:
        self.says("exists and is not blank")

    def test_the_prompt_carries_the_run_and_the_note(self) -> None:
        self.says("python tools/run_dashboard/run_state.py adopt --run", f"{STATE}/<session-id>.note.txt",
                  "The owner's note, sent with /sup-handoff-now:")

    def test_the_prompt_says_where_the_earlier_sessions_are(self) -> None:
        self.says("mcp__ccd_session_mgmt__list_events", ".jsonl")

    def test_the_marker_is_last_with_the_new_session_line(self) -> None:
        self.says("new-session: <", "new-session: none (")
        self.each(lambda section: self.assertLess(section.index("mcp__ccd_session__start_session"),
                                                  section.rindex("new-session: <")))


if __name__ == "__main__":
    unittest.main()
