import { open } from "@tauri-apps/plugin-dialog";
import { openUrl } from "@tauri-apps/plugin-opener";

export function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

export async function pickDirectory(title = "Choose your memory folder"): Promise<string | null> {
  if (isTauri()) {
    const selected = await open({
      directory: true,
      multiple: false,
      title,
    });
    if (Array.isArray(selected)) {
      return selected[0] ?? null;
    }
    return selected ?? null;
  }

  const entered = window.prompt(`${title}\nEnter the full folder path:`);
  if (!entered) {
    return null;
  }
  const trimmed = entered.trim();
  return trimmed.length > 0 ? trimmed : null;
}

export async function openExternalUrl(url: string): Promise<void> {
  if (isTauri()) {
    await openUrl(url);
    return;
  }

  if (url.startsWith("mailto:")) {
    window.location.href = url;
    return;
  }

  window.open(url, "_blank", "noopener,noreferrer");
}

export function abbreviatePath(fullPath: string): string {
  return fullPath.replace(/^\/Users\/[^/]+/, "~").replace(/^\/home\/[^/]+/, "~");
}

export function baseName(path: string): string {
  const cleaned = path.replace(/\/+$/, "");
  const idx = cleaned.lastIndexOf("/");
  return idx >= 0 ? cleaned.slice(idx + 1) : cleaned;
}

export function parentDir(path: string): string {
  const cleaned = path.replace(/\/+$/, "");
  const idx = cleaned.lastIndexOf("/");
  return idx >= 0 ? cleaned.slice(0, idx) : "";
}

export function parseRepoLabel(remoteUrl: string | null | undefined): string | null {
  if (!remoteUrl) return null;
  const trimmed = remoteUrl.trim().replace(/\/+$/, "").replace(/\.git$/i, "");
  // git@github.com:owner/repo
  const sshMatch = trimmed.match(/[:/]([^/:]+\/[^/:]+)$/);
  if (sshMatch) {
    return sshMatch[1];
  }
  return trimmed;
}
