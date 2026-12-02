import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type DragEvent,
  type KeyboardEvent,
  type MouseEvent,
} from "react";
import type { TreeNode } from "../api/types";
import { baseName, parentDir } from "../lib/platform";
import { useApp } from "../state/AppContext";
import { FileIcon, FolderIcon } from "./Icons";

const EXPANDED_STORAGE_KEY = "amintire:expandedFolders";

function loadExpandedFolders(): Set<string> {
  try {
    const raw = window.localStorage.getItem(EXPANDED_STORAGE_KEY);
    if (!raw) return new Set<string>();
    const parsed = JSON.parse(raw) as unknown;
    if (Array.isArray(parsed)) {
      return new Set(parsed.filter((x): x is string => typeof x === "string"));
    }
  } catch {
    // ignore storage errors
  }
  return new Set<string>();
}

function saveExpandedFolders(set: Set<string>): void {
  try {
    window.localStorage.setItem(EXPANDED_STORAGE_KEY, JSON.stringify(Array.from(set)));
  } catch {
    // ignore storage errors
  }
}

function sortNodes(nodes: TreeNode[]): TreeNode[] {
  return [...nodes].sort((a, b) => {
    if (a.type !== b.type) {
      return a.type === "dir" ? -1 : 1;
    }
    return a.name.localeCompare(b.name, undefined, { sensitivity: "base" });
  });
}

function normalizePath(p: string): string {
  return p.replace(/^\.\//, "").replace(/^\/+/, "");
}

function ancestorDirs(path: string): string[] {
  const parts = path.split("/").filter(Boolean);
  const dirs: string[] = [];
  for (let i = 0; i < parts.length - 1; i += 1) {
    dirs.push(parts.slice(0, i + 1).join("/"));
  }
  return dirs;
}

interface ContextMenuState {
  node: TreeNode;
  x: number;
  y: number;
  confirmDelete: boolean;
}

interface InlineInputRowProps {
  kind: "file" | "dir";
  depth: number;
  initialValue?: string;
  placeholder: string;
  onConfirm: (value: string) => void;
  onCancel: () => void;
}

function InlineInputRow({
  kind,
  depth,
  initialValue = "",
  placeholder,
  onConfirm,
  onCancel,
}: InlineInputRowProps) {
  const [value, setValue] = useState(initialValue);
  const inputRef = useRef<HTMLInputElement>(null);
  const finishedRef = useRef(false);

  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.focus();
    if (initialValue) {
      const dotIdx = initialValue.lastIndexOf(".");
      el.setSelectionRange(0, dotIdx > 0 ? dotIdx : initialValue.length);
    }
  }, [initialValue]);

  const finishConfirm = () => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    const trimmed = value.trim();
    if (!trimmed) {
      onCancel();
      return;
    }
    onConfirm(trimmed);
  };

  const finishCancel = () => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    onCancel();
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      finishConfirm();
    } else if (e.key === "Escape") {
      e.preventDefault();
      finishCancel();
    }
  };

  return (
    <div className={`tree-inline-row${kind === "dir" ? " dir" : ""}`} style={{ paddingLeft: 8 + depth * 16 }}>
      <span className="chev" aria-hidden="true" />
      {kind === "dir" ? (
        <FolderIcon className="ico" />
      ) : (
        <FileIcon className="ico" />
      )}
      <input
        ref={inputRef}
        type="text"
        className="tree-inline-input"
        value={value}
        placeholder={placeholder}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        onBlur={finishCancel}
      />
    </div>
  );
}

