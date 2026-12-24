"""Check the shape of the project skills against .claude/docs/skill-authoring.md.

Usage:
  python scripts/skill_shape_check.py                  # exit 1 on an error; warnings are printed
  python scripts/skill_shape_check.py --json           # machine-readable result
  python scripts/skill_shape_check.py --root <dir>     # a skills folder other than .claude/skills

Read-only over .claude/skills/*/ and .claude/skills/optional/*/ (a folder is a skill when it holds a
SKILL.md; folders whose name starts with "_", such as _template, are skipped). A reference is any
other .md file inside a skill folder.

Errors (exit 1):
  no-contents           a reference over 100 lines with no contents list in its first 40 lines
                        (Claude may preview only the first ~100 lines of a referenced file)
  skill-too-long        a SKILL.md over 500 lines (SKILL.md itself needs no contents list)
  description-too-long  a description over 1,536 characters (the skill listing cuts it there)
Warnings (printed, exit 0):
  description-long      a description over 500 characters (the listing shares about 1 % of the
                        context window and drops the least-used skills' descriptions first)
  unlinked-reference    SKILL.md never names the file, directly or through another reference
  nested-reference      the file is reachable only through another reference; references stay one
                        level deep from SKILL.md
  no-description        no description in the SKILL.md frontmatter, so the length rules measured nothing

A contents list is a heading or label named Contents, Table of Contents or TOC, or three lines with
in-page links ([x](#x)), within the first 40 lines.

A file is named by its path relative to the skill folder, as a link target or as plain text
(`references/a.md`, `[A](./references/a.md#part)`, `.claude/skills/<skill>/references/a.md`). Inside a
reference, links also resolve from that file's own folder. A path with a placeholder
(`briefs/<npc>.md`, `briefs/*.md`, `briefs/{id}.md`) names every match inside that one folder.
"""
from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, NamedTuple, Optional, Set, Tuple
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / ".claude" / "skills"

MAX_SKILL_LINES = 500
CONTENTS_OVER_LINES = 100
CONTENTS_WITHIN_LINES = 40
DESCRIPTION_ERROR_CHARS = 1536
DESCRIPTION_WARN_CHARS = 500
MIN_ANCHOR_LINKS = 3


class Finding(NamedTuple):
    severity: str  # "error" or "warning"
    code: str
    path: str      # relative to the skills folder, posix
    why: str


@dataclass
class Report:
    skills: int = 0
    references: int = 0
    findings: List[Finding] = field(default_factory=list)

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == "warning"]


# --- reading --------------------------------------------------------------------------------------

def split_lines(text: str) -> List[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


# --- frontmatter ----------------------------------------------------------------------------------

_KEY = re.compile(r"^([A-Za-z_][\w-]*):(?:[ \t]+(.*))?$")
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "a": "\a", "b": "\b", "e": "\x1b", "f": "\f",
            "v": "\v", "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029",
            '"': '"', "/": "/", "\\": "\\", " ": " "}
_DOUBLE_TOKEN = re.compile(
    r"\\(?:\n[ \t]*|x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|.)|[ \t]*\n(?:[ \t]*\n)*[ \t]*", re.S)
_SINGLE_TOKEN = re.compile(r"''|[ \t]*\n(?:[ \t]*\n)*[ \t]*")


def _fold(run: str) -> str:
    breaks = run.count("\n")
    return " " if breaks == 1 else "\n" * (breaks - 1)


def _double_quoted(body: str) -> str:
    end = 1
    while end < len(body) and body[end] != '"':
        end += 2 if body[end] == "\\" else 1
    inner = body[1:end]

    def decode(m: "re.Match[str]") -> str:
        s = m.group(0)
        if s[0] != "\\":
            return _fold(s)
        c = s[1]
        if c == "\n":
            return ""
        if c in "xuU" and len(s) > 2:
            try:
                return chr(int(s[2:], 16))
            except (ValueError, OverflowError):
                return s
        return _ESCAPES.get(c, s)  # an escape YAML does not define stays as written

    return _DOUBLE_TOKEN.sub(decode, inner)


def _single_quoted(body: str) -> str:
    end = 1
    while end < len(body):
        if body[end] == "'":
            if body[end + 1:end + 2] != "'":
                break
            end += 1
        end += 1
    inner = body[1:end]
    return _SINGLE_TOKEN.sub(lambda m: "'" if m.group(0) == "''" else _fold(m.group(0)), inner)


def _block_scalar(header: str, rest: List[str]) -> str:
    indent = min((len(l) - len(l.lstrip(" ")) for l in rest if l.strip()), default=0)
    lines = [l[indent:].rstrip() if l.strip() else "" for l in rest]
    if header[0] == "|":
        return "\n".join(lines).strip()
    paragraphs: List[List[str]] = [[]]
    for line in lines:
        if line:
            paragraphs[-1].append(line)
        elif paragraphs[-1]:
            paragraphs.append([])
    return "\n".join(" ".join(p) for p in paragraphs if p).strip()


