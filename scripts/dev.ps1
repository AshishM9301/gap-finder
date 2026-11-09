# scripts/dev.ps1
# Brings the local stack up, waits until it is actually usable, and prints the URLs.
#
#   ./scripts/dev.ps1                # build images if needed, wait for health
#   ./scripts/dev.ps1 -NoBuild       # reuse the current images
#   ./scripts/dev.ps1 -TimeoutSeconds 300
#
# Exit code: 0 = all services healthy (web: running), 1 = timeout / compose failure.

[CmdletBinding()]
param(
    [int]$TimeoutSeconds = 240,
    [switch]$NoBuild
)

$ErrorActionPreference = 'Stop'

# `docker compose` writes its progress (image builds, container starts) to **stderr**, and with
# ErrorActionPreference = 'Stop' PowerShell turns that into a terminating error — so the script
# died on a perfectly normal build. Native commands are therefore run with the error preference
# relaxed, and the real check is the exit code.
$ErrorActionPreference = 'Continue'

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# docker-compose.yml reads .env through env_file. First run: create it from the example.
$envPath = Join-Path $Root '.env'
if (-not (Test-Path -LiteralPath $envPath)) {
    Copy-Item -LiteralPath (Join-Path $Root '.env.example') -Destination $envPath
    Write-Host 'created .env from .env.example'
    Write-Host 'fill AI_MANAGER_API_KEY and AI_WORKER_API_KEY before running an analysis'
    Write-Host ''
}

$composeArgs = @('compose', 'up', '-d')
if (-not $NoBuild) { $composeArgs += '--build' }

Write-Host ('docker ' + ($composeArgs -join ' '))
& docker @composeArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host 'docker compose up failed' -ForegroundColor Red
    exit 1
}

$services = @('postgres', 'redis', 'api', 'ai', 'worker', 'web')
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)

Write-Host ''
Write-Host "waiting up to $TimeoutSeconds s for: $($services -join ', ')"

while ((Get-Date) -lt $deadline) {
    $rows = @()
    foreach ($line in (& docker compose ps --format json 2>$null)) {
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        try { $rows += ($line | ConvertFrom-Json) } catch { }
    }

    $states = @{}
    foreach ($row in $rows) {
        $state = [string]$row.Health
        if ([string]::IsNullOrWhiteSpace($state)) { $state = [string]$row.State }
        $states[[string]$row.Service] = $state
    }

    $pending = @($services | Where-Object {
            $state = $states[$_]
            # `web` and `worker` have no healthcheck in the compose contract - "running" is
            # the correct ready state for them.
            $ok = ($state -eq 'healthy') -or ($_ -in @('web', 'worker') -and $state -eq 'running')
            -not $ok
        })

    if ($pending.Count -eq 0) {
        Write-Host ''
        & docker compose ps
        Write-Host ''
        Write-Host 'stack is up:' -ForegroundColor Green
        Write-Host '  web   http://localhost:3000'
        Write-Host '  api   http://localhost:8000/api/v1/health'
        Write-Host '  ai    http://localhost:8001/health'
        exit 0
    }

    Start-Sleep -Seconds 3
}

Write-Host ''
Write-Host "timed out after $TimeoutSeconds s. Current state:" -ForegroundColor Red
& docker compose ps
Write-Host 'logs: docker compose logs --tail 50 api ai web' -ForegroundColor Yellow
exit 1
