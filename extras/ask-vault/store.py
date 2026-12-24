#!/usr/bin/env python3
"""
The Ask-Your-Vault store: one gitignored sqlite file under production/ holding dense vectors
(sqlite-vec vec0, cosine), the chunk text + metadata, and two lexical indexes (FTS5 BM25 for exact
terms + a trigram index for fuzzy / partial proper-noun recall). Built into a temp file and swapped
in atomically (same dir + os.replace), so a concurrent reader never sees a half-built index. The
store records the model / dim / prefixes / floors it was built with, so search refuses a mismatched
query rather than returning garbage.

sqlite-vec is a loadable C extension; some stock Windows Python sqlite3 builds ship with extension
loading disabled — connect() fails with a clear message in that case.
"""

import json
import os
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from params import Chunk, cli_hint

# letters AND digits (no underscore/punct) so an alphanumeric identifier like "XYZ12" stays one
# token, matching how unicode61 indexes it (a stripped-digit token would miss the identifier)
WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)

_META_COLS = (
    "chunk_id", "source_path", "source_kind", "area", "module", "doc_id",
    "heading_path", "lang", "timecodes", "content_hash", "text", "token_count",
)


def _load_extension(conn: sqlite3.Connection) -> None:
    try:
        conn.enable_load_extension(True)
    except AttributeError as e:
        raise RuntimeError(
            "this Python's sqlite3 was built without loadable-extension support, which sqlite-vec "
            "needs. Use a Python whose sqlite3 allows enable_load_extension."
        ) from e
    import sqlite_vec
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)


def _serialize(vec: np.ndarray) -> bytes:
    import sqlite_vec
    return sqlite_vec.serialize_float32([float(x) for x in vec])


def _fts_or_query(query: str) -> Optional[str]:
    """OR of quoted word tokens for the unicode61/BM25 arm (robust to punctuation)."""
    toks = WORD_RE.findall(query)
    if not toks:
        return None
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in toks)


