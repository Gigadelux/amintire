export interface HealthInfo {
  status: string;
  version: string;
  mcp_url: string;
}

export type IndexState = "idle" | "indexing" | "error" | "disabled";

export interface IndexStatus {
  state: IndexState;
  indexed_chunks: number;
  total_files: number;
  last_error: string | null;
  qmd_available: boolean;
}

export interface VaultInfo {
  path: string | null;
  initialized: boolean;
  note_count: number;
  index: IndexStatus;
}

export interface TreeNode {
  name: string;
  path: string;
  type: "file" | "dir";
  children: TreeNode[];
}

export interface NoteMeta {
  path: string;
  name: string;
  size: number;
  modified: number | string;
}

export interface Note {
  path: string;
  content: string;
  modified: number | string;
}

export type SearchSource = "bm25" | "vector";

export interface SearchHit {
  path: string;
  title: string;
  snippet: string;
  score: number;
  sources: SearchSource[];
}

export interface SearchResponse {
  query: string;
  hits: SearchHit[];
  engines: {
    bm25: boolean;
    vector: boolean;
  };
}

export interface GitChange {
  path: string;
  status: string;
}

export interface GitStatus {
  is_repo: boolean;
  branch: string;
  remote_url: string | null;
  ahead: number;
  behind: number;
  changes: GitChange[];
  dirty: boolean;
}

export interface CommitResult {
  committed: boolean;
  pushed: boolean;
  commit_sha: string | null;
  message: string;
  error: string | null;
}

export interface GhRepo {
  name_with_owner: string;
  url: string;
  ssh_url: string;
  is_private: boolean;
  description: string | null;
}
