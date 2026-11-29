import type { MouseEvent } from "react";
import { openExternalUrl } from "../lib/platform";
import { useApp } from "../state/AppContext";

const FEEDBACK_URL = "mailto:mirco.delux@gmail.com?subject=Amintire%20feedback";

export function StatusBar() {
  const { vault, health, reindexVault } = useApp();
  const hasVault = Boolean(vault?.path && vault.initialized);
  const index = vault?.index;

  const handleFeedback = (e: MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    void openExternalUrl(FEEDBACK_URL);
  };

  return (
    <footer className="status">
      {!hasVault || !index ? (
        <span>no vault open</span>
      ) : (
        <>
          {index.state === "idle" && (
            <span className="ok">● indexed {index.indexed_chunks} chunks</span>
          )}
          {index.state === "indexing" && (
            <span className="indexing">◌ indexing… {index.total_files} files</span>
          )}
          {index.state === "error" && (
            <span className="err" title={index.last_error ?? "Indexing error"}>
              ● error: {index.last_error ?? "indexing failed"}
            </span>
          )}
          {index.state === "disabled" && <span>○ index disabled</span>}

          <span>bm25 qmd {index.qmd_available ? "✓" : "✗"}</span>
          <span>vectors ✓</span>

          <button
            type="button"
            className="status-btn"
            disabled={index.state === "indexing"}
            onClick={() => void reindexVault()}
          >
            Reindex
          </button>
        </>
      )}

      <span className="spacer" />

      <a href={FEEDBACK_URL} onClick={handleFeedback}>
        ✉ Feedback
      </a>
      <span>v{health?.version ?? "0.1.0"}</span>
    </footer>
  );
}
