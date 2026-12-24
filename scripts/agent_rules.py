"""List the canonical scoped rules to read before editing exact checkout files.

From the repo root: python scripts/agent_rules.py scripts/tests/test_something.py
Claude Code loads scoped rules by itself; other clients (and subagents briefed by hand) can ask
here. Reads only the rule files. Proposed outputs need not exist. Files whose name starts with
"_" (the rule template) are skipped.
"""
import argparse
from fnmatch import fnmatchcase
import json
from pathlib import Path, PureWindowsPath
import re


def find_root(start):
    """The nearest folder above this script that holds .claude; else the script folder's parent."""
    for folder in start.parents:
        if (folder / ".claude").is_dir():
            return folder
    return start.parents[1]


ROOT = find_root(Path(__file__).resolve())
RULES = ROOT / ".claude/rules"


def expand_braces(glob):
    """`a.{ts,js}` -> `a.ts`, `a.js`; nested groups expand from the inside."""
    group = re.search(r"\{([^{}]*)\}", glob)
    if not group:
        return [glob]
    head, tail = glob[:group.start()], glob[group.end():]
    return [out for choice in group.group(1).split(",") for out in expand_braces(head + choice + tail)]


def patterns(rule):
    """Read the two paths formats of the rule files, failing visibly on unfamiliar syntax."""
    text = rule.read_text(encoding="utf-8-sig")
    header, end, _ = text.partition("\n---")
    try:
        if not header.startswith("---\n") or not end:
            raise ValueError("missing frontmatter")
        fields = re.findall(r"^paths:[ \t]*(.*(?:\n[ \t]+.*)*)", header, re.M)
        if len(fields) != 1:
            raise ValueError("expected one paths field")
        field = fields[0].strip()
        if field.startswith("["):
            values = json.loads(field)
        else:
            values = [json.loads(line.strip().removeprefix("- ")) for line in field.splitlines()]
        if not values or not all(isinstance(v, str) and v for v in values):
            raise ValueError("expected a nonempty list of quoted relative globs")
        globs = [g for v in values for g in expand_braces(v)]
        if any(re.search(r"[!{}\\]", g) for g in globs):
            raise ValueError("expected a nonempty list of quoted relative globs")
        return [g.casefold().split("/") for g in globs]
    except ValueError as exc:
        raise ValueError(f"{rule.name}: read paths manually ({exc})") from exc


def matches(parts, glob):
    # fnmatch on a whole path would let scripts/*_check.py reach into subdirectories.
    if not glob:
        return not parts
    if glob[0] == "**":
        return any(matches(parts[i:], glob[1:]) for i in range(len(parts) + 1))
    return bool(parts) and fnmatchcase(parts[0], glob[0]) and matches(parts[1:], glob[1:])


def target_parts(name):
    path = PureWindowsPath(name)
    if not path.parts or path.anchor or ".." in path.parts or "*" in name or "?" in name:
        raise ValueError(f"expected an exact repo-relative file path, got {name!r}")
    return tuple(part.casefold() for part in path.parts)


def applicable(names):
    targets = [target_parts(name) for name in names]
    if not RULES.is_dir():
        raise ValueError(f"missing rules folder {RULES}")
    result = []
    for rule in sorted(RULES.glob("*.md")):
        if rule.name.startswith("_"):
            continue
        globs = patterns(rule)
        if any(matches(t, g) for t in targets for g in globs):
            result.append(rule.relative_to(ROOT).as_posix())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", help="exact repo-relative output paths")
    parser.add_argument("--targets-file", type=Path, help="JSON list of repo-relative file paths")
    args = parser.parse_args()
    if bool(args.files) == bool(args.targets_file):
        parser.error("supply paths or --targets-file")
    try:
        names = args.files
        if args.targets_file:
            names = json.loads(args.targets_file.read_text(encoding="utf-8-sig"))
            if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
                raise ValueError("expected a nonempty JSON array of file paths")
        for rule in applicable(names):
            print(rule)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
