#!/usr/bin/env python3
"""
Ask-Your-Vault shared config + types + IO helpers.

This module is the SINGLE SOURCE OF TRUTH for every tunable. The store records the subset it was
built with and search() refuses a mismatch, so a param that changes the meaning of the index cannot
silently produce a mixed one. Calibrated values (the honesty floors, max_chunk_tokens, the eval
thresholds) live here in code, committed — they are hand-tuned and not regenerable, so they do not
belong in the gitignored index dir.

stdout = JSON (machine, for the /sup-ask skill); stderr = human, LOG_PREFIX-prefixed. A consumer
pipes stdout and reads stderr for progress (`2>/dev/null` -> pure JSON).

--- READ THIS BEFORE FIRST USE -------------------------------------------------------------------
Three things are per-vault and MUST be set for your project (see extras/ask-vault.md):

  1. LOG_PREFIX          — your project's log-category prefix (below)
  2. include_globs        — which trees are the corpus
  3. score_floor / lexical_corroboration_floor — RECALIBRATE. The shipped values were measured on a
     different corpus; see the block above them. `eval.py --calibrate` against YOUR gold.jsonl is
     the only way to set these honestly.
--------------------------------------------------------------------------------------------------
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict

# SET ME at enable time. Use your project's log-category prefix — the one init.sh prompted for and
# the Conventions section of CLAUDE.md records — suffixed with "Ask:". e.g. "AcmeAsk:".
# (Deliberately a working default rather than a bracketed placeholder token: init.sh substitutes
# placeholders only in .md/.sh/.ps1/.json/.txt/.example, never in .py, so a token here would survive
# init verbatim and print as the literal log prefix forever.)
LOG_PREFIX = "VaultAsk:"

SCHEMA_VERSION = 1

# <root>/<tool-dir>/ask_vault/params.py -> parents[2] == vault root, for BOTH of the placements the
# enable guide offers (Tools/ask_vault/ and scripts/ask_vault/ are each two levels deep). If you nest
# the tree deeper, fix this number — `index.py stats` reporting 0 pages is the symptom.
DEFAULT_ROOT = Path(__file__).resolve().parents[2]

_HERE = Path(__file__).resolve().parent


def cli_hint(script: str) -> str:
    """How to invoke one of our CLIs, as a runnable string for error messages and JSON `action`
    fields. Derived from __file__ so the hint names the tree's ACTUAL location — this package is
    copied into Tools/ or scripts/ at the enabling project's choice, and a hard-coded path in an
    error message is a small lie that costs someone ten minutes."""
    target = _HERE / script
    try:
        rel = target.relative_to(DEFAULT_ROOT).as_posix()
    except ValueError:
        rel = target.as_posix()
    return f"python {rel}"


def store_path(root: Path) -> Path:
    """The index is a regenerable artifact, so it lives under gitignored production/
    (.claude/rules/repo-layout.md). Never commit it."""
    return root / "production" / "ask_vault" / "index.sqlite"


DEFAULT_PARAMS: Dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    # --- embedding (baked into the store; a mismatch is refused at query time) ---
    "embedding_model": "intfloat/multilingual-e5-large",
    "embedding_dim": 1024,
    "normalize": True,              # e5 needs L2-normalized embeddings + cosine
    "distance_metric": "cosine",
    "query_prefix": "query: ",      # e5 asymmetric prefixes (the trailing space is load-bearing)
    "passage_prefix": "passage: ",
    "device": "cuda",               # falls back to CPU with a loud note() if CUDA is unavailable
    "dtype": "float16",             # see extras/ask-vault.md "GPU / environment" before changing
    # --- chunking ---
    "max_chunk_tokens": 480,        # counted with e5's OWN tokenizer, budgeted below 512
    "model_max_tokens": 512,        # e5 hard limit; a chunk past this (incl. prefix) is truncated
    "min_chunk_tokens": 48,         # sections smaller than this merge upward
    "chunk_token_reserve": 48,      # headroom kept free for a sub-chunk's prepended heading
    # --- page cards: one synthetic whole-page chunk per page (title + tags + outline + lead) ---
    # Every other chunk is a SECTION, so a page is only reachable through the vocabulary of one of
    # its parts. Frontmatter title/tags — the page's own statement of what it is, and the bridge
    # from a plain-language question to a jargon-titled page — were being stripped and discarded.
    # The card re-admits them as a retrievable unit. Measured on the reference corpus: pure hit@8
    # 0.718 -> 0.821, the single largest content-side win. See corpus.py::_page_card_text.
    "page_card": True,
    "page_card_headings": True,     # include the `##` outline (the page's own table of contents)
    "page_card_max_headings": 24,
    "page_card_lead_chars": 700,
    # --- retrieval / fusion ---
    "dense_top_n": 50,
    "fts_top_n": 50,
    "top_k_default": 8,
    "rrf_k": 60,                    # canonical RRF constant
    "fts_tokenizer": "unicode61 remove_diacritics 0",
    # --- fusion arm weights (weighted RRF; see search.py::_rrf) ---
    # Equal votes let the two lexical arms outvote the dense arm 2:1 on any natural-language
    # question, because ordinary mid-frequency words match plenty of pages. Dense leads; the lexical
    # arms keep enough weight to rescue an exact proper noun / class name that the dense arm ranks
    # poorly. Trigram is the fuzziest arm (contiguous substring matching over OR'd tokens, so it
    # matches nearly everything on a prose query), hence the smallest vote.
    #
    # CALIBRATED on the reference corpus against 40 single-page identifiers held OUT of the gold set
    # — the hardest exact-match rescues. hit@8 / top-1 over those: dense-only 31/40 + 25/40, these
    # weights 37/40 + 29/40, equal-vote 1/1/1 37/40 + 30/40. So this point keeps effectively ALL of
    # the lexical rescue while removing the paraphrase damage (measured +12.8 points of pure hit@8,
    # the largest single lever of the whole tuning pass).
    # Do NOT zero the lexical arms just because a gold set tolerates it: gold proper nouns tend to be
    # dense-easy, and zeroing cost 6 real rescues on the held-out probe.
    "arm_weights": {"dense": 1.0, "bm25": 0.30, "trigram": 0.15},
    # --- page-authority weighting (multiplies the fused RRF score; see search.py::_page_weight) ---
    # Not all pages are equally answer-worthy. A vault following this template's layout rule keeps
    # durable knowledge in wiki/ and point-in-time working output in docs/tasks/ — handoffs, plans,
    # drafts, findings. Working docs are DENSE with project vocabulary, so they rank well on a
    # paraphrase and push the canonical system page off the list. Same for incident postmortems:
    # real knowledge, but scoped to one past event ("why did X crash on <date>"), not "how does X
    # work".
    #
    # The weights encode ANSWER AUTHORITY, not quality — an ephemeral page is not worse, it is just
    # a worse answer to "how does this system work". Applied at QUERY time (not baked into the
    # store), so retuning does not need a rebuild. Weights never affect the honesty floors: whether
    # the corpus covers a topic is independent of which page should represent it.
    #
    # TUNE PER VAULT. These are template-generic path shapes; if your project's durable knowledge
    # lives somewhere other than wiki/, or you have no docs/tasks/ convention, set the classes
    # below (and durable_roots / incident_path_prefixes) to match your actual layout. Setting every
    # weight to 1.0 disables authority weighting entirely — a valid choice for a flat vault.
    "fusion_weights": {
        "durable": 1.0,            # wiki/**  — the knowledge base is the reference point
        "durable_incident": 0.80,  # wiki/debug/** — one past incident, not the system
        "wip_anchor": 0.85,        # docs/tasks/*/design.md|README.md — the task's durable statement
        "wip": 0.80,               # any other docs/ page
        "wip_ephemeral": 0.65,     # dated / handoff / plan / draft working artifacts
    },
    # Which trees hold durable knowledge (-> source_kind "durable"). Everything else is "wip".
    "durable_roots": ["wiki"],
    # Durable pages under these prefixes are INCIDENT records: real knowledge, scoped to one past
    # event. Down-weighted, never excluded — when a postmortem genuinely is the answer it must still
    # surface (the reference corpus gates exactly this with a `debug_postmortem` gold stratum).
    "incident_path_prefixes": ["wiki/debug/"],
    # A DATE STAMP is this template's marker of a point-in-time artifact, plus the working-doc nouns
    # the docs rule names. Matched against EVERY path segment, not just the filename: a `drafts/`
    # directory is exactly as strong an ephemerality signal as a `-draft` suffix. Matching only the
    # stem let a `.../drafts/<name>.md` rank as a normal docs page and outrank the canonical wiki
    # page on its own topic (measured, and the reason this is per-segment).
    "wip_ephemeral_pattern": (r"\d{4}-\d{2}-\d{2}"
                              r"|(^|[-_])(handoff|plan|brief|retro|review|idea|draft|note"
                              r"|finding|progress|tracker|scratch|wip)s?([-_]|$)"),
    "wip_anchor_names": ["design", "README", "readme"],
    # --- honesty floors ------------------------------------------------------------------------
    # A no-hit is declared when the SEMANTIC floor is unmet AND no lexical hit is CORROBORATED: a
    # BM25 top hit whose OWN dense similarity clears the corroboration floor. That rescues a
    # proper-noun / class-name match to a relevant-but-dense-weak page while rejecting a spurious
    # common-word match to an unrelated page.
    #
    # *** RECALIBRATE THESE PER CORPUS. THIS IS NOT OPTIONAL. ***
    # e5's cosine band is corpus-dependent and heavily COMPRESSED on English technical prose: on the
    # reference corpus even pure-off-topic queries scored 0.77-0.837 dense (a question about
    # sourdough: 0.829; about a car timing belt: 0.809) while the hardest genuine paraphrase scored
    # 0.810. The bands OVERLAP — there is no floor that both admits every real question and rejects
    # every foreign one, and shape-based alternatives were measured and refuted (Youden J: absolute
    # cosine 0.77, margin-vs-mean 0.42, page concentration 0.37, top-page mass 0.49). Pick your point
    # on the measured trade-off, do not inherit someone else's:
    #
    #   floors        | hit@8 | on-corpus questions stonewalled | off-domain rejected
    #   0.84 / 0.84   | 0.744 | 10 / 39                         | 6/6   <- shipped default
    #   0.82 / 0.82   | 0.949 |  2 / 39                         | 5/6
    #   0.80 / 0.80   | 1.000 |  0 / 39                         | 5/6   <- what the reference repo ships
    #
    # The shipped default is the HONESTY-FIRST row on purpose: an install that has not been
    # calibrated yet should prefer "I don't know" over confidently wrong. Once you have authored a
    # gold set and run `eval.py --calibrate`, move it — most vaults will want the recall-first row,
    # because the unseen-terms gate below carries most of the honesty load anyway. One line each.
    "score_floor": 0.84,                    # top dense cosine to clear the semantic floor
    "lexical_corroboration_floor": 0.84,    # a lexical rescue needs a BM25 hit whose own dense sim...
    "lexical_corroborate_top": 10,          # ...(checked over the top-N BM25 hits) clears this floor
    # --- unseen-vocabulary gate (second, ORTHOGONAL honesty signal) ---
    # Cosine alone cannot separate off-domain from on-corpus (see the band overlap above). But an
    # off-domain question is built from words the vault has NEVER used ("sourdough", "photosynthesis"),
    # while even the most oblique on-corpus paraphrase is built from words it does use. That signal is
    # independent of the embedding, so it catches what the cosine floor cannot.
    # Used as a strict 2-of-2 AND gate — unremarkable cosine AND multiple never-seen content words —
    # because either signal alone is too eager: a legitimate paraphrase may introduce one outside word,
    # and a low cosine alone is just a hard question. Measured: lifted off-domain rejection from 2/6 to
    # 5/6 at ZERO recall cost (min_terms=1 would have cost 3 real answers).
    "unseen_gate_cosine": 0.84,     # only consider rejecting below this dense cosine
    "unseen_gate_min_terms": 2,     # ...and only with this many never-seen content words
    "unseen_gate_min_query_terms": 4,   # never fires on short identifier lookups
    # A word on at most this many pages counts toward unseen_gate_min_terms, but ONLY when the query
    # also has at least one never-seen word. Why: a corpus keeps growing, and a foreign word can
    # arrive as an identifier on a single page, which leaves an off-domain question one unseen word
    # short and lets it through. Rare words alone must never reject (a question made of real
    # single-page identifiers has to pass), hence the never-seen-word condition. 0 disables it.
    "unseen_gate_rare_max_pages": 1,
    "unseen_gate_stopwords": (
        "a an the of to in on for and or is are be was were do does did how what why when where "
        "which who whom this that these those it its as at by from with without we our you your "
        "can could should would will shall may might must have has had been being not no if then "
        "than so such into over under out up down off between about after before during through "
        "each all any some more most other another same own only just also very much many few get "
        "got make made use used using need needs way ways thing things doing done there here"),
    # --- corpus selection ---
    # SET THESE FOR YOUR VAULT. The defaults follow this template's layout rule: durable knowledge in
    # wiki/, working docs in docs/. Source code is deliberately NOT indexed — markdown only.
    "include_globs": ["wiki/**/*.md", "docs/**/*.md"],
    "exclude_names": ["hot.md", "log.md", "index.md", "overview.md", "changelog-history.md",
                      "_index.md", "README.md", "_catalog.md"],   # low-signal nav / generated pages
    "exclude_glob_patterns": ["_template*.md", "*.canvas"],
    # a recursive wiki/**|docs/** glob DOES descend into _archive/, so exclude those path segments
    # explicitly. Default: retrieval reflects CURRENT truth. Empty this list to include history.
    "exclude_path_parts": ["_archive"],
    # *** ADD THIS TOOL'S OWN WORKING DOCS HERE, e.g. "docs/tasks/ask-vault/". ***
    # Empty by default because a guessed path would read as coverage this install does not have.
    # Why it matters, measured on the reference corpus: the eval notes for this tool QUOTE the
    # out-of-corpus probe strings verbatim as evidence ("...timing belt...", "sourdough" = 0.829).
    # Indexed, that file became the TOP dense hit for the timing-belt probe AND put those words into
    # the corpus vocabulary — defeating BOTH honesty signals at once. That is a real defect, not a
    # benchmark inconvenience: a user asking about sourdough got a confident hit.
    "exclude_path_prefixes": [],
    # --- eval gates (INDEPENDENT gates; see eval.py::cmd_run) --------------------------------------
    # Honesty is a correctness invariant and never moves. Retrieval quality is a REGRESSION guard,
    # so it must be pinned to what YOUR corpus measurably does — a gate set above what the system can
    # reach is permanently red, and a permanently red gate gets ignored.
    #
    # HARD: every OFF-DOMAIN query must return []. Never relax this one.
    "eval_min_negative_rate": 1.0,
    # A deliberately loose STARTING guard. After your first `eval.py run`, re-pin this just below
    # your measured hit@8 (the reference corpus measures 1.000 and gates at 0.85), and add
    # per-stratum thresholds sized to each stratum's n — a 7-item stratum gated at 0.95 is zero
    # tolerance wearing a gate's clothing.
    "eval_min_hit_rate": 0.70,
    "eval_min_hit_rate_by_stratum": {},
    "eval_k": 8,
    # --- optional answer composition (verify the model id against the claude-api skill) ---
    "answer_model": "claude-sonnet-5",
    "answer_max_tokens": 1024,
    "answer_temperature": 0.0,
}


class Chunk(TypedDict, total=False):
    """One retrievable unit: a heading-section (or a split sub-section, or a page card). A plain dict
    at runtime, so it serializes straight to the JSON contract. Build-time fields are always set; the
    query-time fields are added by search()."""
    # build-time
    chunk_id: str
    source_path: str
    source_kind: str          # "durable" (durable_roots) | "wip" (everything else)
    area: str                 # "wiki/<domain>" | "docs/<task>" | top-level tree
    module: str               # immediate parent directory name
    doc_id: str               # per-page identity (relative path stem); the dedup key
    heading_path: str
    lang: str                 # constant "en"; the multilingual seam (see corpus.py header)
    timecodes: List[str]
    content_hash: str
    text: Optional[str]
    token_count: int
    # query-time
    rank: int
    dense_cosine: float
    rrf_score: float
    matched_via: str          # "page_card" when the page was routed by its synthetic card chunk


def load_params(root: Path) -> Dict[str, Any]:
    """DEFAULT_PARAMS is the source of truth. An optional COMMITTED override file
    (params.local.json, beside this module) may adjust calibrated floors after eval without editing
    code. It is not the gitignored index dir, and `_`-prefixed keys are treated as comments.
    Missing override -> pure defaults."""
    params = dict(DEFAULT_PARAMS)
    override = Path(__file__).with_name("params.local.json")
    if override.exists():
        for k, v in json.loads(override.read_text(encoding="utf-8")).items():
            if not k.startswith("_"):
                params[k] = v
    return params


# ---------------------------------------------------------------- io helpers

def note(msg: str) -> None:
    print(f"{LOG_PREFIX} {msg}", file=sys.stderr)


def die(msg: str, code: int = 1):
    note(f"ERROR: {msg}")
    sys.exit(code)


def emit(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def reconfigure_stdio() -> None:
    """Windows consoles default to a legacy codepage; force UTF-8 so non-ASCII output is safe."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
