# MCP server

While Amintire is **open**, it serves an MCP server over Streamable HTTP:

```
http://127.0.0.1:47821/mcp/
```

It binds to localhost only. When you close the app, the server stops too.

## Connect your agent

**Claude Code**
```bash
claude mcp add --transport http amintire http://127.0.0.1:47821/mcp/
```

**Cursor / Windsurf / any client with a JSON config**
```json
{ "mcpServers": { "amintire": { "url": "http://127.0.0.1:47821/mcp/" } } }
```

**stdio-only clients** can bridge with [`mcp-remote`](https://www.npmjs.com/package/mcp-remote):
```json
{ "mcpServers": { "amintire": { "command": "npx", "args": ["-y", "mcp-remote", "http://127.0.0.1:47821/mcp/"] } } }
```

## Memory layout convention

A vault is a folder of markdown files. **Each top-level folder is one agent's memory space** (for example `claude-code/`, `research-agent/`), and `shared/` holds facts every agent should know. Agents should pass their folder to `search_memory` and `list_memories` to stay in scope.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `get_guide` | none | how Amintire works for agents, the live vault file tree, and the vault's own `00_AI_GUIDE.md` / `AGENTS.md` if present. Call it first. |
| `list_memories` | `folder=""` | `[{path, size, modified}]` |
| `read_memory` | `path` | file content |
| `search_memory` | `query`, `folder=""`, `limit=8` | `[{path, title, snippet, score}]`, hybrid BM25 + vector |
| `write_memory` | `path`, `content` | path (creates or overwrites, then reindexes) |
| `append_memory` | `path`, `content` | path (appends after a blank line, creates if missing) |

Resource: `amintire://guide` returns the same text as `get_guide`.

To add your own rules for agents (for example "skip the `characters/` folder"), put them in `00_AI_GUIDE.md` or `AGENTS.md` at the vault root. `get_guide` appends that note after the general guide.

## Suggested agent instruction

> At the start of a task, call `get_guide` once, then call `search_memory` with what you're working on (folder: `<your-agent>`). When you learn a durable fact about the user or project, save it with `append_memory` to the right file. Keep memories short and factual.
