# start.ps1
# ============================================================
# C Time & Space Complexity Analyzer — Single Startup Script
# Launches both the FastAPI backend (port 8000) and the
# frontend HTTP server (port 3000), then opens the browser.
# ============================================================

$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $ProjectRoot) { $ProjectRoot = "D:\time_space" }

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  C Time and Space Complexity Analyzer  " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ── Free ports if already in use ─────────────────────────────────
Write-Host "Checking ports 8000 and 3000..." -ForegroundColor DarkGray
foreach ($port in @(8000, 3000)) {
    $connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($connections) {
        foreach ($conn in $connections) {
            try {
                Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
            } catch {}
        }
        Start-Sleep -Milliseconds 400
        Write-Host "  Freed port $port" -ForegroundColor DarkGray
    }
}

# ── Start Backend (FastAPI / uvicorn) in a new window ────────────
Write-Host ""
Write-Host "Starting backend   ->  http://localhost:8000" -ForegroundColor Green
$backendCmd = "Write-Host 'BACKEND (FastAPI) — http://localhost:8000' -ForegroundColor Green; Set-Location '$ProjectRoot\backend'; python -m uvicorn main:app --reload --port 8000"
Start-Process powershell.exe -ArgumentList "-NoExit", "-Command", $backendCmd

# Give the backend 4 seconds to initialize
Write-Host "Waiting for backend to initialize (4s)..." -ForegroundColor DarkGray
Start-Sleep -Seconds 4

# ── Start Frontend (Python HTTP server) in a new window ──────────
Write-Host "Starting frontend  ->  http://localhost:3000" -ForegroundColor Cyan
$frontendCmd = "Write-Host 'FRONTEND (HTTP) — http://localhost:3000' -ForegroundColor Cyan; Set-Location '$ProjectRoot\frontend'; python -m http.server 3000"
Start-Process powershell.exe -ArgumentList "-NoExit", "-Command", $frontendCmd

Start-Sleep -Seconds 1

# ── Open Browser ─────────────────────────────────────────────────
Write-Host "Opening browser at http://localhost:3000..." -ForegroundColor Yellow
Start-Process "http://localhost:3000"

# ── Summary ──────────────────────────────────────────────────────
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Both servers are now running!         " -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor DarkGray
Write-Host "  Backend  API  :  http://localhost:8000    " -ForegroundColor White
Write-Host "  API Docs      :  http://localhost:8000/docs" -ForegroundColor DarkGray
Write-Host "  Frontend App  :  http://localhost:3000    " -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Two terminal windows opened for the servers." -ForegroundColor DarkGray
Write-Host "Close those windows to stop the servers." -ForegroundColor DarkGray
Write-Host ""
