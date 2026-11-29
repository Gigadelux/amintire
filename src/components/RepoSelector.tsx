import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { listGithubRepos, setGitRemote } from "../api/client";
import type { GhRepo } from "../api/types";
import { useOutsideClose } from "../hooks/useOutsideClose";
import { parseRepoLabel } from "../lib/platform";
import { useApp } from "../state/AppContext";
import { GitHubIcon, LockIcon } from "./Icons";

export function RepoSelector() {
  const { gitStatus, setGitStatusDirect, addToast } = useApp();
  const [open, setOpen] = useState(false);
  const [repos, setRepos] = useState<GhRepo[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [filter, setFilter] = useState("");
  const [customUrl, setCustomUrl] = useState("");
  const anchorRef = useRef<HTMLDivElement>(null);
  const filterInputRef = useRef<HTMLInputElement>(null);

  const close = useCallback(() => setOpen(false), []);
  useOutsideClose(anchorRef, open, close);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    listGithubRepos()
      .then((list) => {
        if (!cancelled) setRepos(list);
      })
      .catch(() => {
        if (!cancelled) setRepos([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    window.setTimeout(() => filterInputRef.current?.focus(), 0);
    return () => {
      cancelled = true;
    };
  }, [open]);

  const currentLabel = parseRepoLabel(gitStatus?.remote_url);

  const connectRemote = async (url: string) => {
    const trimmed = url.trim();
    if (!trimmed) return;
    setSaving(true);
    try {
      const updated = await setGitRemote(trimmed);
      setGitStatusDirect(updated);
      const label = parseRepoLabel(updated.remote_url) ?? trimmed;
      addToast("success", `Connected ${label}`);
      setCustomUrl("");
      setOpen(false);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not set remote";
      addToast("error", msg);
    } finally {
      setSaving(false);
    }
  };

  const handleSubmitUrl = (e: FormEvent) => {
    e.preventDefault();
    void connectRemote(customUrl);
  };

  const q = filter.trim().toLowerCase();
  const filteredRepos = q
    ? repos.filter(
        (r) =>
          r.name_with_owner.toLowerCase().includes(q) ||
          (r.description?.toLowerCase().includes(q) ?? false),
      )
    : repos;

  return (
    <div className="popover-anchor" ref={anchorRef}>
      <button
        type="button"
        className="btn"
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={currentLabel ? `GitHub repository ${currentLabel}` : "Connect GitHub repository"}
        onClick={() => setOpen((v) => !v)}
      >
        <GitHubIcon />
        <span className="btn-label">{currentLabel ?? "Connect GitHub"}</span>
        <span aria-hidden="true">▾</span>
      </button>

      {open && (
        <div className="pop" role="dialog" aria-label="GitHub repository">
          <h4>GitHub backup</h4>
          <p className="pop-sub">
            {currentLabel ? `Connected to ${currentLabel}` : "Pick a repository to back up your memories."}
          </p>

          <div style={{ marginTop: 10 }}>
            <input
              ref={filterInputRef}
              type="text"
              className="pop-input"
              placeholder="Filter repositories…"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
          </div>

          <div className="pop-list">
            {loading ? (
              <div className="pop-hint">Loading GitHub repositories…</div>
            ) : filteredRepos.length > 0 ? (
              filteredRepos.map((repo) => {
                const isCurrent = currentLabel?.toLowerCase() === repo.name_with_owner.toLowerCase();
                return (
                  <button
                    key={repo.name_with_owner}
                    type="button"
                    className="pop-item"
                    disabled={saving}
                    onClick={() => void connectRemote(repo.url)}
                  >
                    <span className="pop-item-row">
                      {repo.is_private && <LockIcon />}
                      <span>{repo.name_with_owner}</span>
                      {isCurrent && (
                        <span style={{ marginLeft: "auto", color: "var(--ok)", fontSize: 11 }}>✓</span>
                      )}
                    </span>
                    {repo.description && <span className="pop-item-sub">{repo.description}</span>}
                  </button>
                );
              })
            ) : repos.length === 0 ? (
              <div className="pop-hint">
                Install &amp; log in with <code>gh</code> to list your repos, or paste a URL below.
              </div>
            ) : (
              <div className="pop-hint">No matching repositories.</div>
            )}
          </div>

          <div className="pop-divider" />

          <form onSubmit={handleSubmitUrl}>
            <label
              htmlFor="repo-url-input"
              style={{ display: "block", fontSize: 11.5, color: "var(--muted)", marginBottom: 4 }}
            >
              Paste a repository URL
            </label>
            <div className="pop-form-row" style={{ marginTop: 0 }}>
              <input
                id="repo-url-input"
                type="text"
                className="pop-input"
                placeholder="https://github.com/user/repo.git"
                value={customUrl}
                onChange={(e) => setCustomUrl(e.target.value)}
                disabled={saving}
              />
              <button
                type="submit"
                className="pop-primary"
                disabled={saving || !customUrl.trim()}
              >
                {saving ? <span className="spinner" /> : "Save"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
