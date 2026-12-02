<p align="center">
  <img src="docs/assets/logo-512.png" width="128" alt="Amintire pixel-art floppy disk mascot" />
</p>

<h1 align="center">amintire</h1>
<p align="center"><i>"amintire" is Romanian for <b>memory</b> or <b>remembrance</b></i></p>
<p align="center">A small, local, Obsidian-like editor for your AI agents' markdown memories, with a built-in MCP server.</p>

---

AI agents work better with small, durable memories that are always available: who you are, how you code, what each project is. Amintire gives those memories a home:

- **Edit like Obsidian**: a folder tree, a markdown editor with live preview, and `[[wikilinks]]`. No graph view and no plugin sprawl.
- **One folder per agent**: each top-level folder is an agent's memory space, and `shared/` is for everyone.
- **Your agents connect over MCP**: while the app is open, agents can search, read and write memories at `http://127.0.0.1:47821/mcp/`.
- **100% local RAG**: [qmd](https://github.com/tobi/qmd) BM25 plus [fastembed](https://github.com/qdrant/fastembed) vectors in a single-file [Milvus Lite](https://milvus.io/docs/milvus_lite.md) database (with a local NumPy fallback on Windows), chunked with LangChain and fused with Reciprocal Rank Fusion. Nothing leaves your machine.
- **Back up with one click**: pick a GitHub repository, then use the always-visible **Commit & Push** button, which lights up when `git status` shows changes.

## Install

**macOS (Apple Silicon & Intel) and Linux (x64):**

```bash
curl -fsSL https://raw.githubusercontent.com/Gigadelux/amintire/main/install.sh | bash
```

**Windows (x64, PowerShell):**

```powershell
irm https://raw.githubusercontent.com/Gigadelux/amintire/main/install.ps1 | iex
```

See [docs/install.md](docs/install.md) for what each script does, options, and manual install from Releases.

## How it works

```
 your agents ──MCP──►  Amintire (open)  ──►  ~/my-vault/*.md  ──git push──►  GitHub
                         │
                         └─ local search: qmd BM25 + fastembed/Milvus Lite vectors
```

## Connect an agent

```bash
claude mcp add --transport http amintire http://127.0.0.1:47821/mcp/
```

Other clients and the tool reference are in [docs/mcp.md](docs/mcp.md).

## Docs

- [Using Amintire](docs/usage.md): a guide for everyone, no git knowledge needed
- [Install](docs/install.md)
- [MCP server](docs/mcp.md)
- [Architecture](docs/architecture.md)
- [Development](docs/development.md)
- [Changelog & roadmap](CHANGELOG.md)

## Status

Early release. Prebuilt binaries ship for macOS (Apple Silicon & Intel), Linux (x64), and Windows (x64). Planned work, including an **agentic memory editor**, is listed in the [roadmap](CHANGELOG.md#roadmap).

## Feedback

Use the **✉ Feedback** link in the app's status bar. Issues and PRs are welcome.

## License

[MIT](LICENSE)
