# scripts/dev.ps1
# Brings the local stack up, waits until it is actually usable, and prints the URLs.
#
#   ./scripts/dev.ps1                # build, migrate, seed, start, wait for health
#   ./scripts/dev.ps1 -NoBuild       # reuse the current images (still migrates and seeds)
#   ./scripts/dev.ps1 -TimeoutSeconds 300
#
# The steps are the production release's steps (migrate -> seed -> start), because a dev machine is
# just a single-host deployment with the dev overlay:
#
#   1. build the images (unless -NoBuild)
#   2. start postgres + redis and wait for a real TCP connection
#   3. migrate the api schema, then the ai schema (AD-012: two trees, one database)
#   4. seed the skill catalogue (it is DATA, not a migration - an empty catalogue reports a false
#      "strong match", so a fresh machine must not start without it)
#   5. start the six services and wait for them (the APPLICATION services are recreated: a rebuilt
#      image does not replace a running container - see scripts/check-drift.ps1)
#   6. check that every running container carries the repository's code (the drift check)
#
# No replicas, so there is no migration race here. Running it twice is a no-op: the migrations say
# "already at head" and the catalogue seed is an upsert.
#
# Exit code: 0 = migrated, seeded and every service healthy (web/worker: running), 1 = failure.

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

function Fail([string]$Message) {
    Write-Host ''
    Write-Host "dev stack failed: $Message" -ForegroundColor Red
    exit 1
}

function Step([string]$Message) {
    Write-Host ''
    Write-Host "== $Message" -ForegroundColor Cyan
}

# --- the env -------------------------------------------------------------------------------------

# docker-compose.yml reads .env through env_file. First run: create it from the example.
$envPath = Join-Path $Root '.env'
if (-not (Test-Path -LiteralPath $envPath)) {
    Copy-Item -LiteralPath (Join-Path $Root '.env.example') -Destination $envPath
    Write-Host 'created .env from .env.example'
    Write-Host 'fill AI_MANAGER_API_KEY and AI_WORKER_API_KEY before running an analysis'
    Write-Host ''
}

$dbUser = 'gapfinder'
$dbName = 'gapfinder'
foreach ($line in Get-Content -LiteralPath $envPath) {
    $trimmed = $line.Trim()
    if ($trimmed -match '^POSTGRES_USER=(.+)$') { $dbUser = $Matches[1].Trim() }
    if ($trimmed -match '^POSTGRES_DB=(.+)$') { $dbName = $Matches[1].Trim() }
}

# --- 1. build ------------------------------------------------------------------------------------

if (-not $NoBuild) {
    Step 'build the images'
    & docker compose build
    if ($LASTEXITCODE -ne 0) { Fail 'docker compose build failed.' }
}

# --- 2. the datastores, before anything can migrate ----------------------------------------------

Step 'start postgres and redis'
& docker compose up -d --wait --wait-timeout 180 postgres redis
if ($LASTEXITCODE -ne 0) { Fail 'postgres/redis did not become healthy.' }

# The healthcheck is a TCP probe, but do not trust one line of YAML: wait until a TCP connection is
# accepted (a fresh volume initialises the cluster and restarts the server).
$deadline = (Get-Date).AddSeconds(120)
$ready = $false
while ((Get-Date) -lt $deadline) {
    & docker compose exec -T postgres pg_isready -h 127.0.0.1 -U $dbUser -d $dbName *> $null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) { Fail 'postgres never accepted a TCP connection within 120 s.' }
Write-Host 'postgres accepts connections (TCP)'

# --- 3. the migrations: the api FIRST, the ai SECOND (AD-012) ------------------------------------

Step 'migrate the api schema (alembic_version)'
& docker compose run --rm --no-deps api alembic upgrade head
if ($LASTEXITCODE -ne 0) { Fail 'the api migration failed.' }
$apiRevision = @(& docker compose run --rm --no-deps api alembic current 2>&1)
$apiText = $apiRevision -join "`n"
if ($apiText -notmatch '\(head\)') { Fail "the api schema is not at head:`n$apiText" }
$apiHead = (($apiRevision | Where-Object { $_ -match '^\s*[0-9a-f]+ \(head\)' }) -join ' ').Trim()
Write-Host $apiHead

