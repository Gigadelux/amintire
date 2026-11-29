import { useEffect } from "react";
import { EditorPane } from "./components/EditorPane";
import { Onboarding } from "./components/Onboarding";
import { Sidebar } from "./components/Sidebar";
import { StatusBar } from "./components/StatusBar";
import { ToastStack } from "./components/Toast";
import { TopBar } from "./components/TopBar";
import { AppProvider, useApp } from "./state/AppContext";

function AppShell() {
  const { bootState, vault, focusSearch, requestNewItem } = useApp();
  const hasVault = Boolean(vault?.path && vault.initialized);

  useEffect(() => {
    if (bootState !== "ready" || !hasVault) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      if (!mod || e.altKey) return;

      const key = e.key.toLowerCase();

      if (e.shiftKey && key === "f") {
        e.preventDefault();
        focusSearch();
        return;
      }

      if (!e.shiftKey && key === "p") {
        e.preventDefault();
        focusSearch();
        return;
      }

      if (!e.shiftKey && key === "n") {
        e.preventDefault();
        requestNewItem("file");
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [bootState, hasVault, focusSearch, requestNewItem]);

  if (bootState === "booting") {
    return (
      <div className="boot-screen">
        <div className="boot-drag" data-tauri-drag-region />
        <div className="boot-center">
          <img src="/logo.svg" alt="Amintire" className="boot-logo" />
          <span className="boot-label">waking up the memory…</span>
        </div>
      </div>
    );
  }

  if (!hasVault) {
    return (
      <div className="app-shell">
        <TopBar minimal />
        <Onboarding />
        <StatusBar />
        <ToastStack />
      </div>
    );
  }

  return (
    <div className="app-shell">
      <TopBar />
      <div className="body">
        <Sidebar />
        <EditorPane />
      </div>
      <StatusBar />
      <ToastStack />
    </div>
  );
}

export default function App() {
  return (
    <AppProvider>
      <AppShell />
    </AppProvider>
  );
}