def _scalar(first: str, rest: List[str]) -> str:
    first = first.strip()
    if first[:1] in ("|", ">"):
        return _block_scalar(first, rest)
    body = "\n".join([first] + rest).strip()
    if body.startswith('"'):
        return _double_quoted(body)
    if body.startswith("'"):
        return _single_quoted(body)
    return " ".join(part.strip() for part in [first] + rest if part.strip())


def parse_frontmatter(text: str) -> Dict[str, str]:
    """Top-level keys of a leading `---` block as plain strings; {} without a closed block.

    A small reader for what skill frontmatter holds (plain, quoted and block scalars, values that
    continue on indented lines). A plain value may contain a colon: the skill loader accepts it where
    strict YAML does not, and the length rule must measure what the loader reads.
    """
    lines = split_lines(text.lstrip("\ufeff"))
    if not lines or lines[0].rstrip() != "---":
        return {}
    block: List[str] = []
    for line in lines[1:]:
        if line.rstrip() in ("---", "..."):
            break
        block.append(line)
    else:
        return {}
    fields: Dict[str, List[str]] = {}
    key: Optional[str] = None
    for line in block:
        m = _KEY.match(line)
        if m:
            key = m.group(1)
            fields[key] = [m.group(2) or ""]
        elif key is not None:
            fields[key].append(line)
    return {k: _scalar(v[0], v[1:]) for k, v in fields.items()}


# --- contents list --------------------------------------------------------------------------------

_ANCHOR_LINK = re.compile(r"\]\(#[^)\s]+\)")


def _is_contents_label(line: str) -> bool:
    label = re.sub(r"^#{1,6}\s+", "", line.strip())
    label = re.sub(r"[*_]{2}", "", label).rstrip(":#").strip().lower()
    return label in ("contents", "table of contents", "toc")


def has_contents_list(lines: List[str]) -> bool:
    head = lines[:CONTENTS_WITHIN_LINES]
    if any(_is_contents_label(l) for l in head):
        return True
    return sum(1 for l in head if _ANCHOR_LINK.search(l)) >= MIN_ANCHOR_LINKS


# --- which files a text names ---------------------------------------------------------------------

_LINK = re.compile(r"\]\(\s*(?:<([^>\n]+)>|([^)\s]+))")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_PLACEHOLDER_PATH = re.compile(r"[\w./\-]*/[\w./\-<>{}*]*\.md")
_PLACEHOLDER = re.compile(r"(<[^<>\s]+>|\{[^{}\s]+\}|\*+)")


def _linked_paths(text: str, src_dir: str) -> Set[str]:
    """Skill-relative paths that the markdown links in `text` point at."""
    out: Set[str] = set()
    for m in _LINK.finditer(text):
        target = unquote((m.group(1) or m.group(2)).split("#", 1)[0].split("?", 1)[0])
        if not target or _SCHEME.match(target):
            continue
        for base in {src_dir, ""}:
            joined = posixpath.normpath(posixpath.join(base, target))
            if not joined.startswith(".."):
                out.add(joined)
    return out


def _placeholder_patterns(text: str) -> List["re.Pattern[str]"]:
    out = []
    for token in _PLACEHOLDER_PATH.findall(text):
        parts = _PLACEHOLDER.split(token)
        if len(parts) > 1:
            out.append(re.compile("".join("[^/]*" if _PLACEHOLDER.fullmatch(p) else re.escape(p)
                                          for p in parts)))
    return out


def _mentions(text: str, name: str) -> bool:
    return re.search(r"(?<![\w.\-])" + re.escape(name) + r"(?!\w)", text) is not None


def named_files(text: str, src_rel: str, skill: str, rels: Iterable[str]) -> Set[str]:
    """The files in `rels` (skill-relative paths) that `text`, written in `src_rel`, names."""
    text = text.replace("\\", "/")
    src_dir = posixpath.dirname(src_rel)
    linked = _linked_paths(text, src_dir)
    patterns = _placeholder_patterns(text)
    out: Set[str] = set()
    for rel in rels:
        if rel == src_rel:
            continue
        spellings = [rel]
        if src_dir and rel.startswith(src_dir + "/"):
            spellings.append(rel[len(src_dir) + 1:])
        full = (rel, f".claude/skills/{skill}/{rel}")
        if (rel in linked or any(_mentions(text, s) for s in spellings)
                or any(p.fullmatch(c) for p in patterns for c in full)):
            out.add(rel)
    return out


def reference_depths(skill_text: str, refs: Dict[str, str], skill: str) -> Tuple[Dict[str, int], Dict[str, str]]:
    """Distance of each reference from SKILL.md (1 = named there) and the file each was reached by."""
    rels = sorted(refs)
    edges = {rel: named_files(text, rel, skill, rels) for rel, text in refs.items()}
    first = sorted(named_files(skill_text, "SKILL.md", skill, rels))
    depth = {rel: 1 for rel in first}
    via: Dict[str, str] = {}
    queue = deque(first)
    while queue:
        cur = queue.popleft()
        for nxt in sorted(edges[cur]):
            if nxt not in depth:
                depth[nxt] = depth[cur] + 1
                via[nxt] = cur
                queue.append(nxt)
    return depth, via


