#!/usr/bin/env python3
"""
Corpus walk + section chunker for Ask-Your-Vault.

A chunk is a heading section (`##`/`###`...). The nav preamble before the first heading (breadcrumb,
source links) is dropped as noise. A section over the token cap is split, and each split sub-chunk
PREPENDS its heading path + page title so a mid-section chunk keeps context. Token counting uses the
injected `count_tokens` (the real e5 tokenizer at build time) so the 512 cap is measured against
actual model tokens, not a word proxy. BOM is preserved (read utf-8-sig; source pages are never
written).

LANGUAGE SEAM. `lang` is a constant "en" on every chunk. It is carried through the store and honored
by search()'s `--lang` filter, so a multilingual vault has a place to put a real value — but nothing
detects it, on purpose. For a vault whose pages are in several languages, the cheaper and
better-measured approach is AGENT-SIDE QUERY TRANSLATION rather than per-chunk language tagging:
e5 retrieves cross-lingually poorly, so the skill translates the question into the language of the
content likely to answer it, searches with that (optionally merging results from both), and answers
in the user's language. See extras/ask-vault.md.
"""

import hashlib
import re
from pathlib import Path
from typing import Callable, Dict, List

from params import Chunk, note

FM_RE = re.compile(r"\A﻿?---\s*\n.*?\n---\s*\n(.*)\Z", re.DOTALL)
FM_BLOCK_RE = re.compile(r"\A﻿?---\s*\n(.*?)\n---\s*\n", re.DOTALL)
H1_RE = re.compile(r"^#\s+(.+?)\s*#*\s*$", re.MULTILINE)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
# lines that are page furniture, not prose: source blockquote, HTML comment, table row/rule, hrule
NAV_LINE_RE = re.compile(r"^\s*(>|<!--|\||-{3,}\s*$|\*{3,}\s*$|!\[)")
# leading labels that mark a line as page furniture rather than the page's thesis
META_LABEL_RE = re.compile(r"^\s*\**(source|navigation|nav|see also|related|aliases|status|updated"
                           r"|created|parent|up|back)\b\s*\**\s*:", re.IGNORECASE)
# bracketed media timecodes [m:ss] / [h:mm:ss] and bare table timecodes mm:ss / h:mm:ss. Harmless on
# a vault with no transcript pages; carried so a citation into one can be anchored in time.
TIMECODE_RE = re.compile(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]|(?<!\d)(\d{1,2}:\d{2}(?::\d{2})?)(?!\d)")


def _sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def iter_source_files(root: Path, params: dict) -> List[Path]:
    excl_names = set(params["exclude_names"])
    excl_pats = params["exclude_glob_patterns"]
    excl_parts = set(params.get("exclude_path_parts", []))
    excl_prefixes = tuple(params.get("exclude_path_prefixes", []))
    seen: Dict[str, Path] = {}
    for pattern in params["include_globs"]:
        for p in root.glob(pattern):
            if not p.is_file():
                continue
            if p.name in excl_names:
                continue
            if any(p.match(gp) for gp in excl_pats):
                continue
            rel = p.relative_to(root).as_posix()
            if excl_prefixes and rel.startswith(excl_prefixes):
                continue
            if excl_parts & set(p.relative_to(root).parts):   # e.g. any _archive/ segment
                continue
            seen[p.resolve().as_posix()] = p
    return sorted(seen.values(), key=lambda x: x.as_posix())


def _strip_frontmatter(text: str) -> str:
    m = FM_RE.match(text)
    return m.group(1) if m else text


def _parse_frontmatter(text: str) -> Dict[str, str]:
    """Top-level `key: value` pairs from the YAML frontmatter, as raw strings.

    Deliberately NOT a YAML parser: the frontmatter convention this template documents is flat
    (`type`, `status`, `title`, `tags`), and only `title`/`tags` are consumed here. Nested/indented
    keys are skipped rather than half-parsed. Avoids a PyYAML dependency for two fields.
    """
    m = FM_BLOCK_RE.match(text)
    if not m:
        return {}
    out: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or line[:1].isspace():
            continue
        key, sep, val = line.partition(":")
        if sep and key.strip():
            out[key.strip().lower()] = val.strip()
    return out


