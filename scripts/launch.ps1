# Launch AI Music Studio V2 Desktop (Electron + local FastAPI backend sidecar)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location "$RepoRoot\apps\desktop"
try {
    if (-not (Test-Path "dist\index.html")) {
        npm run build
    }
    npm run electron
} finally {
    Pop-Location
}
