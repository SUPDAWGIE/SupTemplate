#!/usr/bin/env python3
"""
Embedders for Ask-Your-Vault.

The embedder is an injectable seam: index.py / ask.py use the real e5 model on the GPU; the test
suite injects FakeEmbedder so chunking / fusion / dedup / floor / incremental-update logic can be
exercised WITHOUT a GPU or a ~2 GB model download. Both honor the e5 contract that matters to the
pipeline: asymmetric query:/passage: prefixes (so encode_query(x) != encode_passage(x)) and
L2-normalized vectors (so cosine == dot).

The real model is a LAZY module-level singleton (loads on first encode, never at import) — that is
what keeps search() import-safe for reuse by other tools, and it means the sub-second query budget is
the WARM path (model already resident); a cold CLI call pays the one-time load separately.
"""

import hashlib
import os
from typing import Dict, List, Protocol

import numpy as np

# Quiet the HuggingFace / transformers stderr noise (download + weight-load progress bars, warnings)
# BEFORE those libs import, so a consumer piping the tool's stdout JSON isn't polluted. Set only if
# the caller hasn't already chosen a value.
for _k, _v in (("HF_HUB_DISABLE_PROGRESS_BARS", "1"), ("HF_HUB_DISABLE_SYMLINKS_WARNING", "1"),
               ("TRANSFORMERS_VERBOSITY", "error"), ("TOKENIZERS_PARALLELISM", "false"),
               ("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")):
    os.environ.setdefault(_k, _v)


class Embedder(Protocol):
    name: str
    dim: int

    def encode_queries(self, texts: List[str]) -> np.ndarray: ...
    def encode_passages(self, texts: List[str]) -> np.ndarray: ...
    def count_tokens(self, text: str) -> int: ...


def _l2_normalize(mat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


# ---------------------------------------------------------------- real e5 (lazy singleton)

_E5_SINGLETON: Dict[str, "E5Embedder"] = {}


class E5Embedder:
    """intfloat/multilingual-e5-large via sentence-transformers (correct mean pooling)."""

    def __init__(self, params: dict):
        self.name = params["embedding_model"]
        self.dim = params["embedding_dim"]
        self._query_prefix = params["query_prefix"]
        self._passage_prefix = params["passage_prefix"]
        self._device = params.get("device", "cuda")
        self._normalize = params.get("normalize", True)
        self._model = None

    def _load(self):
        if self._model is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            from params import _HERE
            raise RuntimeError(
                f"sentence-transformers is not installed: pip install -r "
                f"{(_HERE / 'requirements.txt').as_posix()} (pulls torch; the first build "
                f"downloads ~2 GB of model weights)"
            ) from e
        device = self._resolve_device()
        try:
            self._model = SentenceTransformer(self.name, device=device)
        except Exception as e:  # OOM / download failure -> a clear message, not a stack
            raise RuntimeError(
                f"could not load {self.name} on device {device!r}: {e}. Check that torch matches "
                f"your GPU's compute capability (see the enable guide's GPU section), or set "
                f"device to 'cpu' in params.py."
            ) from e

    def _resolve_device(self) -> str:
        if self._device != "cuda":
            return self._device
        try:
            import torch
            if not torch.cuda.is_available():
                from params import note
                note("CUDA unavailable; embedding on CPU (much slower). Set params device to "
                     "silence this. A CPU torch wheel is the usual cause — see the enable guide.")
                return "cpu"
        except ImportError:
            return "cpu"
        return "cuda"

    def _encode(self, texts: List[str], prefix: str) -> np.ndarray:
        self._load()
        vecs = self._model.encode(
            [prefix + t for t in texts],
            normalize_embeddings=self._normalize,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vecs, dtype=np.float32)

    def encode_queries(self, texts: List[str]) -> np.ndarray:
        return self._encode(texts, self._query_prefix)

    def encode_passages(self, texts: List[str]) -> np.ndarray:
        return self._encode(texts, self._passage_prefix)

    def count_tokens(self, text: str) -> int:
        """The REAL tokenizer: XLM-RoBERTa fragments text more than a whitespace word count implies
        (sub-word units, code, punctuation), so this is what the chunker must budget against 512."""
        self._load()
        return len(self._model.tokenizer.encode(text, add_special_tokens=True))


def get_embedder(params: dict) -> E5Embedder:
    key = f"{params['embedding_model']}::{params.get('device', 'cuda')}"
    if key not in _E5_SINGLETON:
        _E5_SINGLETON[key] = E5Embedder(params)
    return _E5_SINGLETON[key]


# ---------------------------------------------------------------- deterministic fake (tests only)

class FakeEmbedder:
    """Hashed bag-of-words vectors: deterministic, GPU-free, and lexically meaningful (overlapping
    text -> higher cosine) so search-ordering tests are real. Prefix folds into the hash, so
    encode_query(x) != encode_passage(x) — the exact property the prefix-regression test checks."""

    def __init__(self, dim: int = 64):
        self.name = "fake-embedder"
        self.dim = dim

    def _encode(self, texts: List[str], prefix: str) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for tok in (prefix + t).lower().split():
                h = int(hashlib.sha1(tok.encode("utf-8")).hexdigest(), 16)
                out[i, h % self.dim] += 1.0
        return _l2_normalize(out)

    def encode_queries(self, texts: List[str]) -> np.ndarray:
        return self._encode(texts, "query: ")

    def encode_passages(self, texts: List[str]) -> np.ndarray:
        return self._encode(texts, "passage: ")

    def count_tokens(self, text: str) -> int:
        return len(text.split())
