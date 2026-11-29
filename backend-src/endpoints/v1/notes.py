from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from core.container import Container, get_container
from core.paths import safe_resolve
from data.models.note import Note, NoteCreate, NoteMeta, NoteMove, NoteWrite

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("", response_model=list[NoteMeta])
def list_notes(container: Container = Depends(get_container)) -> list[NoteMeta]:
    return container.require_fs().list_notes()


@router.get("/content", response_model=Note)
def get_note_content(
    path: str = Query(...),
    container: Container = Depends(get_container),
) -> Note:
    return container.require_fs().read(path)


@router.put("/content", response_model=NoteMeta)
def update_note_content(
    payload: NoteWrite,
    background_tasks: BackgroundTasks,
    path: str = Query(...),
    container: Container = Depends(get_container),
) -> NoteMeta:
    meta = container.require_fs().write(path, payload.content)
    if container.indexing_service is not None and container.start_services:
        background_tasks.add_task(container.indexing_service.reindex_file, meta.path)
    return meta


@router.post("", response_model=NoteMeta)
def create_note(
    payload: NoteCreate,
    background_tasks: BackgroundTasks,
    container: Container = Depends(get_container),
) -> NoteMeta:
    meta = container.require_fs().create(payload.path, payload.content)
    if container.indexing_service is not None and container.start_services:
        background_tasks.add_task(container.indexing_service.reindex_file, meta.path)
    return meta


@router.delete("")
def delete_note(
    background_tasks: BackgroundTasks,
    path: str = Query(...),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    fs = container.require_fs()
    norm_path = safe_resolve(fs.vault, path).relative_to(fs.vault).as_posix()
    fs.delete(path)
    if container.indexing_service is not None and container.start_services:
        background_tasks.add_task(container.indexing_service.remove_file, norm_path)
    return {"deleted": norm_path}


@router.post("/move", response_model=NoteMeta)
def move_note(
    payload: NoteMove,
    background_tasks: BackgroundTasks,
    path: str = Query(...),
    container: Container = Depends(get_container),
) -> NoteMeta:
    fs = container.require_fs()
    old_norm = safe_resolve(fs.vault, path).relative_to(fs.vault).as_posix()
    meta = fs.move(path, payload.new_path)
    if container.indexing_service is not None and container.start_services:
        background_tasks.add_task(container.indexing_service.remove_file, old_norm)
        background_tasks.add_task(container.indexing_service.reindex_file, meta.path)
    return meta
