import {
  Fragment,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { searchNotes } from "../api/client";
import type { SearchHit } from "../api/types";
import { useApp } from "../state/AppContext";

function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function highlightSnippet(snippet: string, query: string): ReactNode {
  // Whole-word-prefix matches only, and skip very short words, so "do" doesn't
  // light up inside "markdown".
  const terms = query
    .trim()
    .split(/\s+/)
    .filter((t) => t.length >= 3);
  if (terms.length === 0) return snippet;

  const pattern = new RegExp(`(\\b(?:${terms.map(escapeRegExp).join("|")})\\w*)`, "gi");
  const parts = snippet.split(pattern);

  return parts.map((part, idx) =>
    idx % 2 === 1 ? <mark key={idx}>{part}</mark> : <Fragment key={idx}>{part}</Fragment>,
  );
}

export function SearchPanel() {
  const { notes, searchFocusTick, selectNote } = useApp();
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
    inputRef.current?.select();
  }, [searchFocusTick]);

  const quickOpenNotes = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) {
      return [...notes]
        .sort((a, b) => String(b.modified).localeCompare(String(a.modified)))
        .slice(0, 10);
    }
    return notes
      .filter(
        (n) =>
          n.name.toLowerCase().includes(q) || n.path.toLowerCase().includes(q),
      )
      .slice(0, 8);
  }, [notes, query]);

  useEffect(() => {
    const q = query.trim();
    if (!q) {
      setHits([]);
      setSearching(false);
      setError(null);
      return;
    }

    let cancelled = false;
    setSearching(true);
    setError(null);

    const timer = window.setTimeout(async () => {
      try {
        const res = await searchNotes(q, { limit: 30 });
        if (!cancelled) {
          setHits(res.hits);
        }
      } catch (err) {
        if (!cancelled) {
          setHits([]);
          setError(err instanceof Error ? err.message : "Search failed");
        }
      } finally {
        if (!cancelled) {
          setSearching(false);
        }
      }
    }, 250);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [query]);

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      if (quickOpenNotes.length > 0) {
        e.preventDefault();
        selectNote(quickOpenNotes[0].path);
      } else if (hits.length > 0) {
        e.preventDefault();
        selectNote(hits[0].path);
      }
    } else if (e.key === "Escape" && query) {
      e.preventDefault();
      setQuery("");
    }
  };

  const trimmed = query.trim();

  return (
    <div className="search-panel">
      <div className="search-input-wrap">
        <input
          ref={inputRef}
          type="text"
          className="search-input"
          placeholder="Search memories or jump to file…"
          aria-label="Search memories"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={handleKeyDown}
        />
        {query && (
          <button
            type="button"
            className="search-clear"
            aria-label="Clear search"
            onClick={() => {
              setQuery("");
              inputRef.current?.focus();
            }}
          >
            ×
          </button>
        )}
      </div>

      <div className="search-results">
        {quickOpenNotes.length > 0 && (
          <>
            <div className="search-section-label">
              {trimmed ? "Quick open" : "Files"}
            </div>
            {quickOpenNotes.map((note) => (
              <button
                key={`qo-${note.path}`}
                type="button"
                className="search-hit"
                onClick={() => selectNote(note.path)}
              >
                <span className="search-hit-top">
                  <span className="search-hit-title">{note.name}</span>
                </span>
                <span className="search-hit-path">{note.path}</span>
              </button>
            ))}
          </>
        )}

        {trimmed && (
          <>
            <div className="search-section-label">
              {searching ? "Searching…" : `Content matches (${hits.length})`}
            </div>

            {error && <div className="search-empty">{error}</div>}

            {!error && !searching && hits.length === 0 && (
              <div className="search-empty">No content matches for “{trimmed}”.</div>
            )}

            {hits.map((hit) => (
              <button
                key={`hit-${hit.path}-${hit.score}`}
                type="button"
                className="search-hit"
                onClick={() => selectNote(hit.path)}
              >
                <span className="search-hit-top">
                  <span className="search-hit-title">{hit.title || hit.path}</span>
                  <span className="search-badges">
                    {hit.sources.map((src) => (
                      <span
                        key={src}
                        className={`search-badge${src === "vector" ? " search-badge--vec" : ""}`}
                      >
                        {src === "vector" ? "vec" : "bm25"}
                      </span>
                    ))}
                  </span>
                </span>
                <span className="search-hit-path">{hit.path}</span>
                {hit.snippet && (
                  <span className="search-hit-snippet">
                    {highlightSnippet(hit.snippet, trimmed)}
                  </span>
                )}
              </button>
            ))}
          </>
        )}

        {!trimmed && quickOpenNotes.length === 0 && (
          <div className="search-empty">Type to search memories by content or name.</div>
        )}
      </div>
    </div>
  );
}