def _trigram_query(query: str) -> Optional[str]:
    """OR of the query's word tokens (>= 3 chars) for the trigram arm. Trigram does contiguous
    substring matching, so this adds fuzzy / proper-noun / shared-stem recall (a mangled or partial
    token still hits, e.g. a truncated class name); genuine paraphrase + morphology is carried by the
    dense arm. Division of labor: dense = paraphrase + morphology, lexical (BM25 + trigram) = exact +
    fuzzy tokens."""
    toks = [t for t in WORD_RE.findall(query) if len(t) >= 3]
    if not toks:
        return None
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in toks)


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)

    # ---------------------------------------------------------------- build

    def build(self, chunks: List[Chunk], embeddings: np.ndarray, meta: Dict, dim: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")   # same dir -> os.replace is atomic
        if tmp.exists():
            tmp.unlink()
        conn = sqlite3.connect(str(tmp))
        try:
            _load_extension(conn)
            conn.executescript(f"""
                CREATE TABLE chunks (
                    rowid INTEGER PRIMARY KEY,
                    chunk_id TEXT UNIQUE, source_path TEXT, source_kind TEXT, area TEXT,
                    module TEXT, doc_id TEXT, heading_path TEXT, lang TEXT,
                    timecodes TEXT, content_hash TEXT, text TEXT, token_count INTEGER
                );
                CREATE VIRTUAL TABLE vec_chunks USING vec0(
                    embedding float[{dim}] distance_metric=cosine
                );
                CREATE VIRTUAL TABLE fts_chunks USING fts5(
                    text, tokenize='{meta['fts_tokenizer']}'
                );
                CREATE VIRTUAL TABLE trigram_chunks USING fts5(text, tokenize='trigram');
                CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
            """)
            for i, ch in enumerate(chunks):
                self._insert_chunk(conn, i + 1, ch, embeddings[i])
            for k, v in meta.items():
                conn.execute("INSERT INTO meta(key,value) VALUES(?,?)", (k, json.dumps(v, default=str)))
            conn.commit()
        finally:
            conn.close()
        os.replace(tmp, self.path)

    @staticmethod
    def _insert_chunk(conn: sqlite3.Connection, rowid: int, ch: Chunk, vec: np.ndarray) -> None:
        """One chunk into all four tables. Shared by build and update so the two paths can never
        drift — a chunk present in three of the four tables is a silent retrieval bug."""
        conn.execute(
            f"INSERT INTO chunks(rowid,{','.join(_META_COLS)}) "
            f"VALUES(?,{','.join('?' for _ in _META_COLS)})",
            (rowid, ch["chunk_id"], ch["source_path"], ch["source_kind"], ch["area"],
             ch["module"], ch["doc_id"], ch["heading_path"], ch["lang"],
             json.dumps(ch["timecodes"], ensure_ascii=False), ch["content_hash"],
             ch["text"], ch["token_count"]),
        )
        conn.execute("INSERT INTO vec_chunks(rowid, embedding) VALUES(?,?)", (rowid, _serialize(vec)))
        conn.execute("INSERT INTO fts_chunks(rowid, text) VALUES(?,?)", (rowid, ch["text"]))
        conn.execute("INSERT INTO trigram_chunks(rowid, text) VALUES(?,?)", (rowid, ch["text"]))

    # ---------------------------------------------------------------- incremental update

    def update(self, insert: Sequence[Chunk], insert_vecs: Optional[np.ndarray],
               delete_chunk_ids: Sequence[str], meta_updates: Dict) -> None:
        """Apply a content-hash delta in place of a full rebuild.

        Same atomicity contract as build(): mutate a temp COPY, then os.replace — a concurrent
        reader never sees a partial state, and a crash mid-update leaves the live index untouched.
        Deletes and inserts run in one sqlite transaction across all four tables.

        Deleting from fts_chunks is what keeps the honesty gate honest: `unseen_terms()` probes that
        table directly, so the FTS index IS the corpus vocabulary. There is no derived vocabulary
        copy to fall out of sync — a removed page's words stop matching the moment its rows go.

        Caller guarantees compatibility (same model / prefix / tokenizer / schema); a mismatch means
        the stored vectors are not comparable to the new ones and the answer is a full rebuild.
        """
        if not self.path.exists():
            raise RuntimeError(f"no index at {self.path}; run: {cli_hint('index.py')} build")
        tmp = self.path.with_name(self.path.name + ".tmp")
        if tmp.exists():
            tmp.unlink()
        shutil.copy2(self.path, tmp)
        try:
            conn = sqlite3.connect(str(tmp))
            try:
                _load_extension(conn)
                conn.row_factory = sqlite3.Row
                # take the high-water mark BEFORE deleting: never recycle a rowid, so a stale row in
                # any table can't be silently adopted by an unrelated new chunk
                next_rowid = (conn.execute("SELECT MAX(rowid) FROM chunks").fetchone()[0] or 0) + 1
                by_id = {r["chunk_id"]: r["rowid"] for r in
                         conn.execute("SELECT rowid, chunk_id FROM chunks")} if delete_chunk_ids else {}
                for cid in delete_chunk_ids:
                    rid = by_id.get(cid)
                    if rid is None:
                        continue
                    for table in ("chunks", "vec_chunks", "fts_chunks", "trigram_chunks"):
                        conn.execute(f"DELETE FROM {table} WHERE rowid = ?", (rid,))
                for i, ch in enumerate(insert):
                    self._insert_chunk(conn, next_rowid + i, ch, insert_vecs[i])
                for k, v in meta_updates.items():
                    conn.execute("INSERT INTO meta(key,value) VALUES(?,?) "
                                 "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                                 (k, json.dumps(v, default=str)))
                conn.commit()
            finally:
                conn.close()
        except Exception:
            tmp.unlink(missing_ok=True)     # never leave a half-written temp store behind
            raise
        os.replace(tmp, self.path)

    # ---------------------------------------------------------------- read

    def connect_ro(self) -> sqlite3.Connection:
        if not self.path.exists():
            raise RuntimeError(f"no index at {self.path}; run: {cli_hint('index.py')} build")
        conn = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
        _load_extension(conn)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def read_meta(conn: sqlite3.Connection) -> Dict:
        return {r["key"]: json.loads(r["value"]) for r in conn.execute("SELECT key,value FROM meta")}

    @staticmethod
    def dense_query(conn: sqlite3.Connection, qvec: np.ndarray, n: int) -> List[Tuple[int, float]]:
        rows = conn.execute(
            "SELECT rowid, distance FROM vec_chunks WHERE embedding MATCH ? AND k = ? ORDER BY distance",
            (_serialize(qvec), n),
        ).fetchall()
        # cosine distance -> similarity in [-1, 1]
        return [(r["rowid"], 1.0 - float(r["distance"])) for r in rows]

    @staticmethod
    def _fts(conn, table, match, n) -> List[Tuple[int, float]]:
        if match is None:
            return []
        try:
            rows = conn.execute(
                f"SELECT rowid, bm25({table}) AS score FROM {table} "
                f"WHERE {table} MATCH ? ORDER BY score LIMIT ?", (match, n)).fetchall()
        except sqlite3.OperationalError:
            return []
        return [(r["rowid"], float(r["score"])) for r in rows]   # bm25: lower is better

    @staticmethod
    def unseen_terms(conn: sqlite3.Connection, terms: List[str]) -> List[str]:
        """Which of these terms appear NOWHERE in the corpus (document frequency 0).

        Existence probe, not a count: `COUNT(*)` on a common word walks every matching row, and the
        answer needed here is only zero-vs-nonzero.
        """
        out: List[str] = []
        for t in terms:
            try:
                hit = conn.execute(
                    "SELECT 1 FROM fts_chunks WHERE fts_chunks MATCH ? LIMIT 1",
                    ('"' + t.replace('"', '""') + '"',)).fetchone()
            except sqlite3.OperationalError:
                continue
            if hit is None:
                out.append(t)
        return out

    @staticmethod
    def rare_terms(conn: sqlite3.Connection, terms: List[str], max_pages: int) -> List[str]:
        """Which of these terms appear on at most `max_pages` distinct pages (0 included).

        Bounded probe like `unseen_terms`: it stops after `max_pages + 1` distinct pages, so a common
        word costs no more than a rare one.
        """
        out: List[str] = []
        for t in terms:
            try:
                n = conn.execute(
                    "SELECT COUNT(*) FROM (SELECT DISTINCT c.doc_id FROM fts_chunks f "
                    "JOIN chunks c ON c.rowid = f.rowid WHERE fts_chunks MATCH ? LIMIT ?)",
                    ('"' + t.replace('"', '""') + '"', max_pages + 1)).fetchone()[0]
            except sqlite3.OperationalError:
                continue
            if n <= max_pages:
                out.append(t)
        return out

    def bm25_query(self, conn, query, n):
        return self._fts(conn, "fts_chunks", _fts_or_query(query), n)

    def trigram_query(self, conn, query, n):
        return self._fts(conn, "trigram_chunks", _trigram_query(query), n)

    @staticmethod
    def fetch_chunks(conn: sqlite3.Connection, rowids: List[int]) -> Dict[int, Chunk]:
        if not rowids:
            return {}
        qs = ",".join("?" for _ in rowids)
        out: Dict[int, Chunk] = {}
        for r in conn.execute(f"SELECT rowid,{','.join(_META_COLS)} FROM chunks WHERE rowid IN ({qs})",
                              rowids):
            out[r["rowid"]] = Chunk(
                chunk_id=r["chunk_id"], source_path=r["source_path"], source_kind=r["source_kind"],
                area=r["area"], module=r["module"], doc_id=r["doc_id"],
                heading_path=r["heading_path"], lang=r["lang"],
                timecodes=json.loads(r["timecodes"]), content_hash=r["content_hash"],
                text=r["text"], token_count=r["token_count"],
            )
        return out

    @staticmethod
    def all_hashes(conn: sqlite3.Connection) -> Dict[str, str]:
        return {r["chunk_id"]: r["content_hash"]
                for r in conn.execute("SELECT chunk_id, content_hash FROM chunks")}

    @staticmethod
    def summary(conn: sqlite3.Connection) -> Dict:
        per_area = {r["area"]: r["n"] for r in
                    conn.execute("SELECT area, COUNT(*) n FROM chunks GROUP BY area")}
        total = conn.execute("SELECT COUNT(*) n FROM chunks").fetchone()["n"]
        pages = conn.execute("SELECT COUNT(DISTINCT source_path) n FROM chunks").fetchone()["n"]
        return {"chunks": total, "pages": pages, "per_area": per_area}
