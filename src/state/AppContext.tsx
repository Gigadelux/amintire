import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import * as api from "../api/client";
import { ApiError } from "../api/client";
import type { GitStatus, HealthInfo, NoteMeta, TreeNode, VaultInfo } from "../api/types";
import { parentDir, pickDirectory } from "../lib/platform";

export type ToastKind = "success" | "warning" | "error" | "info";

export interface ToastItem {
  id: string;
  kind: ToastKind;
  text: string;
}

export interface NewItemRequest {
  id: number;
  kind: "file" | "dir";
  parentPath: string;
}

export type SidebarTab = "files" | "search";

interface AppContextValue {
  bootState: "booting" | "ready";
  health: HealthInfo | null;
  healthOk: boolean;
  vault: VaultInfo | null;
  recentVaults: string[];
  tree: TreeNode | null;
  notes: NoteMeta[];
  activePath: string | null;
  selectedFolder: string;
  gitStatus: GitStatus | null;
  sidebarTab: SidebarTab;
  searchFocusTick: number;
  newItemRequest: NewItemRequest | null;
  toasts: ToastItem[];
  isOpeningVault: boolean;
  addToast: (kind: ToastKind, text: string) => void;
  dismissToast: (id: string) => void;
  openVault: (path: string) => Promise<void>;
  pickAndOpenVault: () => Promise<void>;
  refreshVault: () => Promise<void>;
  refreshTreeAndNotes: () => Promise<void>;
  refreshGitStatus: () => Promise<void>;
  reindexVault: () => Promise<void>;
  selectNote: (path: string | null) => void;
  setSelectedFolder: (path: string) => void;
  setSidebarTab: (tab: SidebarTab) => void;
  focusSearch: () => void;
  requestNewItem: (kind: "file" | "dir", parentPath?: string) => void;
  clearNewItemRequest: () => void;
  createNote: (path: string, content?: string) => Promise<NoteMeta | null>;
  createFolder: (path: string) => Promise<boolean>;
  deleteNote: (path: string) => Promise<boolean>;
  deleteFolder: (path: string) => Promise<boolean>;
  moveNote: (oldPath: string, newPath: string) => Promise<NoteMeta | null>;
  moveFolder: (oldPath: string, newPath: string) => Promise<boolean>;
  setGitStatusDirect: (status: GitStatus) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [bootState, setBootState] = useState<"booting" | "ready">("booting");
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [healthOk, setHealthOk] = useState(false);
  const [vault, setVault] = useState<VaultInfo | null>(null);
  const [recentVaults, setRecentVaults] = useState<string[]>([]);
  const [tree, setTree] = useState<TreeNode | null>(null);
  const [notes, setNotes] = useState<NoteMeta[]>([]);
  const [activePath, setActivePath] = useState<string | null>(null);
  const [selectedFolder, setSelectedFolder] = useState<string>("");
  const [gitStatus, setGitStatus] = useState<GitStatus | null>(null);
  const [sidebarTab, setSidebarTab] = useState<SidebarTab>("files");
  const [searchFocusTick, setSearchFocusTick] = useState(0);
  const [newItemRequest, setNewItemRequest] = useState<NewItemRequest | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [isOpeningVault, setIsOpeningVault] = useState(false);

  const toastTimers = useRef<Map<string, number>>(new Map());
  const reqSeq = useRef(0);
  const selectedFolderRef = useRef(selectedFolder);
  selectedFolderRef.current = selectedFolder;

  const dismissToast = useCallback((id: string) => {
    const timer = toastTimers.current.get(id);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      toastTimers.current.delete(id);
    }
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (kind: ToastKind, text: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      setToasts((prev) => [...prev.slice(-4), { id, kind, text }]);
      const timer = window.setTimeout(() => {
        dismissToast(id);
      }, 4000);
      toastTimers.current.set(id, timer);
    },
    [dismissToast],
  );

  useEffect(() => {
    const timers = toastTimers.current;
    return () => {
      timers.forEach((timer) => window.clearTimeout(timer));
      timers.clear();
    };
  }, []);

  const handleVaultError = useCallback((err: unknown): boolean => {
    if (err instanceof ApiError && err.status === 409) {
      setVault(null);
      setTree(null);
      setNotes([]);
      setGitStatus(null);
      setActivePath(null);
      return true;
    }
    return false;
  }, []);

  const refreshRecent = useCallback(async () => {
    try {
      const list = await api.getRecentVaults();
      setRecentVaults(list);
    } catch {
      // non-fatal
    }
  }, []);

  const refreshVault = useCallback(async () => {
    try {
      const info = await api.getVault();
      setVault(info);
    } catch (err) {
      handleVaultError(err);
    }
  }, [handleVaultError]);

