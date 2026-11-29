import { useEffect, useRef } from "react";
import { EditorState } from "@codemirror/state";
import {
  Decoration,
  EditorView,
  MatchDecorator,
  ViewPlugin,
  drawSelection,
  highlightSpecialChars,
  keymap,
  placeholder,
  type DecorationSet,
  type ViewUpdate,
} from "@codemirror/view";
import { defaultKeymap, history, historyKeymap, indentWithTab } from "@codemirror/commands";
import { highlightSelectionMatches, search, searchKeymap } from "@codemirror/search";
import { markdown, markdownLanguage } from "@codemirror/lang-markdown";
import { languages } from "@codemirror/language-data";
import { HighlightStyle, bracketMatching, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";

const wikilinkMatcher = new MatchDecorator({
  regexp: /\[\[[^\]\n]+\]\]/g,
  decoration: Decoration.mark({ class: "cm-wikilink" }),
});

const wikilinkPlugin = ViewPlugin.fromClass(
  class {
    decorations: DecorationSet;
    constructor(view: EditorView) {
      this.decorations = wikilinkMatcher.createDeco(view);
    }
    update(update: ViewUpdate) {
      this.decorations = wikilinkMatcher.updateDeco(update, this.decorations);
    }
  },
  {
    decorations: (plugin) => plugin.decorations,
  },
);

const amintireTheme = EditorView.theme(
  {
    "&": {
      height: "100%",
      backgroundColor: "var(--bg)",
      color: "var(--text-dim)",
      fontFamily: "var(--mono)",
      fontSize: "14px",
      lineHeight: "1.75",
    },
    ".cm-scroller": {
      overflow: "auto",
      fontFamily: "var(--mono)",
      lineHeight: "1.75",
    },
    ".cm-content": {
      padding: "34px 44px",
      caretColor: "var(--accent)",
      maxWidth: "740px",
    },
    ".cm-line": {
      padding: "0",
    },
    ".cm-cursor, .cm-dropCursor": {
      borderLeftColor: "var(--accent)",
      borderLeftWidth: "2px",
    },
    "&.cm-focused .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection": {
      backgroundColor: "rgba(255, 138, 31, 0.22)",
    },
    ".cm-selectionMatch": {
      backgroundColor: "rgba(255, 138, 31, 0.14)",
      borderRadius: "2px",
    },
    ".cm-placeholder": {
      color: "var(--muted)",
    },
    ".cm-panels": {
      backgroundColor: "var(--panel)",
      color: "var(--text)",
      borderBottom: "1px solid var(--border)",
    },
    ".cm-panels.cm-panels-top": {
      borderBottom: "1px solid var(--border)",
    },
    ".cm-panels.cm-panels-bottom": {
      borderTop: "1px solid var(--border)",
    },
    ".cm-search": {
      padding: "6px 12px",
      fontFamily: "var(--sans)",
      fontSize: "12.5px",
    },
    ".cm-textfield": {
      backgroundColor: "var(--bg)",
      color: "var(--text)",
      border: "1px solid var(--border)",
      borderRadius: "5px",
      padding: "3px 7px",
      fontSize: "12.5px",
    },
    ".cm-textfield:focus": {
      outline: "none",
      borderColor: "var(--accent)",
    },
    ".cm-button": {
      backgroundImage: "none",
      backgroundColor: "var(--raised)",
      color: "var(--text)",
      border: "1px solid var(--border)",
      borderRadius: "5px",
      padding: "3px 8px",
      fontSize: "12px",
      cursor: "pointer",
    },
    ".cm-button:hover": {
      backgroundColor: "var(--hover)",
    },
    ".cm-searchMatch": {
      backgroundColor: "rgba(255, 138, 31, 0.25)",
      outline: "1px solid rgba(255, 138, 31, 0.5)",
    },
    ".cm-searchMatch.cm-searchMatch-selected": {
      backgroundColor: "rgba(255, 138, 31, 0.45)",
    },
  },
  { dark: true },
);

