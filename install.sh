#!/usr/bin/env bash
# Amintire installer for macOS (Apple Silicon & Intel) and Linux (x86_64).
#
#   curl -fsSL https://raw.githubusercontent.com/Gigadelux/amintire/main/install.sh | bash
#
# What it does:
#   macOS:
#     1. downloads the latest Amintire .dmg for your architecture from GitHub Releases
#     2. copies Amintire.app into /Applications (or ~/Applications without admin rights)
#     3. clears the macOS quarantine flag so Gatekeeper does not block the (ad-hoc signed) app
#   Linux (x86_64):
#     1. downloads the latest Amintire .AppImage from GitHub Releases
#     2. installs it to ~/.local/bin/amintire and adds a desktop launcher + icon
#   Both:
#     - optionally installs qmd (keyword search engine) if Node.js is available
#
# Environment overrides:
#   AMINTIRE_VERSION=v0.1.0         install a specific tag instead of the latest
#   AMINTIRE_SKIP_QMD=1             do not install qmd
#   AMINTIRE_APP_DIR=...            macOS: install into a custom folder
#   AMINTIRE_DMG=/path.dmg          macOS: install from a local .dmg instead of downloading
#   AMINTIRE_BIN_DIR=...            Linux: install binary into a custom folder (default ~/.local/bin)
#   AMINTIRE_APPIMAGE=/path.AppImage Linux: install from a local .AppImage instead of downloading
#   AMINTIRE_NO_OPEN=1              don't launch the app when done
set -euo pipefail

REPO="Gigadelux/amintire"
APP_NAME="Amintire.app"
ICON_URL="https://raw.githubusercontent.com/Gigadelux/amintire/main/frontend/icons/128x128.png"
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

OS="$(uname -s)"
ARCH="$(uname -m)"

case "$OS" in
  Darwin)
    case "$ARCH" in
      arm64|aarch64) ARCH_PATTERN='aarch64|arm64|universal' ;;
      x86_64)        ARCH_PATTERN='x64|x86_64|universal' ;;
      *) die "Unsupported macOS architecture: $ARCH (supported: arm64, x86_64)." ;;
    esac
    ;;
  Linux)
    case "$ARCH" in
      x86_64|amd64) ARCH_PATTERN='amd64|x86_64' ;;
      *) die "Unsupported Linux architecture: $ARCH (currently x86_64 only)." ;;
    esac
    ;;
  MINGW*|MSYS*|CYGWIN*)
    die "On Windows, install with PowerShell: irm https://raw.githubusercontent.com/Gigadelux/amintire/main/install.ps1 | iex"
    ;;
  *)
    die "Unsupported OS: $OS. Supported: macOS, Linux (x86_64). On Windows, run in PowerShell: irm https://raw.githubusercontent.com/Gigadelux/amintire/main/install.ps1 | iex"
    ;;
esac

command -v curl >/dev/null || die "curl is required."

TMP="$(mktemp -d)"
MOUNT=""
cleanup() {
  if [[ -n "${MOUNT:-}" ]]; then
    hdiutil detach "$MOUNT" -quiet >/dev/null 2>&1 || true
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT

fetch_release_json() {
  if [[ -n "${AMINTIRE_VERSION:-}" ]]; then
    API="https://api.github.com/repos/$REPO/releases/tags/$AMINTIRE_VERSION"
    say "Looking up release $AMINTIRE_VERSION…"
  else
    API="https://api.github.com/repos/$REPO/releases/latest"
    say "Looking up the latest release…"
  fi
  JSON="$(curl -fsSL -H 'Accept: application/vnd.github+json' "$API")" || die "Could not reach GitHub releases ($API)."
  TAG="$(printf '%s' "$JSON" | grep -o '"tag_name": *"[^"]*"' | head -1 | sed -E 's/.*"([^"]+)"$/\1/' || true)"
}

install_macos() {
  # ── 1. find the release asset ─────────────────────────────────────────────
  if [[ -n "${AMINTIRE_DMG:-}" ]]; then
    [[ -f "$AMINTIRE_DMG" ]] || die "AMINTIRE_DMG not found: $AMINTIRE_DMG"
    cp "$AMINTIRE_DMG" "$TMP/Amintire.dmg"
    TAG="local"
  else
    fetch_release_json
    DMG_URL="$(printf '%s' "$JSON" | grep -o '"browser_download_url": *"[^"]*\.dmg"' | grep -iE "$ARCH_PATTERN" | head -1 | sed -E 's/.*"(https[^"]+)"/\1/' || true)"
    [[ -n "$DMG_URL" ]] || die "No .dmg for $ARCH found in release ${TAG:-}."

    # ── 2. download + mount ─────────────────────────────────────────────────
    say "Downloading Amintire ${TAG:-} ($ARCH)…"
    curl -fL --progress-bar -o "$TMP/Amintire.dmg" "$DMG_URL" || die "Download failed."
  fi

  MOUNT="$(hdiutil attach -nobrowse -readonly -noautoopen "$TMP/Amintire.dmg" 2>/dev/null | awk -F'\t' '/\/Volumes\//{print $NF; exit}')"
  [[ -d "$MOUNT/$APP_NAME" ]] || die "Amintire.app not found inside the disk image."

  # ── 3. install ────────────────────────────────────────────────────────────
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

  READY_HINT="Open it from your Applications folder."
}