def _fm_list(raw: str) -> List[str]:
    """`tags: [alpha, beta]` or `tags: alpha, beta` -> ["alpha", "beta"]."""
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    return [t for t in (x.strip().strip("\"'") for x in raw.split(",")) if t]


def _lead_paragraph(body: str, max_chars: int) -> str:
    """The page's opening PROSE — what the page says it is — from above the first `##` section.

    The lead is not reliably the first paragraph: vaults put backlink furniture under the H1
    (`Source: ...`, `Navigation: [[_index]] | ...`), sometimes before the real thesis and sometimes
    after. So gather the pre-section paragraphs and keep the ones that read as prose, dropping
    metadata labels and link-only lines. A card that embeds a breadcrumb instead of the page's
    thesis sentence is worse than no card.
    """
    lines = body.splitlines()
    start = 0
    for i, ln in enumerate(lines):
        if H1_RE.match(ln):
            start = i + 1
            break

    paras: List[str] = []
    cur: List[str] = []
    for ln in lines[start:]:
        if HEADING_RE.match(ln):        # reached the first section -> the lead is over
            break
        if not ln.strip():
            if cur:
                paras.append(" ".join(cur))
                cur = []
            continue
        if NAV_LINE_RE.match(ln):
            continue
        cur.append(ln.strip())
    if cur:
        paras.append(" ".join(cur))

    kept: List[str] = []
    for p in paras:
        if META_LABEL_RE.match(p) or len(p) < 40 or len(p.split()) < 6:
            continue
        kept.append(p)
        if len(" ".join(kept)) >= max_chars:
            break
    return " ".join(kept)[:max_chars].strip()


def _area_module(path: Path, root: Path) -> tuple:
    """Derive (area, module) so `--area` scoping is meaningful. Shaped to this template's layout
    rule; anything that does not match degrades to the top-level tree name, which is still a usable
    scope, so an unusual layout loses precision but never breaks:

      wiki/<domain>/...     -> area = "wiki/<domain>"  (e.g. wiki/auth), module = parent dir
      docs/tasks/<name>/... -> area = "docs/<name>",                     module = parent dir
      anything else         -> area = top-level tree,                    module = parent dir
    """
    parts = path.relative_to(root).parts
    if parts and parts[0] == "wiki" and len(parts) > 2:
        area = f"wiki/{parts[1]}"
    elif parts and parts[0] == "docs" and parts[1:2] == ("tasks",) and len(parts) > 3:
        area = f"docs/{parts[2]}"
    elif parts:
        area = parts[0]
    else:
        area = "unknown"
    return area, path.parent.name


def _source_kind(path: Path, root: Path, params: dict) -> str:
    """Durable knowledge vs in-flight working docs. The answer layer prefers `durable` on conflict
    and flags a `wip` citation as possibly describing a plan that was never built."""
    roots = set(params.get("durable_roots", ["wiki"]))
    parts = path.relative_to(root).parts
    return "durable" if parts and parts[0] in roots else "wip"


def extract_timecodes(text: str) -> List[str]:
    out: List[str] = []
    for a, b in TIMECODE_RE.findall(text):
        tc = a or b
        if tc and tc not in out:
            out.append(tc)
    return out


_SPLIT_SEPS = ((r"\n\s*\n", "\n\n"), (r"(?<=[.!?。])\s+", " "), (r"\n", "\n"), (r"\s+", " "))


def _split_to_budget(text: str, count_tokens: Callable[[str], int], budget: int) -> List[str]:
    """Split into pieces each GUARANTEED <= budget tokens. Tries progressively finer separators
    (paragraph -> sentence -> line -> word); a truly unsplittable run (e.g. a wide markdown table row)
    falls back to a hard character split so nothing ever exceeds the model's 512 limit and gets
    silently truncated."""
    text = text.strip()
    if not text:
        return []
    if count_tokens(text) <= budget:
        return [text]
    for sep, joiner in _SPLIT_SEPS:
        parts = [p for p in re.split(sep, text) if p.strip()]
        if len(parts) < 2:
            continue
        out: List[str] = []
        buf = ""
        for p in parts:
            cand = (buf + joiner + p) if buf else p
            if buf and count_tokens(cand) > budget:
                out.extend(_split_to_budget(buf, count_tokens, budget))
                buf = p
            else:
                buf = cand
        if buf:
            out.extend(_split_to_budget(buf, count_tokens, budget))
        return out
    return _hard_char_split(text, count_tokens, budget)


