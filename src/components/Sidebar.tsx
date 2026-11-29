import { useApp } from "../state/AppContext";
import { FileTree } from "./FileTree";
import { NewFolderIcon, NewNoteIcon } from "./Icons";
import { SearchPanel } from "./SearchPanel";

export function Sidebar() {
  const { sidebarTab, setSidebarTab, requestNewItem } = useApp();

  return (
    <aside className="sidebar" aria-label="Memory navigation">
      <div className="tabs" role="tablist" aria-label="Sidebar mode">
        <button
          type="button"
          role="tab"
          aria-selected={sidebarTab === "files"}
          className={sidebarTab === "files" ? "on" : undefined}
          onClick={() => setSidebarTab("files")}
        >
          Files
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={sidebarTab === "search"}
          className={sidebarTab === "search" ? "on" : undefined}
          onClick={() => setSidebarTab("search")}
        >
          Search
        </button>
      </div>

      {sidebarTab === "files" ? (
        <>
          <div className="side-head">
            <span>Memories</span>
            <span className="icons">
              <button
                type="button"
                className="ib"
                aria-label="New note"
                title="New note (⌘N)"
                onClick={() => requestNewItem("file")}
              >
                <NewNoteIcon />
              </button>
              <button
                type="button"
                className="ib"
                aria-label="New folder"
                title="New folder"
                onClick={() => requestNewItem("dir")}
              >
                <NewFolderIcon />
              </button>
            </span>
          </div>
          <FileTree />
        </>
      ) : (
        <SearchPanel />
      )}
    </aside>
  );
}
