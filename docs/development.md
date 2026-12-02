# Development

## Prerequisites
Node 20+ with pnpm, Rust (stable), [uv](https://docs.astral.sh/uv/), and git. qmd is optional (`npm i -g @tobilu/qmd`).

```bash
pnpm install
uv sync
pnpm tauri dev          # starts Vite, the Rust shell, and the Python backend via uv
```

Frontend only, in a browser: run `pnpm backend:dev` and `pnpm dev` in separate terminals, then open http://localhost:1420. Tauri-only features fall back to browser equivalents.

## Tests & checks
```bash
pnpm backend:test                       # pytest (no network: tests use a fake embedder)
pnpm exec tsc --noEmit && pnpm build    # frontend
(cd frontend && cargo check)            # Rust shell
```

## Building releases

### Local builds

Each platform builds the Python sidecar with PyInstaller (`backend-src/pyinstaller.py` → `frontend/binaries/api-<rustc host triple>[.exe]`), then runs `tauri build` with `frontend/tauri.release.conf.json`. Bundles end up in `frontend/target/release/bundle/`.

- **macOS (Apple Silicon or Intel):**
  ```bash
  pnpm release:mac        # builds .app and .dmg (ad-hoc signed)
  ```
  `frontend/Entitlements.plist` is required. The PyInstaller one-file sidecar unpacks `libpython` into a temp dir at launch, and without `disable-library-validation` the hardened runtime refuses to load it (the error is "different Team IDs"), so the backend never starts.

- **Linux (x64):**
  Install the Tauri system libraries first (Debian/Ubuntu):
  ```bash
  sudo apt-get install -y libwebkit2gtk-4.1-dev libappindicator3-dev librsvg2-dev patchelf libgtk-3-dev build-essential file
  pnpm release:linux      # builds .AppImage and .deb
  ```

- **Windows (x64):**
  ```powershell
  pnpm release:win        # builds NSIS (*_x64-setup.exe) and .msi
  ```

### Automated multi-OS releases (CI)

Push a `v*` tag to build all platforms (macOS arm64 & x64, Linux x64, Windows x64) and publish them to GitHub Releases via `.github/workflows/release.yml`:

```bash
git tag v0.2.0
git push origin v0.2.0
```

You can also trigger the workflow manually from the GitHub Actions tab (`workflow_dispatch`).

### Testing the installers against a local build

- **macOS:**
  ```bash
  AMINTIRE_DMG=frontend/target/release/bundle/dmg/Amintire_0.1.0_aarch64.dmg AMINTIRE_APP_DIR=/tmp/apps AMINTIRE_NO_OPEN=1 bash install.sh
  ```
- **Linux:**
  ```bash
  AMINTIRE_APPIMAGE=frontend/target/release/bundle/appimage/Amintire_0.1.0_amd64.AppImage AMINTIRE_BIN_DIR=/tmp/bin AMINTIRE_NO_OPEN=1 bash install.sh
  ```
- **Windows (PowerShell):**
  ```powershell
  $env:AMINTIRE_SETUP = "frontend\target\release\bundle\nsis\Amintire_0.1.0_x64-setup.exe"; $env:AMINTIRE_NO_OPEN = "1"; .\install.ps1
  ```

## Logo
The pixel-art mascot is defined once as an ASCII map in `scripts/make_logo.py`. Running it regenerates `public/logo.svg`, `docs/assets/*` and `frontend/icons/app-icon.png`. Then run `pnpm tauri icon frontend/icons/app-icon.png -o frontend/icons` to regenerate the icon set.

## Commit style
Commits are made per major update, and there are no co-author trailers.
