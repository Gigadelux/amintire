import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getNoteContent, saveNoteContent } from "../api/client";
import { useApp } from "../state/AppContext";
import { MarkdownEditor } from "./MarkdownEditor";
import { Preview } from "./Preview";

type ViewMode = "edit" | "split" | "preview";
type SaveState = "saved" | "unsaved" | "saving" | "error";

const VIEW_MODE_KEY = "amintire:viewMode";

function loadViewMode(): ViewMode {
  try {
    const val = window.localStorage.getItem(VIEW_MODE_KEY);
    if (val === "edit" || val === "split" || val === "preview") {
      return val;
    }
  } catch {
    // ignore storage errors
  }
  return "split";
}

function saveViewMode(mode: ViewMode): void {
  try {
    window.localStorage.setItem(VIEW_MODE_KEY, mode);
  } catch {
    // ignore storage errors
  }
}

export function EditorPane() {
  const { activePath, refreshGitStatus, refreshVault, addToast } = useApp();
  const [viewMode, setViewMode] = useState<ViewMode>(() => loadViewMode());
  const [content, setContent] = useState("");
  const [docKey, setDocKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [saveState, setSaveState] = useState<SaveState>("saved");

  const saveTimerRef = useRef<number | null>(null);
  const pendingRef = useRef<{ path: string; content: string } | null>(null);
  const loadSeqRef = useRef(0);
  const activePathRef = useRef<string | null>(activePath);
  const loadedPathRef = useRef<string | null>(null);
  activePathRef.current = activePath;

  const setMode = (mode: ViewMode) => {
    setViewMode(mode);
    saveViewMode(mode);
  };

  const flushSave = useCallback(async () => {
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    const pending = pendingRef.current;
    if (!pending) return;
    pendingRef.current = null;

    const { path, content: nextContent } = pending;
    if (activePathRef.current === path) {
      setSaveState("saving");
    }

    try {
      await saveNoteContent(path, nextContent);
      if (activePathRef.current === path && !pendingRef.current) {
        setSaveState("saved");
      }
      void refreshGitStatus();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        void refreshVault();
        return;
      }
      if (activePathRef.current === path) {
        setSaveState("error");
      }
      const msg = err instanceof Error ? err.message : "Could not save note";
      addToast("error", msg);
    }
  }, [addToast, refreshGitStatus, refreshVault]);

  // Flush pending save before switching notes or unmounting
  useEffect(() => {
    return () => {
      if (pendingRef.current) {
        void flushSave();
      }
    };
  }, [flushSave]);

  // Load note content when activePath changes
  useEffect(() => {
    // If previous note had unsaved edits, flush them before switching
    if (pendingRef.current && pendingRef.current.path !== activePath) {
      void flushSave();
    }

    loadedPathRef.current = null;

    if (!activePath) {
      setContent("");
      setDocKey("");
      setLoading(false);
      setSaveState("saved");
      return;
    }

    const seq = ++loadSeqRef.current;
    setLoading(true);
    setSaveState("saved");

    getNoteContent(activePath)
      .then((note) => {
        if (loadSeqRef.current !== seq) return;
        loadedPathRef.current = activePath;
        setContent(note.content);
        setDocKey(`${activePath}:${seq}`);
        setSaveState("saved");
      })
      .catch((err) => {
        if (loadSeqRef.current !== seq) return;
        if (err instanceof ApiError && err.status === 409) {
          void refreshVault();
          return;
        }
        const msg = err instanceof Error ? err.message : "Could not load note";
        addToast("error", msg);
        loadedPathRef.current = activePath;
        setContent("");
        setDocKey(`${activePath}:${seq}`);
      })
      .finally(() => {
        if (loadSeqRef.current === seq) {
          setLoading(false);
        }
      });
  }, [activePath, addToast, flushSave, refreshVault]);

  const handleChange = useCallback(
    (nextContent: string) => {
      const path = activePathRef.current;
      if (!path || loadedPathRef.current !== path) return;
      setContent(nextContent);
      setSaveState("unsaved");
      pendingRef.current = { path, content: nextContent };

      if (saveTimerRef.current !== null) {
        window.clearTimeout(saveTimerRef.current);
      }
      saveTimerRef.current = window.setTimeout(() => {
        void flushSave();
      }, 600);
    },
    [flushSave],
  );

  // Global Cmd/Ctrl+S while a note is open (covers Preview mode & editor header focus)
  useEffect(() => {
    if (!activePath) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "s") {
        e.preventDefault();
        void flushSave();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activePath, flushSave]);

  if (!activePath) {
    return (
      <main className="main" style={{ gridTemplateRows: "1fr" }}>
        <div className="editor-empty">
          <img src="/logo.svg" alt="" />
          <p className="editor-empty-title">Select a memory or create a new one</p>
          <div className="kbd-hints">
            <span className="kbd-hint">
              <span className="kbd">⌘N</span> New note
            </span>
            <span className="kbd-hint">
              <span className="kbd">⌘P</span> Quick open
            </span>
            <span className="kbd-hint">
              <span className="kbd">⇧⌘F</span> Search
            </span>
            <span className="kbd-hint">
              <span className="kbd">⌘S</span> Save
            </span>
          </div>
        </div>
      </main>
    );
  }

  const pathParts = activePath.split("/");
  const fileName = pathParts[pathParts.length - 1];
  const folders = pathParts.slice(0, -1);

  const saveLabel =
    loading
      ? "loading…"
      : saveState === "saving"
        ? "saving…"
        : saveState === "unsaved"
          ? "unsaved"
          : saveState === "error"
            ? "save failed"
            : "saved";

  const saveClass =
    saveState === "unsaved"
      ? "saved unsaved"
      : saveState === "error"
        ? "saved error"
        : "saved";

  return (
    <main className="main">
      <div className="editor-head">
        <span className="crumbs" title={activePath}>
          {folders.length > 0 && `${folders.join(" / ")} / `}
          <b>{fileName}</b>
        </span>
        <span className={saveClass}>· {saveLabel}</span>
        <span className="spacer" />
        <div className="seg" role="group" aria-label="Editor view mode">
          <button
            type="button"
            className={viewMode === "edit" ? "on" : undefined}
            aria-pressed={viewMode === "edit"}
            onClick={() => setMode("edit")}
          >
            Edit
          </button>
          <button
            type="button"
            className={viewMode === "split" ? "on" : undefined}
            aria-pressed={viewMode === "split"}
            onClick={() => setMode("split")}
          >
            Split
          </button>
          <button
            type="button"
            className={viewMode === "preview" ? "on" : undefined}
            aria-pressed={viewMode === "preview"}
            onClick={() => setMode("preview")}
          >
            Preview
          </button>
        </div>
      </div>

      <div className={`panes${viewMode !== "split" ? " panes--single" : ""}`}>
        <div
          className={`pane pane--editor${viewMode === "preview" ? " pane--hidden" : ""}`}
        >
          <MarkdownEditor
            docKey={docKey}
            initialContent={content}
            onChange={handleChange}
            onSaveNow={() => void flushSave()}
          />
        </div>

        {viewMode !== "edit" && (
          <div className="pane pane--preview">
            <Preview content={content} />
          </div>
        )}
      </div>
    </main>
  );
}
