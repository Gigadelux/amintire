import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { commitAndPush } from "../api/client";
import { useOutsideClose } from "../hooks/useOutsideClose";
import { useApp } from "../state/AppContext";

/** Plain-language label for a git porcelain status code (users may not know git). */
function statusLabel(code: string): string {
  const c = code.trim();
  if (c === "??" || c.includes("A")) return "new";
  if (c.includes("D")) return "deleted";
  if (c.includes("R")) return "renamed";
  if (c.includes("U")) return "conflict";
  return "edited";
}

export function CommitButton() {
  const { gitStatus, refreshGitStatus, addToast } = useApp();
  const [open, setOpen] = useState(false);
  const [running, setRunning] = useState(false);
  const [message, setMessage] = useState("");
  const anchorRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const close = useCallback(() => setOpen(false), []);
  useOutsideClose(anchorRef, open, close);

  useEffect(() => {
    if (open) {
      window.setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [open]);

  const changes = gitStatus?.changes ?? [];
  const ahead = gitStatus?.ahead ?? 0;
  const hasChanges = changes.length > 0;
  const hasWork = hasChanges || ahead > 0;
  const hasRemote = Boolean(gitStatus?.remote_url);

  const label = hasChanges ? "Commit & Push" : ahead > 0 ? "Push" : "Up to date";
  const badgeCount = hasChanges ? changes.length : ahead > 0 ? ahead : 0;

  const runCommit = async (customMessage: string | null) => {
    if (!hasWork || running) return;
    setRunning(true);
    try {
      const res = await commitAndPush(customMessage);
      await refreshGitStatus();

      if (res.pushed) {
        const shortSha = res.commit_sha ? res.commit_sha.slice(0, 7) : "";
        addToast("success", shortSha ? `Pushed ${shortSha}` : "Pushed");
        setMessage("");
        setOpen(false);
      } else if (res.committed) {
        if (!hasRemote) {
          addToast("warning", "Committed locally — connect a GitHub repo to back up");
        } else {
          const reason = res.error ? `: ${res.error}` : "";
          addToast("warning", `Committed locally — push failed${reason}`);
        }
        setMessage("");
        setOpen(false);
      } else {
        const errText = res.error || "Commit failed";
        if (!hasRemote) {
          addToast("error", `${errText}. Connect a GitHub repo to back up`);
        } else {
          addToast("error", errText);
        }
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Commit failed";
      if (!hasRemote) {
        addToast("error", `${msg}. Connect a GitHub repo to back up`);
      } else {
        addToast("error", msg);
      }
    } finally {
      setRunning(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = message.trim();
    void runCommit(trimmed.length > 0 ? trimmed : null);
  };

  return (
    <div className="popover-anchor" ref={anchorRef}>
      <div className={`commit${!hasWork ? " commit--idle" : ""}`}>
        <button
          type="button"
          disabled={!hasWork || running}
          onClick={() => void runCommit(null)}
          title={
            !hasWork
              ? "All memories are up to date"
              : hasRemote
                ? label
                : `${label} (connect a GitHub repo to back up)`
          }
        >
          {running ? (
            <span className="spinner" aria-hidden="true" />
          ) : (
            hasWork && <span aria-hidden="true">⬆</span>
          )}
          <span>{label}</span>
          {badgeCount > 0 && <span className="count">{badgeCount}</span>}
        </button>

        <button
          type="button"
          className="caret"
          disabled={!hasWork || running}
          aria-expanded={open}
          aria-haspopup="dialog"
          aria-label="Commit options and changed files"
          onClick={() => setOpen((v) => !v)}
        >
          ▾
        </button>
      </div>

      {open && (
        <div className="pop" role="dialog" aria-label="Commit and push">
          <h4>{hasChanges ? "Commit & Push" : "Push commits"}</h4>
          <p className="pop-sub">
            {hasChanges
              ? `${changes.length} changed ${changes.length === 1 ? "file" : "files"}${
                  ahead > 0 ? ` · ${ahead} ahead` : ""
                }`
              : `${ahead} local ${ahead === 1 ? "commit" : "commits"} ready to push`}
          </p>

          <form onSubmit={handleSubmit} style={{ marginTop: 10 }}>
            {hasChanges && (
              <input
                ref={inputRef}
                type="text"
                className="pop-input"
                placeholder="Optional commit message…"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                disabled={running}
              />
            )}
            <div className="pop-form-row">
              <button
                type="submit"
                className="pop-primary"
                style={{ width: "100%" }}
                disabled={!hasWork || running}
              >
                {running && <span className="spinner" aria-hidden="true" />}
                <span>{hasChanges ? "Commit & Push" : "Push"}</span>
              </button>
            </div>
          </form>

          {!hasRemote && (
            <div className="pop-hint" style={{ paddingBottom: 2 }}>
              Connect a GitHub repo to back up your commits automatically.
            </div>
          )}

          {changes.length > 0 && (
            <>
              <div className="pop-divider" />
              <div className="pop-list" style={{ marginTop: 0 }}>
                {changes.map((ch) => (
                  <div key={`${ch.status}:${ch.path}`} className="change-row">
                    <span className="change-status" title={ch.status}>
                      {statusLabel(ch.status)}
                    </span>
                    <span className="change-path" title={ch.path}>
                      {ch.path}
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