const amintireHighlight = HighlightStyle.define([
  {
    tag: tags.heading1,
    color: "var(--text)",
    fontWeight: "700",
    fontSize: "20px",
    lineHeight: "1.45",
  },
  {
    tag: tags.heading2,
    color: "var(--text)",
    fontWeight: "650",
    fontSize: "16px",
    lineHeight: "1.55",
  },
  {
    tag: [tags.heading3, tags.heading4, tags.heading5, tags.heading6, tags.heading],
    color: "var(--text)",
    fontWeight: "600",
    fontSize: "15px",
  },
  {
    tag: [tags.processingInstruction, tags.meta, tags.contentSeparator],
    color: "var(--accent)",
    opacity: "0.7",
  },
  {
    tag: [tags.link, tags.url],
    color: "var(--accent)",
  },
  {
    tag: tags.monospace,
    color: "#e7c38f",
    backgroundColor: "#1e1a16",
    borderRadius: "3px",
    padding: "0 3px",
  },
  {
    tag: tags.strong,
    color: "var(--text)",
    fontWeight: "700",
  },
  {
    tag: tags.emphasis,
    color: "var(--text)",
    fontStyle: "italic",
  },
  {
    tag: tags.strikethrough,
    color: "var(--muted)",
    textDecoration: "line-through",
  },
  {
    tag: tags.quote,
    color: "var(--muted)",
  },
  // Code block tokens
  { tag: tags.keyword, color: "#ff9d4d" },
  { tag: [tags.string, tags.special(tags.string)], color: "#a8cf8c" },
  { tag: [tags.number, tags.bool, tags.atom], color: "#e7c38f" },
  { tag: [tags.comment, tags.lineComment, tags.blockComment], color: "#6d655d", fontStyle: "italic" },
  { tag: [tags.function(tags.variableName), tags.propertyName], color: "#f0c674" },
  { tag: [tags.typeName, tags.className, tags.tagName], color: "#e09f7d" },
  { tag: [tags.operator, tags.punctuation], color: "#9e948a" },
]);

interface MarkdownEditorProps {
  docKey: string;
  initialContent: string;
  onChange: (content: string) => void;
  onSaveNow: () => void;
}

export function MarkdownEditor({
  docKey,
  initialContent,
  onChange,
  onSaveNow,
}: MarkdownEditorProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView | null>(null);
  const onChangeRef = useRef(onChange);
  const onSaveNowRef = useRef(onSaveNow);
  const lastAppliedKeyRef = useRef<string | null>(null);

  onChangeRef.current = onChange;
  onSaveNowRef.current = onSaveNow;

  const buildState = (doc: string) =>
    EditorState.create({
      doc,
      extensions: [
        history(),
        drawSelection(),
        highlightSpecialChars(),
        bracketMatching(),
        search(),
        highlightSelectionMatches(),
        EditorView.lineWrapping,
        markdown({ base: markdownLanguage, codeLanguages: languages }),
        amintireTheme,
        syntaxHighlighting(amintireHighlight),
        wikilinkPlugin,
        placeholder("Start writing a memory…"),
        keymap.of([
          {
            key: "Mod-s",
            run: () => {
              onSaveNowRef.current();
              return true;
            },
          },
          indentWithTab,
          ...defaultKeymap,
          ...historyKeymap,
          ...searchKeymap,
        ]),
        EditorView.updateListener.of((update) => {
          if (update.docChanged) {
            onChangeRef.current(update.state.doc.toString());
          }
        }),
      ],
    });

  // Mount EditorView once and destroy on unmount
  useEffect(() => {
    const parent = hostRef.current;
    if (!parent) return;

    const view = new EditorView({
      state: buildState(initialContent),
      parent,
    });
    viewRef.current = view;
    lastAppliedKeyRef.current = docKey;

    return () => {
      view.destroy();
      viewRef.current = null;
      lastAppliedKeyRef.current = null;
    };
    // Mount once; document swaps happen in the docKey effect below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Recreate EditorState (doc + history) when switching notes without recreating the EditorView
  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    if (lastAppliedKeyRef.current === docKey) return;

    view.setState(buildState(initialContent));
    lastAppliedKeyRef.current = docKey;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [docKey]);

  return <div ref={hostRef} className="cm-host" />;
}
