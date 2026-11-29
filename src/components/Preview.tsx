import { useMemo } from "react";
import ReactMarkdown, { defaultUrlTransform, type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { NoteMeta } from "../api/types";
import { openExternalUrl } from "../lib/platform";
import { useApp } from "../state/AppContext";

function escapeLinkLabel(text: string): string {
  return text.replace(/[[\]\\]/g, "\\$&");
}

/**
 * Convert [[target]] and [[target|alias]] to markdown links outside code blocks & inline code.
 */
function preprocessWikilinks(source: string): string {
  const lines = source.split("\n");
  let inFence = false;
  let fenceChar = "";

  const processed = lines.map((line) => {
    const fenceMatch = line.match(/^\s*(`{3,}|~{3,})/);
    if (fenceMatch) {
      const marker = fenceMatch[1][0];
      if (!inFence) {
        inFence = true;
        fenceChar = marker;
      } else if (marker === fenceChar) {
        inFence = false;
        fenceChar = "";
      }
      return line;
    }

    if (inFence) {
      return line;
    }

    // Split around inline code spans (`...`) so wikilinks inside code aren't touched
    const segments = line.split(/(`+[^`]*`+)/g);
    return segments
      .map((seg, idx) => {
        if (idx % 2 === 1) return seg;
        return seg.replace(/\[\[([^\]\n]+)\]\]/g, (_match, inner: string) => {
          const pipeIdx = inner.indexOf("|");
          const rawTarget = (pipeIdx >= 0 ? inner.slice(0, pipeIdx) : inner).trim();
          const label = (pipeIdx >= 0 ? inner.slice(pipeIdx + 1) : inner).trim() || rawTarget;
          if (!rawTarget) return _match;
          return `[${escapeLinkLabel(label)}](wikilink://${encodeURIComponent(rawTarget)})`;
        });
      })
      .join("");
  });

  return processed.join("\n");
}

function resolveWikilink(target: string, notes: NoteMeta[]): NoteMeta | null {
  const withoutAnchor = target.split("#")[0].trim().replace(/^\.\//, "").replace(/^\/+/, "");
  if (!withoutAnchor) return null;

  const lower = withoutAnchor.toLowerCase();
  const withMd = lower.endsWith(".md") ? lower : `${lower}.md`;

  const exact = notes.find(
    (n) => n.path.toLowerCase() === lower || n.path.toLowerCase() === withMd,
  );
  if (exact) return exact;

  const suffix = notes.find((n) => n.path.toLowerCase().endsWith(`/${withMd}`));
  if (suffix) return suffix;

  const byName = notes.find((n) => {
    const nLower = n.name.toLowerCase();
    return nLower === withMd || nLower.replace(/\.md$/i, "") === lower;
  });
  return byName ?? null;
}

function urlTransform(url: string): string {
  if (url.startsWith("wikilink://")) {
    return url;
  }
  return defaultUrlTransform(url);
}

interface PreviewProps {
  content: string;
}

export function Preview({ content }: PreviewProps) {
  const { notes, selectNote, addToast } = useApp();

  const transformed = useMemo(() => preprocessWikilinks(content), [content]);

  const components = useMemo<Components>(
    () => ({
      a: ({ href, children }) => {
        if (href && href.startsWith("wikilink://")) {
          const rawTarget = decodeURIComponent(href.slice("wikilink://".length));
          const targetNote = resolveWikilink(rawTarget, notes);

          return (
            <a
              href={`#${rawTarget}`}
              className={targetNote ? undefined : "wikilink-missing"}
              title={targetNote ? targetNote.path : `Note "${rawTarget}" not found`}
              onClick={(e) => {
                e.preventDefault();
                if (targetNote) {
                  selectNote(targetNote.path);
                } else {
                  addToast("info", `Memory “${rawTarget}” not found`);
                }
              }}
            >
              {children}
            </a>
          );
        }

        return (
          <a
            href={href}
            onClick={(e) => {
              if (!href) return;
              if (href.startsWith("#")) return;
              e.preventDefault();
              void openExternalUrl(href);
            }}
          >
            {children}
          </a>
        );
      },
    }),
    [addToast, notes, selectNote],
  );

  return (
    <div className="prev">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        urlTransform={urlTransform}
        components={components}
      >
        {transformed}
      </ReactMarkdown>
    </div>
  );
}
