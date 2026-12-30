"""BM25 keyword retrieval over the operational knowledge base."""
from __future__ import annotations
import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone

from app.knowledge.docs import DOCS
from app.schemas import Citation


@dataclass
class Chunk:
    doc_id: str
    title: str
    section: str
    version: str
    effective_date: datetime
    precedence: int
    text: str

    @property
    def citation(self) -> Citation:
        return Citation(
            doc_id=self.doc_id, title=self.title, section=self.section,
            version=self.version, effective_date=self.effective_date,
            quote=self.text[:200],
        )


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _build_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []
    for d in DOCS:
        eff = datetime.combine(d["effective_date"], datetime.min.time(), tzinfo=timezone.utc)
        for sec in d["sections"]:
            chunks.append(Chunk(
                doc_id=d["doc_id"], title=d["title"], section=sec["section"],
                version=d["version"], effective_date=eff,
                precedence=d.get("precedence", 0), text=sec["content"],
            ))
    return chunks


CHUNKS = _build_chunks()


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.docs = [_tokenize(c.text + " " + c.title + " " + c.section) for c in chunks]
        self.N = len(self.docs)
        self.avgdl = sum(len(d) for d in self.docs) / max(1, self.N)
        self.df: Counter[str] = Counter()
        for d in self.docs:
            for tok in set(d):
                self.df[tok] += 1
        self.idf = {
            t: math.log(1 + (self.N - n + 0.5) / (n + 0.5))
            for t, n in self.df.items()
        }

    def score(self, query: str) -> list[tuple[float, Chunk]]:
        q_tokens = _tokenize(query)
        scored: list[tuple[float, Chunk]] = []
        for i, doc in enumerate(self.docs):
            tf = Counter(doc)
            dl = len(doc)
            s = 0.0
            for t in q_tokens:
                if t not in tf:
                    continue
                idf = self.idf.get(t, 0.0)
                f = tf[t]
                denom = f + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                s += idf * (f * (self.k1 + 1)) / denom
            if s > 0:
                scored.append((s, self.chunks[i]))
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored


_INDEX = BM25(CHUNKS)


def search(query: str, top_k: int = 3) -> list[tuple[float, Chunk]]:
    return _INDEX.score(query)[:top_k]