export function FileTree() {
  const {
    tree,
    activePath,
    selectedFolder,
    gitStatus,
    newItemRequest,
    selectNote,
    setSelectedFolder,
    requestNewItem,
    clearNewItemRequest,
    createNote,
    createFolder,
    deleteNote,
    deleteFolder,
    moveNote,
    moveFolder,
  } = useApp();

  const [expanded, setExpanded] = useState<Set<string>>(() => loadExpandedFolders());
  const [renamingPath, setRenamingPath] = useState<string | null>(null);
  const [contextMenu, setContextMenu] = useState<ContextMenuState | null>(null);
  const [dropTargetPath, setDropTargetPath] = useState<string | null>(null);
  const [draggingPath, setDraggingPath] = useState<string | null>(null);
  const [draggingKind, setDraggingKind] = useState<"file" | "dir">("file");
  const menuRef = useRef<HTMLDivElement>(null);

  const expandAncestors = useCallback((folderPath: string) => {
    if (!folderPath) return;
    const parts = folderPath.split("/").filter(Boolean);
    setExpanded((prev) => {
      const next = new Set(prev);
      let changed = false;
      for (let i = 1; i <= parts.length; i += 1) {
        const sub = parts.slice(0, i).join("/");
        if (!next.has(sub)) {
          next.add(sub);
          changed = true;
        }
      }
      if (changed) {
        saveExpandedFolders(next);
        return next;
      }
      return prev;
    });
  }, []);

  // Auto-expand folders when a new item is requested inside a folder
  useEffect(() => {
    if (newItemRequest?.parentPath) {
      expandAncestors(newItemRequest.parentPath);
    }
  }, [newItemRequest, expandAncestors]);

  // Auto-expand ancestor folders of the active note
  useEffect(() => {
    if (!activePath) return;
    const dirs = ancestorDirs(activePath);
    if (dirs.length === 0) return;
    expandAncestors(dirs[dirs.length - 1]);
  }, [activePath, expandAncestors]);

  // Close context menu on outside click / Esc / scroll
  useEffect(() => {
    if (!contextMenu) return;
    const handlePointer = (e: globalThis.MouseEvent) => {
      const target = e.target as Node | null;
      if (menuRef.current && target && !menuRef.current.contains(target)) {
        setContextMenu(null);
      }
    };
    const handleKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") {
        setContextMenu(null);
      }
    };
    const handleDismiss = () => setContextMenu(null);

    document.addEventListener("mousedown", handlePointer);
    document.addEventListener("keydown", handleKey);
    window.addEventListener("blur", handleDismiss);
    return () => {
      document.removeEventListener("mousedown", handlePointer);
      document.removeEventListener("keydown", handleKey);
      window.removeEventListener("blur", handleDismiss);
    };
  }, [contextMenu]);

  const changedMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const ch of gitStatus?.changes ?? []) {
      map.set(normalizePath(ch.path), ch.status);
    }
    return map;
  }, [gitStatus]);

  const toggleFolder = (path: string) => {
    setSelectedFolder(path);
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(path)) {
        next.delete(path);
      } else {
        next.add(path);
      }
      saveExpandedFolders(next);
      return next;
    });
  };

  const handleConfirmNew = async (rawName: string) => {
    if (!newItemRequest) return;
    const { kind, parentPath } = newItemRequest;
    clearNewItemRequest();

    const cleaned = rawName.replace(/^\/+|\/+$/g, "");
    if (!cleaned) return;

    if (kind === "file") {
      const finalName = cleaned.toLowerCase().endsWith(".md") ? cleaned : `${cleaned}.md`;
      const fullPath = parentPath ? `${parentPath}/${finalName}` : finalName;
      await createNote(fullPath, "");
    } else {
      const fullPath = parentPath ? `${parentPath}/${cleaned}` : cleaned;
      const ok = await createFolder(fullPath);
      if (ok) {
        expandAncestors(fullPath);
      }
    }
  };

  const handleConfirmRename = async (
    oldPath: string,
    rawName: string,
    kind: "file" | "dir" = "file",
  ) => {
    setRenamingPath(null);
    const cleaned = rawName.replace(/^\/+|\/+$/g, "");
    if (!cleaned) return;

    const finalName =
      kind === "dir" || cleaned.toLowerCase().endsWith(".md") ? cleaned : `${cleaned}.md`;
    const dir = parentDir(oldPath);
    const newPath = dir ? `${dir}/${finalName}` : finalName;
    if (newPath === oldPath) return;
    if (kind === "dir") {
      if (await moveFolder(oldPath, newPath)) expandAncestors(newPath);
    } else {
      await moveNote(oldPath, newPath);
    }
  };

  const openContextMenu = (e: MouseEvent, node: TreeNode) => {
    e.preventDefault();
    e.stopPropagation();
    const menuWidth = 196;
    const menuHeight = 160;
    const x = Math.min(e.clientX, window.innerWidth - menuWidth - 8);
    const y = Math.min(e.clientY, window.innerHeight - menuHeight - 8);
    setContextMenu({
      node,
      x: Math.max(8, x),
      y: Math.max(8, y),
      confirmDelete: false,
    });
  };

  const handleDragStart = (e: DragEvent, node: TreeNode) => {
    e.stopPropagation();
    e.dataTransfer.setData("text/plain", node.path);
    e.dataTransfer.effectAllowed = "move";
    setDraggingPath(node.path);
    setDraggingKind(node.type);
  };

  const handleDragEnd = () => {
    setDraggingPath(null);
    setDropTargetPath(null);
  };

  const handleDropIntoFolder = async (e: DragEvent, targetFolder: string) => {
    e.preventDefault();
    e.stopPropagation();
    const sourcePath = e.dataTransfer.getData("text/plain") || draggingPath;
    const kind = draggingKind;
    setDropTargetPath(null);
    setDraggingPath(null);
    if (!sourcePath) return;

    const name = baseName(sourcePath);
    const newPath = targetFolder ? `${targetFolder}/${name}` : name;
    if (newPath === sourcePath) return;

    if (kind === "dir") {
      // A folder can't go inside itself (the backend refuses it too).
      if (targetFolder === sourcePath || targetFolder.startsWith(`${sourcePath}/`)) return;
      await moveFolder(sourcePath, newPath);
    } else {
      await moveNote(sourcePath, newPath);
    }
    if (targetFolder) {
      expandAncestors(targetFolder);
    }
  };

  const renderNodes = (nodes: TreeNode[], depth: number) => {
    const sorted = sortNodes(nodes);
    return sorted.map((node) => {
      const paddingLeft = 8 + depth * 16;

      if (node.type === "dir") {
        const isOpen = expanded.has(node.path);
        const isSelected = selectedFolder === node.path;
        const isDropTarget = dropTargetPath === node.path;
        const hasNewChild =
          newItemRequest !== null && newItemRequest.parentPath === node.path;

        return (
          <div key={node.path}>
            {renamingPath === node.path ? (
              <InlineInputRow
                key={`rename-${node.path}`}
                kind="dir"
                depth={depth}
                initialValue={node.name}
                placeholder="folder-name"
                onConfirm={(val) => void handleConfirmRename(node.path, val, "dir")}
                onCancel={() => setRenamingPath(null)}
              />
            ) : (
            <button
              type="button"
              draggable
              onDragStart={(e) => handleDragStart(e, node)}
              onDragEnd={handleDragEnd}
              className={`row dir${isSelected ? " selected-folder" : ""}${
                isDropTarget ? " drop-target" : ""
              }`}
              style={{ paddingLeft }}
              aria-expanded={isOpen}
              onClick={() => toggleFolder(node.path)}
              onContextMenu={(e) => openContextMenu(e, node)}
              onDragOver={(e) => {
                if (!draggingPath) return;
                e.preventDefault();
                e.stopPropagation();
                e.dataTransfer.dropEffect = "move";
                if (dropTargetPath !== node.path) {
                  setDropTargetPath(node.path);
                }
              }}
              onDragLeave={(e) => {
                e.stopPropagation();
                if (dropTargetPath === node.path) {
                  setDropTargetPath(null);
                }
              }}
              onDrop={(e) => void handleDropIntoFolder(e, node.path)}
            >
              <span className="chev" aria-hidden="true">
                {isOpen ? "▾" : "▸"}
              </span>
              <FolderIcon className="ico" />
              <span className="row-name">{node.name}</span>
            </button>
            )}

            {isOpen && (
              <div>
                {hasNewChild && newItemRequest && (
                  <InlineInputRow
                    key={`new-${newItemRequest.id}`}
                    kind={newItemRequest.kind}
                    depth={depth + 1}
                    placeholder={
                      newItemRequest.kind === "file" ? "note-name.md" : "folder-name"
                    }
                    onConfirm={(val) => void handleConfirmNew(val)}
                    onCancel={clearNewItemRequest}
                  />
                )}
                {renderNodes(node.children, depth + 1)}
              </div>
            )}
          </div>
        );
      }

      if (renamingPath === node.path) {
        return (
          <InlineInputRow
            key={`rename-${node.path}`}
            kind="file"
            depth={depth}
            initialValue={node.name}
            placeholder="note-name.md"
            onConfirm={(val) => void handleConfirmRename(node.path, val)}
            onCancel={() => setRenamingPath(null)}
          />
        );
      }

      const isActive = activePath === node.path;
      const gitChangeStatus = changedMap.get(normalizePath(node.path));

      return (
        <button
          key={node.path}
          type="button"
          className={`row${isActive ? " active" : ""}`}
          style={{ paddingLeft }}
          draggable
          onClick={() => selectNote(node.path)}
          onContextMenu={(e) => openContextMenu(e, node)}
          onDragStart={(e) => handleDragStart(e, node)}
          onDragEnd={handleDragEnd}
          title={node.path}
        >
          <span className="chev" aria-hidden="true" />
          <FileIcon className="ico" />
          <span className="row-name">{node.name}</span>
          {gitChangeStatus && (
            <span className="badge" title={`Git status: ${gitChangeStatus}`} aria-label="Modified">
              ●
            </span>
          )}
        </button>
      );
    });
  };

  const rootChildren = tree?.children ?? [];
  const hasNewAtRoot = newItemRequest !== null && newItemRequest.parentPath === "";

  return (
    <>
      <nav
        className={`tree${dropTargetPath === "" ? " drop-target-root" : ""}`}
        aria-label="Memories tree"
        onClick={(e) => {
          if (e.target === e.currentTarget) {
            setSelectedFolder("");
          }
        }}
        onDragOver={(e) => {
          if (!draggingPath) return;
          e.preventDefault();
          e.dataTransfer.dropEffect = "move";
          if (dropTargetPath !== "") {
            setDropTargetPath("");
          }
        }}
        onDragLeave={(e) => {
          if (e.target === e.currentTarget && dropTargetPath === "") {
            setDropTargetPath(null);
          }
        }}
        onDrop={(e) => void handleDropIntoFolder(e, "")}
      >
        {hasNewAtRoot && newItemRequest && (
          <InlineInputRow
            key={`new-${newItemRequest.id}`}
            kind={newItemRequest.kind}
            depth={0}
            placeholder={newItemRequest.kind === "file" ? "note-name.md" : "folder-name"}
            onConfirm={(val) => void handleConfirmNew(val)}
            onCancel={clearNewItemRequest}
          />
        )}

        {rootChildren.length > 0 ? (
          renderNodes(rootChildren, 0)
        ) : !hasNewAtRoot ? (
          <div className="tree-empty">
            No memories yet. Create a folder for an agent or add a new note.
          </div>
        ) : null}
      </nav>

      {contextMenu && (
        <div
          ref={menuRef}
          className="ctx-menu"
          role="menu"
          style={{ left: contextMenu.x, top: contextMenu.y }}
        >
          <button
            type="button"
            role="menuitem"
            className="ctx-item"
            onClick={() => {
              const targetDir =
                contextMenu.node.type === "dir"
                  ? contextMenu.node.path
                  : parentDir(contextMenu.node.path);
              setContextMenu(null);
              requestNewItem("file", targetDir);
            }}
          >
            New note here
          </button>
          <button
            type="button"
            role="menuitem"
            className="ctx-item"
            onClick={() => {
              const targetDir =
                contextMenu.node.type === "dir"
                  ? contextMenu.node.path
                  : parentDir(contextMenu.node.path);
              setContextMenu(null);
              requestNewItem("dir", targetDir);
            }}
          >
            New folder here
          </button>

          <button
            type="button"
            role="menuitem"
            className="ctx-item"
            onClick={() => {
              const targetPath = contextMenu.node.path;
              setContextMenu(null);
              setRenamingPath(targetPath);
            }}
          >
            Rename
          </button>

          <div className="ctx-sep" />

          {!contextMenu.confirmDelete ? (
            <button
              type="button"
              role="menuitem"
              className="ctx-item danger"
              onClick={() =>
                setContextMenu((prev) => (prev ? { ...prev, confirmDelete: true } : prev))
              }
            >
              Delete
            </button>
          ) : (
            <div className="ctx-confirm">
              <div className="ctx-confirm-label">
                {contextMenu.node.type === "dir"
                  ? `Move “${contextMenu.node.name}” and everything in it to the Trash?`
                  : `Move “${contextMenu.node.name}” to the Trash?`}
              </div>
              <div className="ctx-confirm-actions">
                <button
                  type="button"
                  className="ctx-confirm-btn"
                  onClick={() => setContextMenu(null)}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className="ctx-confirm-btn danger"
                  onClick={() => {
                    const target = contextMenu.node;
                    setContextMenu(null);
                    if (target.type === "dir") {
                      void deleteFolder(target.path);
                    } else {
                      void deleteNote(target.path);
                    }
                  }}
                >
                  Delete
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
}
