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

## Building a release (macOS arm64)
```bash
pnpm release:mac
```
This builds the Python sidecar with PyInstaller (`backend-src/pyinstaller.py` → `frontend/binaries/api-aarch64-apple-darwin`), then runs `tauri build` with `frontend/tauri.release.conf.json`, which ad-hoc signs the result. The `.app` and `.dmg` end up in `frontend/target/release/bundle/`.

`frontend/Entitlements.plist` is required. The PyInstaller one-file sidecar unpacks `libpython` into a temp dir at launch, and without `disable-library-validation` the hardened runtime refuses to load it (the error is "different Team IDs"), so the backend never starts.

Test the installer against a local build without downloading:
```bash
AMINTIRE_DMG=frontend/target/release/bundle/dmg/Amintire_0.1.0_aarch64.dmg AMINTIRE_APP_DIR=/tmp/apps AMINTIRE_NO_OPEN=1 bash install.sh
```

## Logo
The pixel-art mascot is defined once as an ASCII map in `scripts/make_logo.py`. Running it regenerates `public/logo.svg`, `docs/assets/*` and `frontend/icons/app-icon.png`. Then run `pnpm tauri icon frontend/icons/app-icon.png -o frontend/icons` to regenerate the icon set.

## Commit style
Commits are made per major update, and there are no co-author trailers.
