# Installing Amintire

## One-line install (macOS, Apple Silicon)

```bash
curl -fsSL https://raw.githubusercontent.com/Gigadelux/amintire/main/install.sh | bash
```

The script:

1. downloads the latest `.dmg` from [GitHub Releases](https://github.com/Gigadelux/amintire/releases)
2. copies **Amintire.app** into `/Applications` (or `~/Applications` if you are not an admin)
3. removes the macOS *quarantine* flag. Amintire is open source and ad-hoc signed, not notarized by Apple, so without this step macOS would say the app "can't be opened"
4. installs [qmd](https://github.com/tobi/qmd) for keyword search if Node.js is available (optional, since vector search works without it)

Options (set them before `bash`):

| Variable | Effect |
| --- | --- |
| `AMINTIRE_VERSION=v0.1.0` | install a specific version |
| `AMINTIRE_SKIP_QMD=1` | don't install qmd |
| `AMINTIRE_APP_DIR=~/Apps` | install somewhere else |
| `AMINTIRE_DMG=./Amintire.dmg` | install from a .dmg you already downloaded |
| `AMINTIRE_NO_OPEN=1` | don't launch the app afterwards |

Example: `curl -fsSL …/install.sh | AMINTIRE_SKIP_QMD=1 bash`

## Manual install

1. Download `Amintire_x.y.z_aarch64.dmg` from Releases and drag the app to Applications.
2. Run once in Terminal: `xattr -dr com.apple.quarantine /Applications/Amintire.app`
   (or right-click the app → **Open** → **Open**).

## First launch

The first time you open a vault, Amintire downloads the small embedding model (~70 MB, `BAAI/bge-small-en-v1.5`) into `~/Library/Application Support/Amintire/models`. After that, everything runs offline.

## Requirements

- macOS 11+ on Apple Silicon
- `git` for GitHub backups (`xcode-select --install`)
- optional: `gh` (GitHub CLI) logged in, so the repository picker can list your repos
- optional: Node.js + `qmd` for keyword search

## Uninstall

```bash
rm -rf /Applications/Amintire.app ~/Library/Application\ Support/Amintire
```
Your vault folders are never touched. Delete `<vault>/.amintire/` to drop a vault's search index.
