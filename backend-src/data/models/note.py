from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class NoteMeta(BaseModel):
    path: str
    name: str
    size: int
    modified: float


class Note(BaseModel):
    path: str
    content: str
    modified: float


class NoteWrite(BaseModel):
    content: str


class NoteCreate(BaseModel):
    path: str
    content: str = ""


class NoteMove(BaseModel):
    new_path: str


class FolderCreate(BaseModel):
    path: str


class TreeNode(BaseModel):
    name: str
    path: str
    type: Literal["file", "dir"]
    children: list[TreeNode] = Field(default_factory=list)


TreeNode.model_rebuild()