  const refreshTreeAndNotes = useCallback(async () => {
    try {
      const [nextTree, nextNotes] = await Promise.all([api.getTree(), api.listNotes()]);
      setTree(nextTree);
      setNotes(nextNotes);
    } catch (err) {
      handleVaultError(err);
    }
  }, [handleVaultError]);

  const refreshGitStatus = useCallback(async () => {
    try {
      const status = await api.getGitStatus();
      setGitStatus(status);
    } catch (err) {
      handleVaultError(err);
    }
  }, [handleVaultError]);

  // Initial boot polling (/health every 500ms until backend is up)
  useEffect(() => {
    if (bootState !== "booting") return;
    let cancelled = false;
    let timerId: number | undefined;

    const poll = async () => {
      try {
        const info = await api.getHealth();
        if (cancelled) return;
        setHealth(info);
        setHealthOk(true);

        const [vaultResult, recentResult] = await Promise.allSettled([
          api.getVault(),
          api.getRecentVaults(),
        ]);
        if (cancelled) return;

        if (vaultResult.status === "fulfilled") {
          setVault(vaultResult.value);
        } else {
          setVault(null);
        }
        if (recentResult.status === "fulfilled") {
          setRecentVaults(recentResult.value);
        }
        setBootState("ready");
      } catch {
        if (!cancelled) {
          timerId = window.setTimeout(poll, 500);
        }
      }
    };

    poll();

    return () => {
      cancelled = true;
      if (timerId !== undefined) {
        window.clearTimeout(timerId);
      }
    };
  }, [bootState]);

  // Ongoing /health check every 5s once booted
  useEffect(() => {
    if (bootState !== "ready") return;
    const id = window.setInterval(async () => {
      try {
        const info = await api.getHealth();
        setHealth(info);
        setHealthOk(true);
      } catch {
        setHealthOk(false);
      }
    }, 5000);
    return () => window.clearInterval(id);
  }, [bootState]);

  const hasOpenVault = Boolean(vault?.path && vault.initialized);

  // Load vault data when vault path opens/changes
  useEffect(() => {
    if (bootState !== "ready" || !hasOpenVault) return;
    void refreshTreeAndNotes();
    void refreshGitStatus();
  }, [bootState, hasOpenVault, vault?.path, refreshTreeAndNotes, refreshGitStatus]);

  // Poll /git/status every 3s when vault is open
  useEffect(() => {
    if (bootState !== "ready" || !hasOpenVault) return;
    const id = window.setInterval(() => {
      void refreshGitStatus();
    }, 3000);
    return () => window.clearInterval(id);
  }, [bootState, hasOpenVault, refreshGitStatus]);

  // Poll /vault every 4s for index status when vault is open
  useEffect(() => {
    if (bootState !== "ready" || !hasOpenVault) return;
    const id = window.setInterval(() => {
      void refreshVault();
    }, 4000);
    return () => window.clearInterval(id);
  }, [bootState, hasOpenVault, refreshVault]);

  const openVault = useCallback(
    async (path: string) => {
      setIsOpeningVault(true);
      try {
        const info = await api.openVault(path, true);
        setVault(info);
        setActivePath(null);
        setSelectedFolder("");
        setSidebarTab("files");
        await Promise.all([refreshRecent(), refreshTreeAndNotes(), refreshGitStatus()]);
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Could not open folder";
        addToast("error", msg);
      } finally {
        setIsOpeningVault(false);
      }
    },
    [addToast, refreshGitStatus, refreshRecent, refreshTreeAndNotes],
  );

