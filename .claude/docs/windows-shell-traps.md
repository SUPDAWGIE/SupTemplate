# Windows shell traps for agents

Traps that cost agent sessions retries on Windows with Git Bash and Windows PowerShell 5.1. Most
fail silently. On macOS and Linux they mostly do not occur. `validate-bash.sh` warns on or blocks
the ones marked (hook).

## Bash tool (Git Bash)

- **Long heredocs fail.** Bodies of a few KB, or with nested triple quotes and apostrophes, can end
  with `unexpected EOF while looking for matching`. Write the script to a file and run it.
- **Very long commands fail** (`ENAMETOOLONG`, `os error 206`). Put data in a file and pass the path.
- **Heredocs and `python -c` can lose backslashes.** `\\n` and `\\\\` arrive collapsed or as real
  newlines, with no error, so regex literals and generated code break. Write the script to a file
  (hook warns).
- **A bare batch name runs nothing.** Agent shells set `NoDefaultCurrentDirectoryInExePath=1`, so
  `cmd.exe //c "build.bat"` prints "not recognized" and exits 1, which a pipe or redirect reports as
  success. Use `.\build.bat` or an absolute path (hook blocks).
- **A multi-line `-c` script through a `.cmd` / `.bat` wrapper runs nothing** and exits 0: cmd stops
  reading at the first newline. Write a file or feed stdin (hook blocks).
- **`cmd //c` with a quoted full path can misbehave**, above all with spaces. Call the program
  directly, or use PowerShell.
- **MSYS rewrites arguments that start with `/`** into Windows paths (`/a/b` becomes
  `C:/Program Files/Git/a/b`). Prefix the command with `MSYS_NO_PATHCONV=1`.
- **`rg` may be a shell function**, so `timeout 60 rg ...` finds no `rg`, and with stderr hidden the
  empty result reads as "no matches". Use the search tool or the binary's full path.
- **`timeout` may resolve to Windows `TIMEOUT.EXE`** when a command is launched through a wrapper.
- **GNU `sed 's/\s/.../'` also eats the CR** of CRLF lines. Edit CRLF files with explicit line endings.
- **`pkill` and `ps` do not see native Windows processes**, so a "killed" run keeps going. Use
  `tasklist` and `Stop-Process -Id`.
- **Stopping a `tail -F` monitor can leave `tail.exe` holding the log.** Stop it by PID.

## Searching the checkout

- **Repo-wide `Glob` or `grep -rn` can time out** on a large tree. Narrow the path, or use `git grep`.
- **A brace glob can skip dot-directories.** Before retiring a file, check with
  `git grep -n <name> -- .claude .agents`.

## Windows PowerShell 5.1

- **Text piped to a native program gains a BOM and CRLF.** `$msg | git commit -F -` puts U+FEFF in
  the commit subject. Write the text to a file and pass the path (hook blocks the commit shape).
- **`Set-Content -Encoding utf8` writes a BOM**, which breaks JSON readers and some sources. Read
  with `encoding='utf-8-sig'`, or write the file from the Write tool or Python.
- **`>` and `*>` write UTF-16LE.** Use `Out-File -Encoding utf8`.
- **A JSON argument loses its inner quotes** on the way to a native program. Pass it in a file.
- **A typographic apostrophe or other non-ASCII in an inline string** can end the string early. Put
  such text in a file.
- **`$env:X = ''` deletes `X`**, so a script falls back to its default. Use an explicit value.
- **Variable names are case-insensitive**: `$t` and `$T` are one variable.
- **`\"` is not an escape** inside a double-quoted string. Use single quotes.
- **`$env:` inside `-Command "..."` is expanded by the outer shell.** Use a script file.
- **Native stderr with `$ErrorActionPreference = 'Stop'` and redirection ends the script.** Switch to
  `Continue` around the call, or capture output from Python `subprocess`.
- **The host's safety check can read `x:` in inline text as a drive** next to a delete command and
  block the whole call. Split the call.

## Python

- **The console may use a legacy code page**, so printing non-Latin text or emoji raises
  `UnicodeEncodeError`. Set `PYTHONUTF8=1` or run `python -X utf8`.
- **Do not run scratch scripts from `%TEMP%` itself.** A stray `enum.py` there shadows the standard
  library. Use a fresh folder or `python -I`.
- **`python3` may be the Microsoft Store stub**: it is found on PATH and cannot run. Test it with
  `python3 -c ""` before relying on it.
- **Child processes buffer stdout**, so a long run prints nothing until it exits. Use `python -u`.
- **`unittest` writes its summary to stderr**, ahead of buffered stdout, so `| tail` can lose the
  verdict. Keep the full log, then search for `^Ran|^OK|^FAILED`.

## Machine

- **Store-packaged (MSIX) apps redirect `%APPDATA%` writes** to a private folder that other tools do
  not see. Install per-user tools from a normal shell.
- **After an unplanned reboot, check recently written files for all-NUL content** before trusting them.
