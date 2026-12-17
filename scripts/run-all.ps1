<#
.SYNOPSIS
  Runs the full local test cycle: build, static analysis, API + UI tests,
  performance tests and the traceability gate. Opens the reports at the end.

.EXAMPLE
  .\scripts\run-all.ps1            # everything
  .\scripts\run-all.ps1 -SkipPerf  # skip the ~1 minute Locust runs
  .\scripts\run-all.ps1 -Headed    # watch the browser tests
#>
param(
    [switch]$SkipPerf,
    [switch]$Headed,
    [switch]$NoOpen,
    [string]$Python = "$env:USERPROFILE\.venvs\airspace-qa\Scripts\python.exe"
)

$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
if (-not (Test-Path $Python)) { $Python = "python" }
$failed = @()

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Host "`n=== $Name ===" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { $script:failed += $Name; Write-Host "FAILED: $Name" -ForegroundColor Red }
}

if (Test-Path reports) { Remove-Item reports -Recurse -Force -Confirm:$false }
New-Item -ItemType Directory reports | Out-Null

Invoke-Step "Build frontend" { npm --prefix frontend run build }
Invoke-Step "Lint (ruff)" { & $Python -m ruff check . }
Invoke-Step "Security static analysis (bandit)" { & $Python -m bandit -c pyproject.toml -r backend tools -ll -q }

$extra = @()
if ($Headed) { $extra += @("--headed", "--slowmo", "300") }
$env:TRACE_SUITE = "functional"
Invoke-Step "API + UI tests" {
    & $Python -m pytest -m "api or ui" --html=reports/test-report.html --self-contained-html `
        --junitxml=reports/junit.xml --tracing retain-on-failure --screenshot only-on-failure `
        --output reports/playwright --alluredir reports/allure-results @extra
}

if (-not $SkipPerf) {
    $env:TRACE_SUITE = "perf"
    Invoke-Step "Performance + endurance (Locust)" {
        & $Python -m pytest -m perf -s --junitxml=reports/junit-perf.xml --alluredir reports/allure-results
    }
}
Remove-Item Env:TRACE_SUITE

$gate = @()
if (-not $SkipPerf) { $gate += "--require-executed" }
Invoke-Step "Traceability gate" { & $Python tools/traceability.py @gate }

# Settings in allurerc.mjs: single-file report in reports/allure-report/index.html
Invoke-Step "Allure report" { npx --yes allure generate reports/allure-results --clean }

Write-Host ""
if ($failed.Count -eq 0) { Write-Host "ALL STEPS PASSED" -ForegroundColor Green }
else { Write-Host "FAILED STEPS: $($failed -join ', ')" -ForegroundColor Red }

if ($NoOpen) { exit $failed.Count }
Start-Process (Join-Path $root "reports\traceability.html")
Start-Process (Join-Path $root "reports\allure-report\index.html")
if (Test-Path reports\perf\load.html) { Start-Process (Join-Path $root "reports\perf\load.html") }
