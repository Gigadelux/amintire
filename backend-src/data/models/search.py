from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SearchHit(BaseModel):
    path: str
    title: str
    snippet: str
    score: float
    sources: list[Literal["bm25", "vector"]] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    hits: list[SearchHit] = Field(default_factory=list)
    engines: dict[str, bool] = Field(default_factory=dict)
