# Amintire installer for Windows (x64, PowerShell 5.1+).
#
#   irm https://raw.githubusercontent.com/Gigadelux/amintire/main/install.ps1 | iex
#
# What it does:
#   1. downloads the latest Amintire NSIS installer (*_x64-setup.exe) from GitHub Releases
#   2. unblocks the downloaded file (clears Mark-of-the-Web for the unsigned installer)
#   3. runs a silent per-user install (no administrator rights required)
#   4. optionally installs qmd (keyword search engine) if Node.js / npm is available
#
# Environment overrides:
#   $env:AMINTIRE_VERSION = "v0.1.0"      install a specific tag instead of the latest
#   $env:AMINTIRE_SKIP_QMD = "1"          do not install qmd
#   $env:AMINTIRE_SETUP = "C:\path.exe"   install from a local installer instead of downloading
#   $env:AMINTIRE_NO_OPEN = "1"           don't launch the app when done

& {
    $ErrorActionPreference = 'Stop'
    $Repo = 'Gigadelux/amintire'

    function Say($Message) {
        Write-Host "[>] " -ForegroundColor DarkYellow -NoNewline
        Write-Host $Message
    }

    function Ok($Message) {
        Write-Host "[ok] " -ForegroundColor DarkYellow -NoNewline
        Write-Host $Message
    }

    function Die($Message) {
        Write-Host "[x] $Message" -ForegroundColor Red
        throw $Message
    }

    Write-Host ""
    Write-Host "   +-----------+" -ForegroundColor DarkYellow
    Write-Host "   |  [===]   \\" -ForegroundColor DarkYellow -NoNewline
    Write-Host "    amintire" -ForegroundColor White
    Write-Host "   |  [___]    |" -ForegroundColor DarkYellow -NoNewline
    Write-Host "    markdown memory for your AI agents" -ForegroundColor Gray
    Write-Host "   | +-------+ |" -ForegroundColor DarkYellow
    Write-Host "   | | *   * | |" -ForegroundColor DarkYellow
    Write-Host "   +-----------+" -ForegroundColor DarkYellow
    Write-Host "      ==   ==" -ForegroundColor DarkYellow
    Write-Host ""

    # Ensure TLS 1.2 for GitHub API and asset downloads on PowerShell 5.1.
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $setupPath = $null
    $isTempSetup = $false

    try {
        # -- 1. find / download installer ------------------------------------
        if ($env:AMINTIRE_SETUP) {
            if (-not (Test-Path -LiteralPath $env:AMINTIRE_SETUP)) {
                Die "AMINTIRE_SETUP not found: $($env:AMINTIRE_SETUP)"
            }
            $setupPath = (Resolve-Path -LiteralPath $env:AMINTIRE_SETUP).Path
            Say "Using local installer: $setupPath"
        } else {
            if ($env:AMINTIRE_VERSION) {
                $api = "https://api.github.com/repos/$Repo/releases/tags/$($env:AMINTIRE_VERSION)"
                Say "Looking up release $($env:AMINTIRE_VERSION)..."
            } else {
                $api = "https://api.github.com/repos/$Repo/releases/latest"
                Say "Looking up the latest release..."
            }

            $headers = @{
                'Accept'     = 'application/vnd.github+json'
                'User-Agent' = 'Amintire-Installer'
            }

            try {
                $release = Invoke-RestMethod -Uri $api -Headers $headers -Method Get
            } catch {
                Die "Could not reach GitHub releases ($api): $($_.Exception.Message)"
            }

            $tag = $release.tag_name
            $asset = $release.assets | Where-Object { $_.name -match '_x64-setup\.exe$' } | Select-Object -First 1
            if (-not $asset) {
                Die "No Windows NSIS installer (*_x64-setup.exe) found in release $tag."
            }

            $setupPath = Join-Path $env:TEMP $asset.name
            $isTempSetup = $true

            Say "Downloading Amintire $tag ($($asset.name))..."
            $prevProgress = $ProgressPreference
            try {
                $ProgressPreference = 'SilentlyContinue'
                Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $setupPath -Headers $headers -UseBasicParsing
            } catch {
                Die "Download failed: $($_.Exception.Message)"
            } finally {
                $ProgressPreference = $prevProgress
            }
        }

        # Remove Mark-of-the-Web so SmartScreen does not block the unsigned installer.
        Unblock-File -Path $setupPath -ErrorAction SilentlyContinue

        # -- 2. stop running instance ----------------------------------------
        $running = Get-Process -Name 'Amintire', 'amintire' -ErrorAction SilentlyContinue
        if ($running) {
            Say "Closing the running Amintire..."
            foreach ($proc in $running) {
                $null = $proc.CloseMainWindow()
            }
            Start-Sleep -Seconds 1
            Get-Process -Name 'Amintire', 'amintire' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 1
        }

        # -- 3. install silently (per-user, no admin) ------------------------
        Say "Installing Amintire..."
        $installer = Start-Process -FilePath $setupPath -ArgumentList '/S' -Wait -PassThru
        if ($installer.ExitCode -ne 0) {
            Die "Installer exited with code $($installer.ExitCode)."
        }
        Ok "Installed Amintire"
    } finally {
        if ($isTempSetup -and $setupPath -and (Test-Path -LiteralPath $setupPath)) {
            Remove-Item -LiteralPath $setupPath -Force -ErrorAction SilentlyContinue
        }
    }

    # -- 4. optional helpers -------------------------------------------------
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Say "git is needed for GitHub backups. Install it with: winget install Git.Git"
    }

    if (-not $env:AMINTIRE_SKIP_QMD -and -not (Get-Command qmd -ErrorAction SilentlyContinue)) {
        if (Get-Command npm -ErrorAction SilentlyContinue) {
            Say "Installing qmd (keyword search)..."
            $prevEap = $ErrorActionPreference
            try {
                $ErrorActionPreference = 'Continue'
                & npm install -g '@tobilu/qmd' *> $null
                $npmExit = $LASTEXITCODE
            } catch {
                $npmExit = 1
            } finally {
                $ErrorActionPreference = $prevEap
            }
            if ($npmExit -eq 0) {
                Ok "qmd installed"
            } else {
                Say "Could not install qmd. Amintire still works with vector search only. Install it later with: npm i -g @tobilu/qmd"
            }
        } else {
            Say "Optional: install Node.js and run 'npm i -g @tobilu/qmd' for keyword search (vector search works without it)."
        }
    }

    Write-Host ""
    Write-Host "Amintire is ready." -ForegroundColor White -NoNewline
    Write-Host " Open it from the Start menu."
    Write-Host "While the app is open, your agents can reach its MCP server:"
    Write-Host ""
    Write-Host "  claude mcp add --transport http amintire http://127.0.0.1:47821/mcp/" -ForegroundColor DarkYellow
    Write-Host ""
    Write-Host "  or in any MCP client config:"
    Write-Host '  { "mcpServers": { "amintire": { "url": "http://127.0.0.1:47821/mcp/" } } }' -ForegroundColor Gray
    Write-Host ""

    if (-not $env:AMINTIRE_NO_OPEN) {
        $candidates = @(
            (Join-Path $env:LOCALAPPDATA 'Amintire\Amintire.exe'),
            (Join-Path $env:LOCALAPPDATA 'Programs\Amintire\Amintire.exe')
        )
        $exe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if ($exe) {
            Start-Process -FilePath $exe
        }
    }
}