def _hard_char_split(text: str, count_tokens: Callable[[str], int], budget: int) -> List[str]:
    out: List[str] = []
    i = 0
    approx = max(1, len(text) * budget // max(1, count_tokens(text)))
    while i < len(text):
        piece = text[i:i + approx]
        while len(piece) > 1 and count_tokens(piece) > budget:
            piece = piece[: max(1, int(len(piece) * 0.85))]
        out.append(piece)
        i += len(piece)
    return [o for o in out if o.strip()]


PAGE_CARD_HEADING = "<page card>"


def _page_card_text(titles: List[str], fm: Dict[str, str], lead: str, headings: List[str],
                    params: dict) -> str:
    """A synthetic whole-page summary chunk: title + tags + section outline + lead paragraph.

    WHY this exists: every other chunk is a *section*, so a page is only findable through the
    vocabulary of one of its parts. A plain-language question has no lexical or semantic anchor in a
    section body written in the project's jargon — but it does match the page's TITLE and TAGS, which
    the frontmatter carries and which the chunker otherwise strips and throws away. The card puts
    that identity back in the index as a first-class retrievable unit, so it can route a paraphrase
    to the right page.

    The card is a ROUTER, not a payload: search() swaps in the page's best real content chunk when a
    card wins, so the caller still gets substantive text (see search.py).
    """
    parts: List[str] = [" — ".join(titles)]
    tags = _fm_list(fm.get("tags", ""))
    if tags:
        parts.append("Topics: " + ", ".join(tags))
    if params.get("page_card_headings") and headings:
        n = params.get("page_card_max_headings", 24)
        parts.append("Sections: " + " · ".join(headings[:n]))
    if lead:
        parts.append(lead)
    return "\n".join(parts)


def chunk_page(path: Path, root: Path, count_tokens: Callable[[str], int], params: dict) -> List[Chunk]:
    text = path.read_text(encoding="utf-8-sig")
    fm = _parse_frontmatter(text)
    body = _strip_frontmatter(text)
    title_m = H1_RE.search(body)
    title = title_m.group(1).strip() if title_m else path.stem
    # frontmatter `title:` is the authored, human-phrased name; keep the H1 too when it differs
    # (they are usually near-identical, but a divergence is extra vocabulary, not noise)
    fm_title = fm.get("title", "").strip().strip("\"'")
    card_titles = [t for t in dict.fromkeys([fm_title, title]) if t]

    source_path = path.relative_to(root).as_posix()
    area, module = _area_module(path, root)
    source_kind = _source_kind(path, root, params)
    doc_id = path.relative_to(root).with_suffix("").as_posix()   # per-page identity -> the dedup key

    # --- segment the body into (heading_path, section_text), dropping the pre-heading nav preamble ---
    segments: List[tuple] = []       # (heading_path, text)
    stack: List[tuple] = [(1, title)]  # (level, title)
    cur_lines: List[str] = []
    have_heading = False

    def flush():
        if not have_heading:
            return
        chunk_text = "\n".join(cur_lines).strip()
        if chunk_text:
            hp = " > ".join(t for _, t in stack)
            segments.append((hp, chunk_text))

    for line in body.splitlines():
        m = HEADING_RE.match(line)
        if m and len(m.group(1)) >= 2:      # a `##`+ heading starts a new section
            flush()
            level, htitle = len(m.group(1)), m.group(2).strip()
            while len(stack) > 1 and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, htitle))
            cur_lines = [line]
            have_heading = True
        elif have_heading:
            cur_lines.append(line)
    flush()

    # pages with no `##` headings at all: window the whole body (rare; keeps them retrievable)
    if not segments:
        whole = re.sub(r"^#\s+.+$", "", body, count=1, flags=re.MULTILINE).strip()
        if whole:
            segments = [(title, whole)]

    # --- merge tiny sections upward, then split oversized ones into ordinal sub-chunks ---
    merged: List[tuple] = []
    for hp, seg in segments:
        if merged and count_tokens(seg) < params["min_chunk_tokens"]:
            phc, pseg = merged[-1]
            merged[-1] = (phc, pseg + "\n\n" + seg)
        else:
            merged.append((hp, seg))

    # base headroom kept free for a sub-chunk's prepended heading (a floor; see per-section reserve below)
    base_reserve = min(params.get("chunk_token_reserve", 48), params["max_chunk_tokens"] // 4)
    chunks: List[Chunk] = []
    ordinal = 0

    # --- the page card: one synthetic whole-page chunk, emitted first ---
    lead = _lead_paragraph(body, params.get("page_card_lead_chars", 700))
    # a card needs SUBSTANCE beyond the bare title, or it is a degenerate near-duplicate of the
    # path stem that only adds noise to the index
    if params.get("page_card", True) and (lead or fm.get("tags") or merged):
        card = _page_card_text(card_titles, fm, lead,
                               [hp.split(" > ")[-1] for hp, _ in merged], params)
        card_pieces = _split_to_budget(card, count_tokens, params["max_chunk_tokens"])
        if card_pieces:
            card = card_pieces[0]           # a card past the cap is truncated, not split
            chunks.append(Chunk(
                chunk_id=_sha(f"{source_path}::{PAGE_CARD_HEADING}"),
                source_path=source_path,
                source_kind=source_kind,
                area=area,
                module=module,
                doc_id=doc_id,
                heading_path=PAGE_CARD_HEADING,
                lang="en",
                timecodes=[],
                content_hash=_sha(card),
                text=card,
                token_count=count_tokens(card),
            ))
    for hp, seg in merged:
        if count_tokens(seg) <= params["max_chunk_tokens"]:
            pieces = [seg]                       # single chunk, no prepend -> already fits
        else:
            # split sub-chunks (i>0) prepend "title > heading_path"; size the split to leave room for
            # THIS section's ACTUAL prepend so piece+prepend never exceeds the cap (guaranteed-fit).
            # Long working-doc headings otherwise overflow a fixed reserve; the // 2 clamp keeps a
            # pathological (>half-cap) heading from producing degenerate 1-token pieces.
            prepend_tok = count_tokens(f"{title} > {hp}\n\n")
            reserve = min(max(prepend_tok, base_reserve), params["max_chunk_tokens"] // 2)
            body_budget = max(1, params["max_chunk_tokens"] - reserve)
            pieces = _split_to_budget(seg, count_tokens, body_budget)
        for i, piece in enumerate(pieces):
            # sub-chunks (i>0) lose their heading — prepend context so the embedding is not orphaned
            embed_text = piece if i == 0 else f"{title} > {hp}\n\n{piece}"
            tok = count_tokens(embed_text)
            chunks.append(Chunk(
                chunk_id=_sha(f"{source_path}::{hp}::{ordinal}"),
                source_path=source_path,
                source_kind=source_kind,
                area=area,
                module=module,
                doc_id=doc_id,
                heading_path=hp,
                lang="en",
                timecodes=extract_timecodes(piece),
                content_hash=_sha(embed_text),
                text=embed_text,
                token_count=tok,
            ))
            ordinal += 1
    return chunks


def chunk_corpus(root: Path, count_tokens: Callable[[str], int], params: dict) -> List[Chunk]:
    chunks: List[Chunk] = []
    for path in iter_source_files(root, params):
        try:
            chunks.extend(chunk_page(path, root, count_tokens, params))
        except UnicodeDecodeError as e:
            # One non-UTF-8 page must not abort the whole update with a traceback that does not
            # name the file. Skip it, name it, keep the rest of the index.
            note(f"WARNING: skipped {path.relative_to(root).as_posix()}: not UTF-8 "
                 f"({e.reason} at byte {e.start}); re-save it as UTF-8")
    return chunks
