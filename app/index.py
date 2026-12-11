"""Vector store + keyword index over the chunks, and hybrid search.

Dense: fastembed (ONNX, no PyTorch) with BAAI/bge-small-en-v1.5, stored in a
FAISS inner-product index over normalised vectors (= cosine similarity).
At 130-odd chunks a flat index is exact and takes microseconds; anything
fancier (IVF, HNSW) would only add approximation error.

Sparse: BM25 over the same chunk text. Embeddings are good at meaning but
weak at exact tokens - "Table A.1.1", "k-NN", "0.45", "lasso" - which is
precisely what people type when they ask about a table or figure.

The two rankings are merged with reciprocal rank fusion (RRF), which needs no
score calibration between the two very different scales.
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from app.config import settings
from app.ingest.chunker import Chunk, load_chunks, save_chunks

_TOKEN = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*")
_STOP = set("""a an the of to in on for and or is are was be by with as at it its this that what which
how why does do did can from into than then there their them they we you your i not no yes""".split())
_LABEL = re.compile(r"\b(table|figure|fig\.?|equation|eq\.?)\s*([a-z]?\d*\.\d+(?:\.\d+)?)", re.I)


def tokenize(text: str) -> list[str]:
    toks = _TOKEN.findall(text.lower())
    return [t for t in toks if t not in _STOP]


@dataclass
class Hit:
    chunk: Chunk
    score: float        # fused RRF score (for ranking)
    cosine: float       # dense similarity (for the "is this in the book at all" check)


class _Embedder:
    _lock = threading.Lock()
    _model = None

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._model is None:
                from fastembed import TextEmbedding
                cls._model = TextEmbedding(model_name=settings.embed_model)
            return cls._model

    @classmethod
    def embed(cls, texts: list[str], query: bool = False) -> np.ndarray:
        model = cls.get()
        if query:
            vecs = list(model.query_embed(texts))
        else:
            vecs = list(model.passage_embed(texts))
        arr = np.asarray(vecs, dtype="float32")
        faiss.normalize_L2(arr)
        return arr


# Bump when what is saved changes, so an old index is rebuilt on start.
# 2: table and figure chunks carry highlight marks.
INDEX_FORMAT = 2


class BookIndex:
    def __init__(self, chunks: list[Chunk], vectors: np.ndarray):
        self.chunks = chunks
        self.faiss = faiss.IndexFlatIP(vectors.shape[1])
        self.faiss.add(vectors)
        self.bm25 = BM25Okapi([tokenize(c.embed_text) for c in chunks])
        self.by_label = {c.label.lower(): c for c in chunks if c.label}

    # ------------------------------------------------------------ build/load
    @classmethod
    def build(cls, chunks: list[Chunk], out_dir: Path) -> "BookIndex":
        out_dir.mkdir(parents=True, exist_ok=True)
        vectors = _Embedder.embed([c.embed_text for c in chunks])
        save_chunks(chunks, out_dir / "chunks.json")
        np.save(out_dir / "vectors.npy", vectors)
        (out_dir / "meta.json").write_text(json.dumps({
            "format": INDEX_FORMAT, "embed_model": settings.embed_model, "chunks": len(chunks), "dim": int(vectors.shape[1]),
        }, indent=1))
        return cls(chunks, vectors)

    @staticmethod
    def is_current(out_dir: Path) -> bool:
        """False when there is no saved index, or it was saved by an older
        version (e.g. before chunks carried highlight marks): rebuild then."""
        try:
            meta = json.loads((out_dir / "meta.json").read_text())
        except (OSError, ValueError):
            return False
        return meta.get("format") == INDEX_FORMAT

    @classmethod
    def load(cls, out_dir: Path) -> "BookIndex":
        meta = json.loads((out_dir / "meta.json").read_text())
        if meta.get("embed_model") != settings.embed_model:
            raise RuntimeError(f"index was built with {meta.get('embed_model')}, settings say {settings.embed_model}; rebuild it")
        chunks = load_chunks(out_dir / "chunks.json")
        vectors = np.load(out_dir / "vectors.npy")
        return cls(chunks, vectors)

    # ------------------------------------------------------------ search
    def search(self, question: str, k: int | None = None) -> list[Hit]:
        k = k or settings.top_k
        n = len(self.chunks)
        depth = min(n, 30)

        qv = _Embedder.embed([question], query=True)
        cos, idx = self.faiss.search(qv, n)
        cosine = {int(i): float(s) for i, s in zip(idx[0], cos[0])}
        dense_rank = [int(i) for i in idx[0][:depth]]

        bm = self.bm25.get_scores(tokenize(question))
        sparse_rank = [int(i) for i in np.argsort(-bm)[:depth] if bm[i] > 0]

        # Reciprocal rank fusion. k=60 is the value from the original paper;
        # it keeps one ranker's #1 from completely dominating.
        fused: dict[int, float] = {}
        for ranking in (dense_rank, sparse_rank):
            for r, i in enumerate(ranking):
                fused[i] = fused.get(i, 0.0) + 1.0 / (60 + r)

        # Someone who names "Table 3.5.1" wants that exact table.
        for kind, num in _LABEL.findall(question):
            kind = {"fig": "figure", "fig.": "figure", "eq": "equation", "eq.": "equation"}.get(kind.lower(), kind.lower())
            c = self.by_label.get(f"{kind} {num}".lower())
            if c is not None:
                i = self.chunks.index(c)
                fused[i] = fused.get(i, 0.0) + 1.0

        order = sorted(fused, key=fused.get, reverse=True)[:k]
        return [Hit(self.chunks[i], fused[i], cosine.get(i, 0.0)) for i in order]

    def get(self, label: str) -> Chunk | None:
        return self.by_label.get(label.lower())
