<#
.SYNOPSIS
  Starts the Airspace Zone Manager on http://127.0.0.1:8000 for a live demo.
  Stop it with Ctrl+C.
#>
param([string]$Python = "$env:USERPROFILE\.venvs\airspace-qa\Scripts\python.exe")

$root = Split-Path $PSScriptRoot -Parent
if (-not (Test-Path $Python)) { $Python = "python" }
if (-not (Test-Path "$root\frontend\dist\index.html")) { npm --prefix "$root\frontend" run build }

$env:APP_ENV = "test"  # enables POST /api/test/reset to restore the demo data
Start-Process "http://127.0.0.1:8000"
Set-Location "$root\backend"
& $Python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