# --- the rules ------------------------------------------------------------------------------------

def _check_skill_md(name: str, text: str) -> List[Finding]:
    path = f"{name}/SKILL.md"
    out: List[Finding] = []
    lines = len(split_lines(text))
    if lines > MAX_SKILL_LINES:
        out.append(Finding("error", "skill-too-long", path,
                           f"{lines} lines (limit {MAX_SKILL_LINES}); move rarely needed parts to a reference"))
    description = parse_frontmatter(text).get("description", "")
    size = len(description)
    if not description:
        out.append(Finding("warning", "no-description", path,
                           "no description in the frontmatter; the length rules had nothing to measure"))
    elif size > DESCRIPTION_ERROR_CHARS:
        out.append(Finding("error", "description-too-long", path,
                           f"description is {size} characters; the skill listing cuts it at "
                           f"{DESCRIPTION_ERROR_CHARS}"))
    elif size > DESCRIPTION_WARN_CHARS:
        out.append(Finding("warning", "description-long", path,
                           f"description is {size} characters (aim for {DESCRIPTION_WARN_CHARS} or fewer; "
                           "the listing shares about 1 % of the context window)"))
    return out


def _check_contents(name: str, rel: str, text: str) -> List[Finding]:
    lines = split_lines(text)
    if len(lines) > CONTENTS_OVER_LINES and not has_contents_list(lines):
        return [Finding("error", "no-contents", f"{name}/{rel}",
                        f"{len(lines)} lines and no contents list in the first {CONTENTS_WITHIN_LINES}; "
                        "add `## Contents` with links to its `##` headings under the title")]
    return []


def _check_links(name: str, skill_text: str, refs: Dict[str, str]) -> List[Finding]:
    depth, via = reference_depths(skill_text, refs, name)
    out: List[Finding] = []
    for rel in sorted(refs):
        if rel not in depth:
            out.append(Finding("warning", "unlinked-reference", f"{name}/{rel}",
                               "SKILL.md never names it, so Claude is never pointed at it; "
                               "link it from SKILL.md by its path"))
        elif depth[rel] > 1:
            chain = [rel]
            while chain[-1] in via:
                chain.append(via[chain[-1]])
            out.append(Finding("warning", "nested-reference", f"{name}/{rel}",
                               "reachable only through " + " -> ".join(["SKILL.md"] + chain[::-1][:-1])
                               + "; link it from SKILL.md so references stay one level deep"))
    return out


def check_skill(skill_dir: Path, name: str) -> Tuple[List[Finding], int]:
    """Findings for one skill folder (`name`: its path under the skills folder) and the number of
    reference files it holds."""
    skill_md = skill_dir / "SKILL.md"
    skill_text = read_text(skill_md)
    refs: Dict[str, str] = {}
    for path in sorted(skill_dir.rglob("*.md")):
        if path.is_file() and path != skill_md:
            refs[path.relative_to(skill_dir).as_posix()] = read_text(path)
    findings = _check_skill_md(name, skill_text)
    for rel, text in refs.items():
        findings += _check_contents(name, rel, text)
    findings += _check_links(name, skill_text, refs)
    return findings, len(refs)


def skill_dirs(root: Path) -> List[Path]:
    """Skill folders directly under `root` and under `root`/optional."""
    out: List[Path] = []
    for folder in (Path(root), Path(root) / "optional"):
        if folder.is_dir():
            out += [p for p in folder.iterdir()
                    if p.is_dir() and not p.name.startswith("_") and (p / "SKILL.md").is_file()]
    return sorted(out)


def check_skills(root: Path) -> Report:
    """Check every skill folder under `root`."""
    report = Report()
    for skill_dir in skill_dirs(root):
        findings, references = check_skill(skill_dir, skill_dir.relative_to(root).as_posix())
        report.skills += 1
        report.references += references
        report.findings += findings
    report.findings.sort(key=lambda f: (f.severity != "error", f.path, f.code))
    return report


# --- command line ---------------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Check skill folders against .claude/docs/skill-authoring.md")
    ap.add_argument("--root", type=Path, default=SKILLS_ROOT, help="skills folder (default .claude/skills)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"skills folder not found: {args.root}", file=sys.stderr)
        return 2
    report = check_skills(args.root)
    if args.json:
        print(json.dumps({"skills": report.skills, "references": report.references,
                          "errors": [f._asdict() for f in report.errors],
                          "warnings": [f._asdict() for f in report.warnings]}, indent=1))
    else:
        for f in report.findings:
            print(f"{'ERROR' if f.severity == 'error' else 'WARN'} {f.code}: {f.path} - {f.why}")
        print(f"skill shape: {report.skills} skill(s), {report.references} reference file(s), "
              f"{len(report.errors)} error(s), {len(report.warnings)} warning(s). "
              "Rules: .claude/docs/skill-authoring.md")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
