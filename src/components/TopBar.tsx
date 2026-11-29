import { useCallback, useRef, useState } from "react";
import { useOutsideClose } from "../hooks/useOutsideClose";
import { abbreviatePath, baseName } from "../lib/platform";
import { useApp } from "../state/AppContext";
import { CommitButton } from "./CommitButton";
import { RepoSelector } from "./RepoSelector";

const DEFAULT_MCP_URL = "http://127.0.0.1:47821/mcp/";

function extractHost(url: string): string {
  try {
    return new URL(url).host;
  } catch {
    return "127.0.0.1:47821";
  }
}

function VaultSwitcher() {
  const { vault, recentVaults, openVault, pickAndOpenVault } = useApp();
  const [open, setOpen] = useState(false);
  const anchorRef = useRef<HTMLDivElement>(null);

  const close = useCallback(() => setOpen(false), []);
  useOutsideClose(anchorRef, open, close);

  if (!vault?.path) return null;

  const folderName = baseName(vault.path);
  const shortPath = abbreviatePath(vault.path);

  return (
    <div className="popover-anchor" ref={anchorRef}>
      <button
        type="button"
        className="vault-btn"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((v) => !v)}
        title={vault.path}
      >
        <span aria-hidden="true">▾</span>
        <span className="vault-name">{folderName}</span>
        <span className="vault-path">{shortPath}</span>
      </button>

      {open && (
        <div className="pop pop--left" role="menu" aria-label="Switch memory vault">
          <h4>Memory vaults</h4>
          <div className="pop-list">
            {recentVaults.length > 0 ? (
              recentVaults.map((vPath) => {
                const isCurrent = vPath === vault.path;
                return (
                  <button
                    key={vPath}
                    type="button"
                    role="menuitem"
                    className="pop-item"
                    onClick={() => {
                      setOpen(false);
                      if (!isCurrent) {
                        void openVault(vPath);
                      }
                    }}
                  >
                    <span className="pop-item-row">
                      <span>{baseName(vPath)}</span>
                      {isCurrent && (
                        <span style={{ marginLeft: "auto", color: "var(--ok)", fontSize: 11 }}>
                          current
                        </span>
                      )}
                    </span>
                    <span className="pop-item-sub">{abbreviatePath(vPath)}</span>
                  </button>
                );
              })
            ) : (
              <div className="pop-hint">No recent vaults yet.</div>
            )}
          </div>

          <div className="pop-divider" />

          <button
            type="button"
            role="menuitem"
            className="pop-item pop-item--action"
            onClick={() => {
              setOpen(false);
              void pickAndOpenVault();
            }}
          >
            Open another folder…
          </button>
        </div>
      )}
    </div>
  );
}

function McpPill() {
  const { health, healthOk, addToast } = useApp();
  const [open, setOpen] = useState(false);
  const [copiedKey, setCopiedKey] = useState<"cli" | "json" | null>(null);
  const anchorRef = useRef<HTMLDivElement>(null);

  const close = useCallback(() => setOpen(false), []);
  useOutsideClose(anchorRef, open, close);

  const mcpUrl = health?.mcp_url || DEFAULT_MCP_URL;
  const hostLabel = extractHost(mcpUrl);
  const cliCommand = `claude mcp add --transport http amintire ${mcpUrl}`;
  const jsonSnippet = JSON.stringify({ mcpServers: { amintire: { url: mcpUrl } } });
  const jsonDisplay = JSON.stringify({ mcpServers: { amintire: { url: mcpUrl } } }, null, 2);

  const copyText = async (key: "cli" | "json", text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      window.setTimeout(() => {
        setCopiedKey((prev) => (prev === key ? null : prev));
      }, 1800);
    } catch {
      addToast("error", "Could not copy to clipboard");
    }
  };

  return (
    <div className="popover-anchor" ref={anchorRef}>
      <button
        type="button"
        className="pill"
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen((v) => !v)}
      >
        <span className={`dot${healthOk ? "" : " down"}`} aria-hidden="true" />
        <span>MCP · {hostLabel}</span>
      </button>

      {open && (
        <div className="pop" role="dialog" aria-label="MCP server connection">
          <h4>{healthOk ? "MCP server is running" : "MCP server unreachable"}</h4>
          <p className="pop-sub">
            Reachable while Amintire is open. Add it to your agent:
          </p>

          <div className="pop-code-block">
            <pre>{cliCommand}</pre>
            <button
              type="button"
              className={`copy-btn${copiedKey === "cli" ? " copied" : ""}`}
              onClick={() => void copyText("cli", cliCommand)}
              aria-label="Copy Claude CLI command"
            >
              {copiedKey === "cli" ? "Copied" : "Copy"}
            </button>
          </div>

          <div className="pop-code-block">
            <pre>{jsonDisplay}</pre>
            <button
              type="button"
              className={`copy-btn${copiedKey === "json" ? " copied" : ""}`}
              onClick={() => void copyText("json", jsonSnippet)}
              aria-label="Copy MCP JSON config"
            >
              {copiedKey === "json" ? "Copied" : "Copy"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export function TopBar({ minimal = false }: { minimal?: boolean }) {
  return (
    <header className="topbar" data-tauri-drag-region>
      <div className="brand" data-tauri-drag-region>
        <img src="/logo.svg" alt="" />
        <span>amintire</span>
      </div>

      {!minimal && <VaultSwitcher />}

      <div className="spacer" data-tauri-drag-region />

      <McpPill />

      {!minimal && (
        <>
          <RepoSelector />
          <CommitButton />
        </>
      )}
    </header>
  );
}