  const pickAndOpenVault = useCallback(async () => {
    try {
      const path = await pickDirectory("Choose your memory folder");
      if (path) {
        await openVault(path);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not choose folder";
      addToast("error", msg);
    }
  }, [addToast, openVault]);

  const reindexVault = useCallback(async () => {
    try {
      const index = await api.reindexVault();
      setVault((prev) => (prev ? { ...prev, index } : prev));
      addToast("info", "Reindexing started");
    } catch (err) {
      if (!handleVaultError(err)) {
        const msg = err instanceof Error ? err.message : "Reindex failed";
        addToast("error", msg);
      }
    }
  }, [addToast, handleVaultError]);

  const selectNote = useCallback((path: string | null) => {
    setActivePath(path);
    if (path) {
      setSelectedFolder(parentDir(path));
    }
  }, []);

  const focusSearch = useCallback(() => {
    setSidebarTab("search");
    setSearchFocusTick((n) => n + 1);
  }, []);

  const requestNewItem = useCallback((kind: "file" | "dir", parentPath?: string) => {
    setSidebarTab("files");
    reqSeq.current += 1;
    setNewItemRequest({
      id: reqSeq.current,
      kind,
      parentPath: parentPath !== undefined ? parentPath : selectedFolderRef.current,
    });
  }, []);

  const clearNewItemRequest = useCallback(() => {
    setNewItemRequest(null);
  }, []);

  const createNote = useCallback(
    async (path: string, content = ""): Promise<NoteMeta | null> => {
      try {
        const meta = await api.createNote(path, content);
        await Promise.all([refreshTreeAndNotes(), refreshGitStatus()]);
        setActivePath(meta.path);
        setSelectedFolder(parentDir(meta.path));
        return meta;
      } catch (err) {
        if (!handleVaultError(err)) {
          const msg = err instanceof Error ? err.message : "Could not create note";
          addToast("error", msg);
        }
        return null;
      }
    },
    [addToast, handleVaultError, refreshGitStatus, refreshTreeAndNotes],
  );

  const createFolder = useCallback(
    async (path: string): Promise<boolean> => {
      try {
        await api.createFolder(path);
        await Promise.all([refreshTreeAndNotes(), refreshGitStatus()]);
        setSelectedFolder(path);
        return true;
      } catch (err) {
        if (!handleVaultError(err)) {
          const msg = err instanceof Error ? err.message : "Could not create folder";
          addToast("error", msg);
        }
        return false;
      }
    },
    [addToast, handleVaultError, refreshGitStatus, refreshTreeAndNotes],
  );

  const deleteNote = useCallback(
    async (path: string): Promise<boolean> => {
      try {
        await api.deleteNote(path);
        setActivePath((prev) => (prev === path ? null : prev));
        await Promise.all([refreshTreeAndNotes(), refreshGitStatus()]);
        return true;
      } catch (err) {
        if (!handleVaultError(err)) {
          const msg = err instanceof Error ? err.message : "Could not delete note";
          addToast("error", msg);
        }
        return false;
      }
    },
    [addToast, handleVaultError, refreshGitStatus, refreshTreeAndNotes],
  );

  const deleteFolder = useCallback(
    async (path: string): Promise<boolean> => {
      try {
        await api.deleteFolder(path);
        const prefix = `${path}/`;
        setActivePath((prev) => (prev && (prev === path || prev.startsWith(prefix)) ? null : prev));
        setSelectedFolder((prev) => (prev === path || prev.startsWith(prefix) ? parentDir(path) : prev));
        await Promise.all([refreshTreeAndNotes(), refreshGitStatus()]);
        return true;
      } catch (err) {
        if (!handleVaultError(err)) {
          const msg = err instanceof Error ? err.message : "Could not delete folder";
          addToast("error", msg);
        }
        return false;
      }
    },
    [addToast, handleVaultError, refreshGitStatus, refreshTreeAndNotes],
  );

  const moveFolder = useCallback(
    async (oldPath: string, newPath: string): Promise<boolean> => {
      try {
        const res = await api.moveFolder(oldPath, newPath);
        const oldPrefix = `${oldPath}/`;
        const remap = (p: string) =>
          p === oldPath ? res.path : p.startsWith(oldPrefix) ? `${res.path}/${p.slice(oldPrefix.length)}` : p;
        setActivePath((prev) => (prev ? remap(prev) : prev));
        setSelectedFolder((prev) => remap(prev));
        await Promise.all([refreshTreeAndNotes(), refreshGitStatus()]);
        return true;
      } catch (err) {
        if (!handleVaultError(err)) {
          const msg = err instanceof Error ? err.message : "Could not move folder";
          addToast("error", msg);
        }
        return false;
      }
    },
    [addToast, handleVaultError, refreshGitStatus, refreshTreeAndNotes],
  );

  const moveNote = useCallback(
    async (oldPath: string, newPath: string): Promise<NoteMeta | null> => {
      try {
        const meta = await api.moveNote(oldPath, newPath);
        setActivePath((prev) => (prev === oldPath ? meta.path : prev));
        await Promise.all([refreshTreeAndNotes(), refreshGitStatus()]);
        return meta;
      } catch (err) {
        if (!handleVaultError(err)) {
          const msg = err instanceof Error ? err.message : "Could not move note";
          addToast("error", msg);
        }
        return null;
      }
    },
    [addToast, handleVaultError, refreshGitStatus, refreshTreeAndNotes],
  );

  const setGitStatusDirect = useCallback((status: GitStatus) => {
    setGitStatus(status);
  }, []);

  return (
    <AppContext.Provider
      value={{
        bootState,
        health,
        healthOk,
        vault,
        recentVaults,
        tree,
        notes,
        activePath,
        selectedFolder,
        gitStatus,
        sidebarTab,
        searchFocusTick,
        newItemRequest,
        toasts,
        isOpeningVault,
        addToast,
        dismissToast,
        openVault,
        pickAndOpenVault,
        refreshVault,
        refreshTreeAndNotes,
        refreshGitStatus,
        reindexVault,
        selectNote,
        setSelectedFolder,
        setSidebarTab,
        focusSearch,
        requestNewItem,
        clearNewItemRequest,
        createNote,
        createFolder,
        deleteNote,
        deleteFolder,
        moveNote,
        moveFolder,
        setGitStatusDirect,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return ctx;
}
