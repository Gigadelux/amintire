from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from core.container import Container, get_container
from data.models.note import FolderCreate, NoteMove, TreeNode

router = APIRouter(tags=["tree"])


@router.get("/tree", response_model=TreeNode)
def get_tree(container: Container = Depends(get_container)) -> TreeNode:
    return container.require_fs().tree()


@router.post("/folders")
def create_folder(
    payload: FolderCreate,
    container: Container = Depends(get_container),
) -> dict[str, str]:
    created = container.require_fs().mkdir(payload.path)
    return {"path": created}


@router.delete("/folders")
def delete_folder(
    background_tasks: BackgroundTasks,
    path: str = Query(...),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    """Delete a folder with its contents (moved to the system trash when available)."""
    fs = container.require_fs()
    try:
        fs.delete_dir(path)
    except NotADirectoryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if container.indexing_service is not None and container.start_services:
        background_tasks.add_task(container.indexing_service.reindex_all)
    return {"deleted": path}


@router.post("/folders/move")
def move_folder(
    payload: NoteMove,
    background_tasks: BackgroundTasks,
    path: str = Query(...),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    """Rename or move a folder. Every note inside changes path, so resync the
    whole index (reindex_all diffs by path + hash, only touched files cost)."""
    new_path = container.require_fs().move_dir(path, payload.new_path)
    if container.indexing_service is not None and container.start_services:
        background_tasks.add_task(container.indexing_service.reindex_all)
    return {"path": new_path}
