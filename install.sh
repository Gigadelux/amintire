#!/usr/bin/env bash
# Amintire installer for macOS.
#
#   curl -fsSL https://raw.githubusercontent.com/Gigadelux/amintire/main/install.sh | bash
#
# What it does:
#   1. downloads the latest Amintire .dmg from GitHub Releases
#   2. copies Amintire.app into /Applications (or ~/Applications without admin rights)
#   3. clears the macOS quarantine flag so Gatekeeper does not block the (ad-hoc signed) app
#   4. optionally installs qmd (keyword search engine) if Node.js is available
#
# Environment overrides:
#   AMINTIRE_VERSION=v0.1.0   install a specific tag instead of the latest
#   AMINTIRE_SKIP_QMD=1       do not install qmd
#   AMINTIRE_APP_DIR=...      install into a custom folder
#   AMINTIRE_DMG=/path.dmg    install from a local .dmg instead of downloading
#   AMINTIRE_NO_OPEN=1        don't launch the app when done
set -euo pipefail

REPO="Gigadelux/amintire"
APP_NAME="Amintire.app"
ORANGE=$'\033[38;5;208m'; DIM=$'\033[2m'; BOLD=$'\033[1m'; RED=$'\033[31m'; RESET=$'\033[0m'

say()  { printf '%s▸%s %s\n' "$ORANGE" "$RESET" "$*"; }
ok()   { printf '%s✓%s %s\n' "$ORANGE" "$RESET" "$*"; }
die()  { printf '%s✗ %s%s\n' "$RED" "$*" "$RESET" >&2; exit 1; }

cat <<BANNER
${ORANGE}
   ▄▄▄▄▄▄▄▄▄▄▄▄▄
   █  ▐▀▀▀▌    ▀▄    ${BOLD}amintire${RESET}${ORANGE}
   █  ▐▄▄▄▌     █    ${RESET}${DIM}markdown memory for your AI agents${RESET}${ORANGE}
   █ ▐▀▀▀▀▀▀▀▀▌ █
   █ ▐ ▪    ▪ ▌ █
   ▀▀▀▀▀▀▀▀▀▀▀▀▀▀
      ▀▀    ▀▀
${RESET}
BANNER

[[ "$(uname -s)" == "Darwin" ]] || die "Amintire currently ships for macOS only."
ARCH="$(uname -m)"
if [[ "$ARCH" != "arm64" ]]; then
  die "Only Apple Silicon (arm64) builds are published right now (found $ARCH)."
fi
command -v curl >/dev/null || die "curl is required."

TMP="$(mktemp -d)"
cleanup() {
  [[ -n "${MOUNT:-}" ]] && hdiutil detach "$MOUNT" -quiet >/dev/null 2>&1 || true
  rm -rf "$TMP"
}
trap cleanup EXIT

# ── 1. find the release asset ───────────────────────────────────────────────
if [[ -n "${AMINTIRE_DMG:-}" ]]; then
  [[ -f "$AMINTIRE_DMG" ]] || die "AMINTIRE_DMG not found: $AMINTIRE_DMG"
  cp "$AMINTIRE_DMG" "$TMP/Amintire.dmg"
  TAG="local"
else
if [[ -n "${AMINTIRE_VERSION:-}" ]]; then
  API="https://api.github.com/repos/$REPO/releases/tags/$AMINTIRE_VERSION"
else
  API="https://api.github.com/repos/$REPO/releases/latest"
fi
say "Looking up the latest release…"
JSON="$(curl -fsSL -H 'Accept: application/vnd.github+json' "$API")" || die "Could not reach GitHub releases ($API)."
DMG_URL="$(printf '%s' "$JSON" | grep -o '"browser_download_url": *"[^"]*\.dmg"' | grep -iE 'aarch64|arm64|universal' | head -1 | sed -E 's/.*"(https[^"]+)"/\1/')"
[[ -z "$DMG_URL" ]] && DMG_URL="$(printf '%s' "$JSON" | grep -o '"browser_download_url": *"[^"]*\.dmg"' | head -1 | sed -E 's/.*"(https[^"]+)"/\1/')"
[[ -n "$DMG_URL" ]] || die "No .dmg found in the release."
TAG="$(printf '%s' "$JSON" | grep -o '"tag_name": *"[^"]*"' | head -1 | sed -E 's/.*"([^"]+)"$/\1/')"

# ── 2. download + mount ─────────────────────────────────────────────────────
say "Downloading Amintire ${TAG:-}…"
curl -fL --progress-bar -o "$TMP/Amintire.dmg" "$DMG_URL" || die "Download failed."
fi
MOUNT="$(hdiutil attach -nobrowse -readonly -noautoopen "$TMP/Amintire.dmg" 2>/dev/null | awk -F'\t' '/\/Volumes\//{print $NF; exit}')"
[[ -d "$MOUNT/$APP_NAME" ]] || die "Amintire.app not found inside the disk image."

# ── 3. install ──────────────────────────────────────────────────────────────
DEST="${AMINTIRE_APP_DIR:-/Applications}"
if [[ ! -w "$DEST" ]]; then
  DEST="$HOME/Applications"; mkdir -p "$DEST"
  say "No write access to /Applications, installing into $DEST"
fi
if pgrep -xq "amintire" || pgrep -xq "Amintire"; then
  say "Closing the running Amintire…"
  osascript -e 'quit app "Amintire"' >/dev/null 2>&1 || true
  sleep 1
fi
rm -rf "$DEST/$APP_NAME"
ditto "$MOUNT/$APP_NAME" "$DEST/$APP_NAME"

# The app is ad-hoc signed (no paid Apple Developer ID), so remove the quarantine
# flag that would otherwise make Gatekeeper refuse to open it.
xattr -dr com.apple.quarantine "$DEST/$APP_NAME" 2>/dev/null || true
codesign --verify --deep "$DEST/$APP_NAME" >/dev/null 2>&1 || codesign --force --deep -s - "$DEST/$APP_NAME" >/dev/null 2>&1 || true
ok "Installed to $DEST/$APP_NAME"

# ── 4. optional helpers ─────────────────────────────────────────────────────
if ! command -v git >/dev/null 2>&1 || ! git --version >/dev/null 2>&1; then
  say "git is needed for GitHub backups. Install it with: ${BOLD}xcode-select --install${RESET}"
fi
if [[ -z "${AMINTIRE_SKIP_QMD:-}" ]] && ! command -v qmd >/dev/null 2>&1; then
  if command -v npm >/dev/null 2>&1; then
    say "Installing qmd (keyword search)…"
    if npm install -g @tobilu/qmd >/dev/null 2>&1; then ok "qmd installed"; else
      say "Could not install qmd. Amintire still works with vector search only. Install it later with: npm i -g @tobilu/qmd"
    fi
  else
    say "Optional: install Node.js and run ${BOLD}npm i -g @tobilu/qmd${RESET} for keyword search (vector search works without it)."
  fi
fi

cat <<DONE

${BOLD}Amintire is ready.${RESET} Open it from your Applications folder.
While the app is open, your agents can reach its MCP server:

  ${ORANGE}claude mcp add --transport http amintire http://127.0.0.1:47821/mcp/${RESET}

  or in any MCP client config:
  ${DIM}{ "mcpServers": { "amintire": { "url": "http://127.0.0.1:47821/mcp/" } } }${RESET}

DONE
if [[ -z "${AMINTIRE_NO_OPEN:-}" ]]; then
  open "$DEST/$APP_NAME" >/dev/null 2>&1 || true
fi
