# Installing Amintire

Prebuilt releases for macOS (Apple Silicon & Intel), Linux (x64), and Windows (x64) are published on [GitHub Releases](https://github.com/Gigadelux/amintire/releases).

## macOS (Apple Silicon & Intel)

### One-line install

```bash
curl -fsSL https://raw.githubusercontent.com/Gigadelux/amintire/main/install.sh | bash
```

The script:

1. detects Apple Silicon (`arm64`) or Intel (`x86_64`) and downloads the matching `.dmg` from [GitHub Releases](https://github.com/Gigadelux/amintire/releases)
2. copies **Amintire.app** into `/Applications` (or `~/Applications` if you are not an admin)
3. removes the macOS *quarantine* flag and verifies the ad-hoc signature. Amintire is open source and ad-hoc signed, not notarized by Apple, so without this step macOS would say the app "can't be opened"
4. installs [qmd](https://github.com/tobi/qmd) for keyword search if Node.js is available (optional, since vector search works without it)

Options (set them before `bash`):

| Variable | Effect |
| --- | --- |
| `AMINTIRE_VERSION=v0.1.0` | install a specific version |
| `AMINTIRE_SKIP_QMD=1` | don't install qmd |
| `AMINTIRE_APP_DIR=~/Apps` | install somewhere else |
| `AMINTIRE_DMG=./Amintire.dmg` | install from a `.dmg` you already downloaded |
| `AMINTIRE_NO_OPEN=1` | don't launch the app afterwards |

Example: `curl -fsSL https://raw.githubusercontent.com/Gigadelux/amintire/main/install.sh | AMINTIRE_SKIP_QMD=1 bash`

### Manual install (macOS)

1. Download `Amintire_x.y.z_aarch64.dmg` (Apple Silicon) or `Amintire_x.y.z_x64.dmg` (Intel) from Releases and drag **Amintire.app** to Applications.
2. Run once in Terminal: `xattr -dr com.apple.quarantine /Applications/Amintire.app`
   (or right-click the app → **Open** → **Open**).

---

## Linux (x64)

### One-line install

```bash
curl -fsSL https://raw.githubusercontent.com/Gigadelux/amintire/main/install.sh | bash
```

The script:

1. downloads the latest `.AppImage` from [GitHub Releases](https://github.com/Gigadelux/amintire/releases)
2. installs it to `~/.local/bin/amintire` and marks it executable
3. downloads the icon to `~/.local/share/icons/hicolor/128x128/apps/amintire.png` and creates a desktop launcher at `~/.local/share/applications/amintire.desktop`
4. warns if `~/.local/bin` is not on your `PATH` or if `libfuse2` is missing
5. installs [qmd](https://github.com/tobi/qmd) for keyword search if Node.js is available

Options (set them before `bash`):

| Variable | Effect |
| --- | --- |
| `AMINTIRE_VERSION=v0.1.0` | install a specific version |
| `AMINTIRE_SKIP_QMD=1` | don't install qmd |
| `AMINTIRE_BIN_DIR=~/bin` | install binary somewhere else (default `~/.local/bin`) |
| `AMINTIRE_APPIMAGE=./Amintire.AppImage` | install from a local `.AppImage` |
| `AMINTIRE_NO_OPEN=1` | don't launch the app afterwards |

### Manual install (Linux)

- **AppImage**: download `Amintire_x.y.z_amd64.AppImage` from Releases, `chmod +x` it, and run it directly.
- **Debian / Ubuntu (`.deb`)**: download `Amintire_x.y.z_amd64.deb` and install with `sudo apt install ./Amintire_x.y.z_amd64.deb`.

### Linux notes (`libfuse2` & WebKitGTK)

- **FUSE 2 (`libfuse2`)**: AppImages require `libfuse.so.2`. On Ubuntu 22.04+ / Debian 12+, install it with `sudo apt install libfuse2` (or `libfuse2t64` on Ubuntu 24.04+). Alternatively, run the AppImage with `--appimage-extract-and-run` (or install the `.deb` package instead).
- **WebKitGTK**: Tauri v2 uses WebKitGTK 4.1 (`libwebkit2gtk-4.1-0` and `libgtk-3-0`). The `.deb` declares these dependencies automatically; if you use the AppImage on a minimal distro, make sure WebKitGTK 4.1 is installed.

---

## Windows (x64)

### One-line install (PowerShell)

```powershell
irm https://raw.githubusercontent.com/Gigadelux/amintire/main/install.ps1 | iex
```

The script (PowerShell 5.1+ compatible):

1. downloads the latest NSIS installer (`*_x64-setup.exe`) from [GitHub Releases](https://github.com/Gigadelux/amintire/releases)
2. runs `Unblock-File` to clear Windows' Mark-of-the-Web on the downloaded installer
3. runs a silent per-user install (`/S`, no administrator rights required)
4. installs [qmd](https://github.com/tobi/qmd) for keyword search if Node.js / `npm` is available

Options (set them as environment variables before running):

| Variable | Effect |
| --- | --- |
| `$env:AMINTIRE_VERSION = "v0.1.0"` | install a specific version |
| `$env:AMINTIRE_SKIP_QMD = "1"` | don't install qmd |
| `$env:AMINTIRE_SETUP = "C:\path\setup.exe"` | install from a local installer |
| `$env:AMINTIRE_NO_OPEN = "1"` | don't launch the app afterwards |

Example: `$env:AMINTIRE_SKIP_QMD = "1"; irm https://raw.githubusercontent.com/Gigadelux/amintire/main/install.ps1 | iex`

### Manual install (Windows)

Download `Amintire_x.y.z_x64-setup.exe` (NSIS, per-user) or `Amintire_x.y.z_x64_en-US.msi` from [GitHub Releases](https://github.com/Gigadelux/amintire/releases) and run it.

### Windows SmartScreen note

Amintire is open source and currently unsigned. When downloading manually in a browser, Windows Defender SmartScreen may show *"Windows protected your PC"*. Click **More info** → **Run anyway** (or right-click the installer → **Properties** → check **Unblock** before running). The PowerShell one-line installer unblocks the downloaded file automatically.

---

## First launch

The first time you open a vault, Amintire downloads the small embedding model (~70 MB, `BAAI/bge-small-en-v1.5`) into its app data directory (`~/Library/Application Support/Amintire/models` on macOS, `~/.local/share/amintire/models` on Linux (or `$XDG_DATA_HOME/amintire/models`), `%APPDATA%\Amintire\models` on Windows). After that, everything runs offline.

## Requirements

- macOS 11+ (Apple Silicon or Intel), Linux x64 (with WebKitGTK 4.1; `libfuse2` for AppImage), or Windows 10/11 x64
- `git` for GitHub backups (`xcode-select --install` on macOS, `sudo apt install git` on Debian/Ubuntu, `winget install Git.Git` on Windows)
- optional: `gh` (GitHub CLI) logged in, so the repository picker can list your repos
- optional: Node.js + `qmd` for keyword search

## Uninstall

- **macOS:**
  ```bash
  rm -rf /Applications/Amintire.app ~/Library/Application\ Support/Amintire
  ```
- **Linux (AppImage install):**
  ```bash
  rm -f ~/.local/bin/amintire ~/.local/share/applications/amintire.desktop ~/.local/share/icons/hicolor/128x128/apps/amintire.png
  rm -rf ~/.local/share/Amintire
  ```
  (If installed via `.deb`, run `sudo apt remove amintire`.)
- **Windows:** uninstall **Amintire** from **Settings → Apps → Installed apps** (and optionally delete `%LOCALAPPDATA%\Amintire`).

Your vault folders are never touched. Delete `<vault>/.amintire/` to drop a vault's search index.
