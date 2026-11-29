# Architecture

```
┌──────────────── Amintire.app (Tauri v2) ────────────────┐
│  React UI (src/)  ──HTTP──►  Python sidecar (backend-src/) │
│                              FastAPI  127.0.0.1:47821     │
│                              ├── /api/v1/*   (UI)         │
│                              └── /mcp/       (agents)     │
└──────────────────────────────────────────────────────────┘
                       │ reads/writes
                       ▼
   <vault>/                      ← any folder you pick, a git repo
     claude-code/*.md            ← one top-level folder per agent
     shared/*.md
     .amintire/config.json
     .amintire/memory.db         ← Milvus Lite vectors (git-ignored)
```

## Process lifecycle
`frontend/src/lib.rs` starts the backend when the app launches and kills it on exit. In debug builds it runs `uv run python backend-src/main.py`; in release builds it runs the PyInstaller sidecar `binaries/api`. The backend also receives `--watch-pid <app pid>` and exits by itself if the app dies, so the MCP server is never left running without the app.

## Backend layers (`backend-src/`)

| Layer | Responsibility |
| --- | --- |
| `endpoints/v1/` | thin FastAPI routers: health, vault, tree, notes, search, git |
| `services/` | business logic: vault init, indexing, hybrid search, git, MCP tools |
| `data/models/` | pydantic request/response models |
| `data/repository/` | storage access: filesystem, Milvus Lite, qmd CLI |
| `core/` | config, paths, logging, DI container, app factory |

## Search pipeline
1. **Chunking**: LangChain `MarkdownHeaderTextSplitter` (h1–h3) followed by `RecursiveCharacterTextSplitter` (800 chars, 120 overlap).
2. **Embeddings**: fastembed `BAAI/bge-small-en-v1.5` (384-dim, ONNX, CPU).
3. **Vectors**: Milvus Lite collection `chunks` (COSINE) in `<vault>/.amintire/memory.db`. Files are re-embedded only when their sha256 changes.
4. **Keywords**: qmd BM25 using a private named index (`qmd --index amintire`), so it never touches your own qmd collections.
5. **Fusion**: Reciprocal Rank Fusion (k=60) over the per-file rankings. Vector hits must be above an absolute floor *and* close to the best hit (`vector_min_score`, `vector_relative_window` in `core/config.py`), because small embedding models squeeze all scores into a narrow band.

If qmd is not installed, search falls back to vectors only.

A `watchfiles` watcher reindexes files edited outside the app, for example by an agent or a `git pull`.

## Frontend (`src/`)
React 18 + Vite. State lives in a single context (`src/state/AppContext.tsx`) and API calls in `src/api/client.ts`. The editor is CodeMirror 6 with a custom Obsidian-style theme, and the preview is `react-markdown` + GFM. The editor stays mounted in Preview mode, so switching views keeps undo history and pending autosaves. The visual reference is `docs/design/sketch.html`.

## Git
Everything goes through the `git` CLI. The **Commit & Push** button polls `git status --porcelain -uall`, runs `git add -A`, commits with an automatic message and pushes to `origin`. The repository picker lists your repos through `gh repo list` when the GitHub CLI is logged in.
