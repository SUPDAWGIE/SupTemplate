"""validate-bash.sh: advisory warnings and the three blocked shell shapes.

The hook uses jq when the machine has it; NoJq runs the decoding-sensitive cases with jq hidden
from the hook, so the awk fallback is covered too.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / ".claude" / "hooks" / "validate-bash.sh"
WARNING = "Python heredoc body contains a backslash escape"
# A `command` function that denies jq; the hook is then sourced into the same shell.
DENY_JQ = 'command() { [ "$2" = jq ] && return 1; builtin command "$@"; }; '


def _bash():
    for cand in (r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")):
        if cand and "system32" not in cand.lower() and Path(cand).exists():
            return cand
    return None


@unittest.skipUnless(_bash(), "no bash")
class Hook(unittest.TestCase):
    hide_jq = False

    def run_hook(self, command, tool="Bash"):
        payload = json.dumps({"tool_name": tool, "tool_input": {"command": command}})
        argv = [_bash(), HOOK.as_posix()]
        if self.hide_jq:
            argv = [_bash(), "-c", DENY_JQ + f'source "{HOOK.as_posix()}"']
        return subprocess.run(argv, input=payload, capture_output=True, text=True,
                              timeout=60, cwd=REPO)


class PythonHeredocWarning(Hook):
    def test_quoted_heredoc_with_newline_escape_warns_and_never_blocks(self):
        proc = self.run_hook("python - <<'EOF'\nprint('a\\nb')\nEOF")
        self.assertEqual(proc.returncode, 0)
        self.assertIn(WARNING, proc.stderr)
        self.assertIn("Write the script to a file", proc.stderr)

    def test_unquoted_and_dash_heredoc_variants_warn(self):
        for cmd in ("python3 - <<EOF\nx = 'C:\\\\tmp'\nEOF",
                    "python.exe - <<-'PY'\n\tprint(1)\n\tprint('\\t')\nPY",
                    "cd x && python - <<'EOF'\nprint('\\x41')\nEOF"):
            with self.subTest(cmd=cmd):
                proc = self.run_hook(cmd)
                self.assertEqual(proc.returncode, 0)
                self.assertIn(WARNING, proc.stderr)

    def test_warning_reaches_the_model_as_additional_context(self):
        # stderr on exit 0 is shown only to the human; the model reads hookSpecificOutput.
        proc = self.run_hook("python - <<'EOF'\nprint('a\\nb')\nEOF")
        out = json.loads(proc.stdout.strip().splitlines()[-1])["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertIn(WARNING, out["additionalContext"])
        # the escaping round-trips: the JSON text equals what stderr printed
        for line in out["additionalContext"].split("\n")[1:]:
            self.assertIn(line, proc.stderr)
        self.assertIn("(\\n, \\t, \\\\, \\x...)", out["additionalContext"])

    def test_heredoc_without_backslash_is_silent(self):
        proc = self.run_hook("python - <<'EOF'\nprint('a')\nEOF")
        self.assertEqual((proc.returncode, proc.stderr.strip(), proc.stdout.strip()), (0, "", ""))

    def test_non_python_heredoc_with_backslash_is_silent(self):
        for cmd in ("cat <<'EOF'\nline\\n\nEOF",
                    "git commit -F - <<'EOF'\nfix: use python \\n handling\nEOF"):
            with self.subTest(cmd=cmd):
                proc = self.run_hook(cmd)
                self.assertEqual(proc.returncode, 0)
                self.assertNotIn(WARNING, proc.stderr)

    def test_here_string_and_file_run_are_silent(self):
        for cmd in ("python - <<< 'print(\"a\\nb\")'", "python scripts/tool.py --x 'a\\nb'"):
            with self.subTest(cmd=cmd):
                proc = self.run_hook(cmd)
                self.assertEqual(proc.returncode, 0)
                self.assertNotIn(WARNING, proc.stderr)


class GitWarnings(Hook):
    def test_a_force_push_warns_on_both_channels(self):
        proc = self.run_hook('git push --force origin "main"')
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Force-push detected", proc.stderr)
        context = json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Force-push detected", context)

    def test_an_unrelated_command_is_silent(self):
        proc = self.run_hook('echo "hello"')
        self.assertEqual((proc.returncode, proc.stderr, proc.stdout), (0, "", ""))


class PowerShellCommitMessageBom(Hook):
    """PowerShell 5.1 pipes a here-string to git with a BOM and CRLF. Only that shape blocks."""

    def test_a_message_piped_from_powershell_is_blocked(self):
        for cmd in ("@'\nfeat: x\n'@ | git commit -F - -- a.txt",
                    "$m | git commit --file=- -- a.txt",
                    "$m | git commit --file - -- a.txt"):
            with self.subTest(cmd=cmd):
                proc = self.run_hook(cmd, "PowerShell")
                self.assertEqual(proc.returncode, 2)
                self.assertIn("BOM", proc.stderr)

    def test_a_file_message_and_the_bash_heredoc_pass(self):
        for tool, cmd in (("PowerShell", "git commit -F C:/tmp/msg.txt -- a.txt"),
                          ("PowerShell", "git commit -m 'feat: x' -- a.txt"),
                          ("Bash", "git commit -F - -- a.txt <<'EOF'\nfeat: x\nEOF")):
            with self.subTest(tool=tool, cmd=cmd):
                self.assertEqual(self.run_hook(cmd, tool).returncode, 0)


class CmdBareBatchName(Hook):
    def test_a_bare_batch_name_is_blocked(self):
        for cmd in ('cmd.exe //c "Build.bat"', "cmd //c Build.bat > build.log 2>&1",
                    'cd x && cmd.exe //c "run_tests.bat --fast"', "CMD.EXE //C build_app.cmd"):
            with self.subTest(cmd=cmd):
                proc = self.run_hook(cmd)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertIn("bare .bat/.cmd name", proc.stderr)

    def test_a_path_with_a_separator_passes(self):
        for cmd in ('cmd.exe //c "C:\\Work\\App\\Build.bat"',
                    'cmd.exe //c ".\\Build.bat"', 'cmd.exe //c "scripts\\run_tests.bat UI"',
                    "echo cmd //c is a trap", "python scripts/build.py --bat Build.bat",
                    "git commit -F - <<'EOF'\ndocs: never run\ncmd //c Build.bat\nEOF"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.run_hook(cmd).returncode, 0)


class MultiLineDashCThroughCmdWrapper(Hook):
    def test_a_multi_line_dash_c_is_blocked(self):
        for cmd in ('scripts/venv-python.cmd -c "import sys\nprint(1)"',
                    "scripts/venv-python.cmd -c 'import sys\nprint(1)'",
                    'cd x && tools/run.bat -X utf8 -c "a = 1\nprint(a)"'):
            with self.subTest(cmd=cmd):
                proc = self.run_hook(cmd)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertIn("multi-line -c", proc.stderr)

    def test_one_line_file_and_stdin_forms_pass(self):
        for cmd in ('scripts/venv-python.cmd -c "import sys; print(1)"',
                    "scripts/venv-python.cmd scripts/tool.py --x 1",
                    "scripts/venv-python.cmd - <<'EOF'\nimport sys\nprint(1)\nEOF",
                    'python -c "import sys\nprint(1)"'):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.run_hook(cmd).returncode, 0)


class NoJq(Hook):
    hide_jq = True

    def test_control_the_shim_hides_jq(self):
        proc = subprocess.run([_bash(), "-c", DENY_JQ + "command -v jq || echo hidden"],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.stdout.strip(), "hidden")

    def test_newlines_quotes_and_backslashes_are_decoded(self):
        proc = self.run_hook('scripts/venv-python.cmd -c "import sys\nprint(1)"')
        self.assertEqual(proc.returncode, 2, proc.stderr)
        proc = self.run_hook('cmd.exe //c "Build.bat"')
        self.assertEqual(proc.returncode, 2, proc.stderr)
        proc = self.run_hook('cmd.exe //c ".\\Build.bat"')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self.run_hook("python - <<'EOF'\nprint('a\\nb')\nEOF")
        self.assertIn(WARNING, proc.stderr)
        json.loads(proc.stdout)
        proc = self.run_hook("python - <<'EOF'\nprint(\"a\")\nEOF")
        self.assertEqual((proc.returncode, proc.stderr), (0, ""))
        proc = self.run_hook("$m | git commit -F -", "PowerShell")
        self.assertEqual(proc.returncode, 2, proc.stderr)


if __name__ == "__main__":
    unittest.main()