install_linux() {
  # ── 1. find the release asset ─────────────────────────────────────────────
  if [[ -n "${AMINTIRE_APPIMAGE:-}" ]]; then
    [[ -f "$AMINTIRE_APPIMAGE" ]] || die "AMINTIRE_APPIMAGE not found: $AMINTIRE_APPIMAGE"
    cp "$AMINTIRE_APPIMAGE" "$TMP/Amintire.AppImage"
    TAG="local"
  else
    fetch_release_json
    APPIMAGE_URL="$(printf '%s' "$JSON" | grep -o '"browser_download_url": *"[^"]*\.AppImage"' | grep -iE "$ARCH_PATTERN" | head -1 | sed -E 's/.*"(https[^"]+)"/\1/' || true)"
    if [[ -z "$APPIMAGE_URL" ]]; then
      APPIMAGE_URL="$(printf '%s' "$JSON" | grep -o '"browser_download_url": *"[^"]*\.AppImage"' | head -1 | sed -E 's/.*"(https[^"]+)"/\1/' || true)"
    fi
    [[ -n "$APPIMAGE_URL" ]] || die "No .AppImage found in release ${TAG:-}."

    # ── 2. download ─────────────────────────────────────────────────────────
    say "Downloading Amintire ${TAG:-} ($ARCH)…"
    curl -fL --progress-bar -o "$TMP/Amintire.AppImage" "$APPIMAGE_URL" || die "Download failed."
  fi

  # ── 3. install binary + desktop entry ─────────────────────────────────────
  BIN_DIR="${AMINTIRE_BIN_DIR:-$HOME/.local/bin}"
  mkdir -p "$BIN_DIR"
  BIN_PATH="$BIN_DIR/amintire"

  if command -v pgrep >/dev/null 2>&1 && pgrep -x "amintire" >/dev/null 2>&1; then
    say "Closing the running Amintire…"
    pkill -x "amintire" >/dev/null 2>&1 || true
    sleep 1
  fi

  cp "$TMP/Amintire.AppImage" "$BIN_PATH"
  chmod +x "$BIN_PATH"
  ok "Installed to $BIN_PATH"

  ICON_DIR="$HOME/.local/share/icons/hicolor/128x128/apps"
  mkdir -p "$ICON_DIR"
  curl -fsSL "$ICON_URL" -o "$ICON_DIR/amintire.png" 2>/dev/null || true

  DESKTOP_DIR="$HOME/.local/share/applications"
  mkdir -p "$DESKTOP_DIR"
  cat > "$DESKTOP_DIR/amintire.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Amintire
Comment=Markdown memory for your AI agents
Exec=$BIN_PATH
Icon=amintire
Terminal=false
Categories=Office;Utility;
StartupWMClass=amintire
DESKTOP
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
  fi
  ok "Desktop entry created at $DESKTOP_DIR/amintire.desktop"

  case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *)
      say "Note: $BIN_DIR is not on your PATH. Add it to your shell profile:"
      say "  ${BOLD}export PATH=\"$BIN_DIR:\$PATH\"${RESET}"
      ;;
  esac

  LDCONFIG_BIN="$(command -v ldconfig 2>/dev/null || true)"
  [[ -z "$LDCONFIG_BIN" && -x /sbin/ldconfig ]] && LDCONFIG_BIN="/sbin/ldconfig"
  [[ -z "$LDCONFIG_BIN" && -x /usr/sbin/ldconfig ]] && LDCONFIG_BIN="/usr/sbin/ldconfig"
  if [[ -n "$LDCONFIG_BIN" ]] && ! "$LDCONFIG_BIN" -p 2>/dev/null | grep -q 'libfuse\.so\.2'; then
    say "Note: libfuse2 (libfuse.so.2) was not detected. AppImages need FUSE 2 to run."
    say "  Install it (e.g. ${BOLD}sudo apt install libfuse2${RESET} on Ubuntu/Debian), or run with ${BOLD}--appimage-extract-and-run${RESET}."
  fi

  READY_HINT="Launch it from your application menu or run ${BOLD}$BIN_PATH${RESET}."
}

if [[ "$OS" == "Darwin" ]]; then
  install_macos
else
  install_linux
fi

# ── 4. optional helpers ─────────────────────────────────────────────────────
if ! command -v git >/dev/null 2>&1 || ! git --version >/dev/null 2>&1; then
  if [[ "$OS" == "Darwin" ]]; then
    say "git is needed for GitHub backups. Install it with: ${BOLD}xcode-select --install${RESET}"
  else
    say "git is needed for GitHub backups. Install it with your package manager (e.g. ${BOLD}sudo apt install git${RESET})."
  fi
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

${BOLD}Amintire is ready.${RESET} ${READY_HINT}
While the app is open, your agents can reach its MCP server:

  ${ORANGE}claude mcp add --transport http amintire http://127.0.0.1:47821/mcp/${RESET}

  or in any MCP client config:
  ${DIM}{ "mcpServers": { "amintire": { "url": "http://127.0.0.1:47821/mcp/" } } }${RESET}

DONE

if [[ -z "${AMINTIRE_NO_OPEN:-}" ]]; then
  if [[ "$OS" == "Darwin" ]]; then
    open "$DEST/$APP_NAME" >/dev/null 2>&1 || true
  else
    nohup "$BIN_PATH" </dev/null >/dev/null 2>&1 &
  fi
fi
