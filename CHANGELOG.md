# Changelog

All notable changes to Amintire are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-02

### Added
- `get_guide` MCP tool: a general guide for agents with the live vault file tree, plus the vault's own `00_AI_GUIDE.md` or `AGENTS.md` when present.
- Windows (x64) and Linux (x64) support, including a NumPy vector search fallback on Windows (where Milvus Lite is unavailable) and cross-platform Trash deletion via `send2trash`.
- Multi-OS GitHub Actions release workflow (`.github/workflows/release.yml`) building macOS (Apple Silicon & Intel), Linux (AppImage & `.deb`), and Windows (NSIS & `.msi`).
- Cross-platform one-line installers: extended `install.sh` for macOS arm64/x64 and Linux x64 AppImage, plus a PowerShell `install.ps1` installer for Windows.

### Fixed
- The inline name field for a new note or folder showed a huge icon and a tiny input.

## [0.1.0] - 2026-11-29

### Added
- Markdown memory editor: folder/subfolder tree, CodeMirror editing with Obsidian-style highlighting, live preview (edit / split / preview), `[[wikilinks]]`.
- Vaults: open or initialize any folder; Amintire keeps its data in `<vault>/.amintire/`.
- 100% local RAG: LangChain markdown chunking, fastembed embeddings (`BAAI/bge-small-en-v1.5`), Milvus Lite vector DB in `.amintire/memory.db`, qmd BM25 keyword search, fused with Reciprocal Rank Fusion.
- MCP server (Streamable HTTP, `http://127.0.0.1:47821/mcp/`) that runs while the app is open: `list_memories`, `read_memory`, `search_memory`, `write_memory`, `append_memory`.
- Git backup: GitHub repository selector (via `gh`, or paste a URL) and an always-visible **Commit & Push** button driven by `git status`.
- Feedback link (email).
- macOS (Apple Silicon) build and `install.sh` one-line installer.
- Rename folders from the right-click menu and drag folders onto other folders. The search index follows the move.
- Deleting moves notes and folders, including non-empty ones, to the macOS Trash so they can be recovered.

## Roadmap

- **Agentic memory editor**: an agent built into the app that tidies, merges, deduplicates and summarizes memories on request, and proposes edits as reviewable diffs. *(planned, not yet implemented)*
- Universal macOS builds and ARM builds for Linux/Windows.
- Signed and notarized releases.
- Auto-update.
