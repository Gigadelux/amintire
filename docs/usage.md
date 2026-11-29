# Using Amintire

You don't need to know git or code to use this guide.

## 1. Pick a memory folder
The first time you open Amintire, click **Choose a folder…** and pick an empty folder, or one that already contains `.md` notes. Amintire calls this folder your **vault**. It adds a small hidden `.amintire/` folder to hold its search index. Your notes stay plain text files you can open with any editor.

To switch vaults later, click the vault name in the top bar.

## 2. Organize memories by agent
Create one top-level folder per AI agent, plus a `shared/` folder for facts every agent should know:

```
my-vault/
  claude-code/       coding-style.md, projects.md
  research-agent/    sources.md
  shared/            me.md
```

Keep memories **short and factual**: one topic per file, a few bullet points each.

## 3. Write
- **New note**: use the 📄 button in the sidebar, or press ⌘N. It's created inside the folder you selected.
- **Rename / delete / new note here**: right-click a file or folder. Deleted notes and folders go to the macOS Trash, so you can get them back.
- **Move**: drag a file or a whole folder onto another folder (or onto empty space to move it to the top level).
- **Link notes**: write `[[note-name]]`, then click the link in the preview to jump to that note.
- **View modes** (top right of the editor): **Edit** shows the editor only, **Split** puts the editor and preview side by side, and **Preview** shows a read-only rendered view.

Notes save automatically as you type, and ⌘S saves immediately.

## 4. Find things
Press **⌘P** or **⇧⌘F**, or open the **Search** tab. Search matches exact words (keyword search) and meaning (semantic search), so "where do I study" finds a note that says "I'm enrolled at Sapienza".

## 5. Back up to GitHub
1. Click **Connect GitHub** in the top bar. If the [GitHub CLI](https://cli.github.com/) is installed and logged in (`gh auth login`), your repositories are listed. Otherwise, paste a repository URL.
2. Whenever you change something, the orange **Commit & Push** button shows how many files changed. Click it to save a snapshot and upload it. The ▾ arrow next to it lets you write your own description and see which files changed.

To get your memories onto another computer, clone the same repository there and open it as a vault.

## 6. Connect your AI agents
While Amintire is **open**, agents can read and write your memories through MCP. Click the green **MCP** pill in the top bar and copy the snippet for your agent. More details are in [mcp.md](mcp.md).

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| ⌘N | New note |
| ⌘P | Quick open / search |
| ⇧⌘F | Search |
| ⌘S | Save now |
| Esc | Close popovers |

## Status bar
The bottom-left of the window shows the state of the search index: green means everything is indexed, orange means it's working, red means an error (hover it for details). Click **Reindex** to rebuild the index from scratch. **✉ Feedback** opens an email to the maintainer.