Step 'migrate the ai schema (alembic_version_ai)'
& docker compose run --rm --no-deps ai alembic upgrade head
if ($LASTEXITCODE -ne 0) { Fail 'the ai migration failed.' }
$aiRevision = @(& docker compose run --rm --no-deps ai alembic current 2>&1)
$aiText = $aiRevision -join "`n"
if ($aiText -notmatch '\(head\)') { Fail "the ai schema is not at head:`n$aiText" }
$aiHead = (($aiRevision | Where-Object { $_ -match '^\s*[0-9a-f]+ \(head\)' }) -join ' ').Trim()
Write-Host $aiHead

# --- 4. the catalogue: data, not a migration -----------------------------------------------------

Step 'seed the skill catalogue'
$seed = Get-Content -LiteralPath (Join-Path $Root 'scripts/seed_catalog.py') -Raw
$seedOutput = @($seed | & docker compose run --rm -T --no-deps ai python - 2>&1)
if ($LASTEXITCODE -ne 0) { Fail "the catalogue seed failed:`n$($seedOutput -join "`n")" }
$match = [regex]::Match(($seedOutput -join "`n"), 'skill_catalog: (\d+) rows')
if (-not $match.Success) { Fail "the seed did not report the catalogue size:`n$($seedOutput -join "`n")" }
$catalogueRows = [int]$match.Groups[1].Value
if ($catalogueRows -le 0) {
    Fail 'the catalogue is empty after seeding - every analysis would report a false "strong match".'
}
Write-Host "skill_catalog: $catalogueRows rows"

# --- 5. start the rest ---------------------------------------------------------------------------

Step 'start the stack'

# A rebuilt image does NOT replace a running container. Compose keys a `build:` service on the image
# NAME, not on its content, so `docker compose up -d` leaves the old container - and the old code -
# running. That is exactly how the worker kept running the pre-T-047 chains on 2026-11-17 while the
# `ai` container had the fixes (see scripts/check-drift.ps1).
#
# The application services are therefore recreated explicitly. postgres and redis are NOT recreated:
# their data lives in a volume and a code change does not need them restarted.
& docker compose up -d --force-recreate --wait --wait-timeout $TimeoutSeconds api ai worker web
if ($LASTEXITCODE -ne 0) {
    Fail "the stack did not become healthy within $TimeoutSeconds s. See: docker compose logs --tail 50 api ai worker web"
}

# The stack is up - but is it up on THIS repository's code? A container that runs an older image is
# the failure mode this project cannot see from the outside, so the check is part of the start-up.
Step 'check the running containers against the repository'
& (Join-Path $Root 'scripts/check-drift.ps1')
if ($LASTEXITCODE -ne 0) { Fail 'the running containers do not carry the repository''s code.' }

# `--wait` already gated on the healthchecks; this loop is the explicit, readable verdict (and it
# names the service that is not ready). `web` and `worker` have no healthcheck - "running" is their
# ready state.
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
            $ok = ($state -eq 'healthy') -or ($_ -in @('web', 'worker') -and $state -eq 'running')
            -not $ok
        })

    if ($pending.Count -eq 0) {
        Write-Host ''
        & docker compose ps
        Write-Host ''
        Write-Host 'stack is up:' -ForegroundColor Green
        Write-Host "  schema     api $apiHead / ai $aiHead"
        Write-Host "  catalogue  $catalogueRows skills"
        Write-Host '  web        http://localhost:3000'
        Write-Host '  api        http://localhost:8000/api/v1/health'
        Write-Host '  ai         http://localhost:8001/health'
        exit 0
    }

    Start-Sleep -Seconds 3
}

Write-Host ''
Write-Host "timed out after $TimeoutSeconds s. Current state:" -ForegroundColor Red
& docker compose ps
Write-Host 'logs: docker compose logs --tail 50 api ai web' -ForegroundColor Yellow
exit 1
