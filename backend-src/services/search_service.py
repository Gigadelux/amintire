from __future__ import annotations

from pathlib import Path
from typing import Literal

from core.logging import get_logger
from data.models.search import SearchHit, SearchResponse
from data.repository.qmd_repository import QmdRepository
from data.repository.vector_repository import VectorStore
from services.indexing_service import IndexingService

logger = get_logger(__name__)


def rrf(rank_lists: list[list[str]], k: int = 60) -> dict[str, float]:
    """Reciprocal Rank Fusion over one or more ranked document ID lists."""
    scores: dict[str, float] = {}
    for ranked in rank_lists:
        seen: set[str] = set()
        rank = 0
        for item in ranked:
            if item in seen:
                continue
            seen.add(item)
            rank += 1
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return scores


class SearchService:
    """Hybrid local search fusing qmd BM25 and Milvus vector hits via RRF."""

    def __init__(
        self,
        indexing: IndexingService,
        vector_repo: VectorStore,
        qmd_repo: QmdRepository,
        min_score: float = 0.5,
        relative_window: float = 0.08,
    ) -> None:
        self._min_score = min_score
        self._relative_window = relative_window
        self._indexing = indexing
        self._vector_repo = vector_repo
        self._qmd_repo = qmd_repo

    def search(
        self,
        query: str,
        limit: int = 10,
        folder: str | None = None,
    ) -> SearchResponse:
        q = query.strip()
        qmd_ok = self._qmd_repo.available()

        if not q or limit <= 0:
            vector_ok = self._indexing.embedder_available()
            return SearchResponse(
                query=query,
                hits=[],
                engines={"bm25": qmd_ok, "vector": vector_ok},
            )

        folder_clean = folder.strip().replace("\\", "/").strip("/") if folder else ""
        prefix = f"{folder_clean}/" if folder_clean else None

        # Vector engine
        vector_ok = False
        vector_best: dict[str, tuple[float, str, str]] = {}
        try:
            query_vec = self._indexing.embed_query(q)
            vector_ok = True
            raw_chunks = self._vector_repo.search(
                query_vec,
                limit=max(limit * 4, 20),
                path_prefix=prefix,
            )
            for chunk in raw_chunks:
                path = chunk["path"]
                score = float(chunk["score"])
                prev = vector_best.get(path)
                if prev is None or score > prev[0]:
                    title = chunk.get("heading") or Path(path).stem
                    snippet = str(chunk.get("text", ""))[:240]
                    vector_best[path] = (score, title, snippet)
        except Exception as exc:
            logger.warning("Vector search failed: %s", exc)
            vector_ok = False

        # Small embedding models squeeze cosine scores into a narrow band, so a
        # fixed cutoff alone is unreliable: keep hits above an absolute floor
        # *and* close to the best hit, otherwise every note "matches".
        if vector_best:
            top = max(v[0] for v in vector_best.values())
            floor = max(self._min_score, top - self._relative_window)
            vector_best = {p: v for p, v in vector_best.items() if v[0] >= floor}

        vector_ranked = [
            path
            for path, _ in sorted(
                vector_best.items(),
                key=lambda item: (-item[1][0], item[0]),
            )
        ]

        # BM25 engine (qmd)
        bm25_ranked: list[str] = []
        bm25_meta: dict[str, tuple[str, str]] = {}
        if qmd_ok:
            raw_bm25 = self._qmd_repo.search(q, limit=max(limit * 3, 20))
            for item in raw_bm25:
                path = item["path"]
                if prefix and not path.startswith(prefix):
                    continue
                if path not in bm25_meta:
                    bm25_ranked.append(path)
                    bm25_meta[path] = (
                        str(item.get("title") or Path(path).stem),
                        str(item.get("snippet", "")),
                    )

        fused = rrf([bm25_ranked, vector_ranked], k=60)
        ordered_paths = sorted(fused.keys(), key=lambda p: (-fused[p], p))[:limit]

        hits: list[SearchHit] = []
        for path in ordered_paths:
            sources: list[Literal["bm25", "vector"]] = []
            if path in bm25_meta:
                sources.append("bm25")
            if path in vector_best:
                sources.append("vector")

            v_meta = vector_best.get(path)
            b_meta = bm25_meta.get(path)

            title = (
                (v_meta[1] if v_meta and v_meta[1] else None)
                or (b_meta[0] if b_meta and b_meta[0] else None)
                or Path(path).stem
            )
            snippet = (
                (b_meta[1] if b_meta and b_meta[1] else None)
                or (v_meta[2] if v_meta and v_meta[2] else None)
                or ""
            )

            hits.append(
                SearchHit(
                    path=path,
                    title=title,
                    snippet=snippet,
                    score=fused[path],
                    sources=sources,
                )
            )

        return SearchResponse(
            query=query,
            hits=hits,
            engines={"bm25": qmd_ok, "vector": vector_ok},
        )
