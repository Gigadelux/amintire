import type {
  CommitResult,
  GhRepo,
  GitStatus,
  HealthInfo,
  IndexStatus,
  Note,
  NoteMeta,
  SearchResponse,
  TreeNode,
  VaultInfo,
} from "./types";

export const API_BASE = "http://127.0.0.1:47821/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (!res.ok) {
    let detail = res.statusText || `HTTP ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: unknown };
      if (typeof data?.detail === "string" && data.detail.trim()) {
        detail = data.detail;
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const text = await res.text();
  if (!text) {
    return undefined as T;
  }
  return JSON.parse(text) as T;
}

export function getHealth(): Promise<HealthInfo> {
  return request<HealthInfo>("/health");
}

export function getVault(): Promise<VaultInfo> {
  return request<VaultInfo>("/vault");
}

export function openVault(path: string, init = true): Promise<VaultInfo> {
  return request<VaultInfo>("/vault/open", {
    method: "POST",
    body: JSON.stringify({ path, init }),
  });
}

export function getRecentVaults(): Promise<string[]> {
  return request<string[]>("/vault/recent");
}

export function reindexVault(): Promise<IndexStatus> {
  return request<IndexStatus>("/vault/reindex", {
    method: "POST",
  });
}

export function getTree(): Promise<TreeNode> {
  return request<TreeNode>("/tree");
}

export function createFolder(path: string): Promise<void> {
  return request<void>("/folders", {
    method: "POST",
    body: JSON.stringify({ path }),
  });
}

export function deleteFolder(path: string): Promise<void> {
  const params = new URLSearchParams({ path });
  return request<void>(`/folders?${params.toString()}`, {
    method: "DELETE",
  });
}

export function listNotes(): Promise<NoteMeta[]> {
  return request<NoteMeta[]>("/notes");
}

export function getNoteContent(path: string): Promise<Note> {
  const params = new URLSearchParams({ path });
  return request<Note>(`/notes/content?${params.toString()}`);
}

export function saveNoteContent(path: string, content: string): Promise<NoteMeta> {
  const params = new URLSearchParams({ path });
  return request<NoteMeta>(`/notes/content?${params.toString()}`, {
    method: "PUT",
    body: JSON.stringify({ content }),
  });
}

export function createNote(path: string, content = ""): Promise<NoteMeta> {
  return request<NoteMeta>("/notes", {
    method: "POST",
    body: JSON.stringify({ path, content }),
  });
}

export function deleteNote(path: string): Promise<void> {
  const params = new URLSearchParams({ path });
  return request<void>(`/notes?${params.toString()}`, {
    method: "DELETE",
  });
}

export function moveNote(path: string, newPath: string): Promise<NoteMeta> {
  const params = new URLSearchParams({ path });
  return request<NoteMeta>(`/notes/move?${params.toString()}`, {
    method: "POST",
    body: JSON.stringify({ new_path: newPath }),
  });
}

export function moveFolder(path: string, newPath: string): Promise<{ path: string }> {
  const params = new URLSearchParams({ path });
  return request<{ path: string }>(`/folders/move?${params.toString()}`, {
    method: "POST",
    body: JSON.stringify({ new_path: newPath }),
  });
}

export function searchNotes(
  q: string,
  options?: { limit?: number; folder?: string },
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q });
  if (options?.limit !== undefined) {
    params.set("limit", String(options.limit));
  }
  if (options?.folder) {
    params.set("folder", options.folder);
  }
  return request<SearchResponse>(`/search?${params.toString()}`);
}

export function getGitStatus(): Promise<GitStatus> {
  return request<GitStatus>("/git/status");
}

export function commitAndPush(message: string | null): Promise<CommitResult> {
  return request<CommitResult>("/git/commit", {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export function setGitRemote(url: string): Promise<GitStatus> {
  return request<GitStatus>("/git/remote", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}

export function listGithubRepos(): Promise<GhRepo[]> {
  return request<GhRepo[]>("/git/github-repos");
}
