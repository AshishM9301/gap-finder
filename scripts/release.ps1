# scripts/release.ps1
# The release step for the production stack:  migrate (api, then ai)  ->  seed  ->  start.
#
#   ./scripts/release.ps1                          # full release, env from .env
#   ./scripts/release.ps1 -EnvFile /etc/gapfinder/env
#   ./scripts/release.ps1 -SkipBuild               # images already built
#   ./scripts/release.ps1 -SkipSeed                # e.g. a config-only restart
#
# Why this exists: a container must never migrate on boot (two replicas racing one migration is
# how a schema breaks). The images run uvicorn / arq only; this script is the **one** place a
# migration is applied, and it applies BOTH Alembic trees in the order that matters (AD-012: the
# api's tables first, the ai's second) and then seeds the catalogue - the catalogue is data, not a
# migration, and `alembic downgrade base` destroys it. An unseeded catalogue once produced a
# false "strong match" for everything.
#
# Exit code: 0 = migrated, seeded and every service healthy. 1 = refused or failed (nothing is
# started on a pre-flight refusal, and a failed migration stops the release before `up`).

[CmdletBinding()]
param(
    [string]$EnvFile = '.env',
    [switch]$SkipBuild,
    [switch]$SkipSeed,
    [int]$TimeoutSeconds = 300
)

# docker write to stderr during normal operation; treat only the exit code as truth.
$ErrorActionPreference = 'Continue'

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$script:Prod = Join-Path $Root 'docker-compose.prod.yml'

function Fail([string]$Message) {
    Write-Host ''
    Write-Host "release failed: $Message" -ForegroundColor Red
    exit 1
}

function Step([string]$Message) {
    Write-Host ''
    Write-Host "== $Message" -ForegroundColor Cyan
}

function Read-EnvFile([string]$Path) {
    $values = @{}
    if (-not (Test-Path -LiteralPath $Path)) { return $values }
    foreach ($line in Get-Content -LiteralPath $Path) {
        $trimmed = $line.Trim()
        if ($trimmed -eq '' -or $trimmed.StartsWith('#')) { continue }
        $index = $trimmed.IndexOf('=')
        if ($index -lt 1) { continue }
        $values[$trimmed.Substring(0, $index).Trim()] = $trimmed.Substring($index + 1).Trim()
    }
    return $values
}

# Runs compose, lets its progress through to the console, returns the exit code. docker writes
# progress to stderr; merging it keeps a native stderr line from surfacing as a PowerShell error.
function Invoke-Compose {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$ComposeArgs)
    & docker compose --env-file $script:EnvFile -f $script:Prod @ComposeArgs | Out-Host
    return $LASTEXITCODE
}

# Runs compose and captures both streams (stdout and alembic's logging on stderr).
function Invoke-ComposeCaptured {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$ComposeArgs)
    $lines = @(& docker compose --env-file $script:EnvFile -f $script:Prod @ComposeArgs 2>&1)
    return [pscustomobject]@{ Lines = $lines; Code = $LASTEXITCODE }
}

# --- pre-flight ---------------------------------------------------------------------------------

Step 'pre-flight'
if (-not (Test-Path -LiteralPath $EnvFile)) {
    Fail "the env file '$EnvFile' does not exist. Copy .env.example to .env and set the production values (docs/RUNBOOK.md)."
}
$script:EnvFile = (Resolve-Path -LiteralPath $EnvFile).Path
# The services read the SAME file through env_file:, so pin it for compose's interpolation too.
$env:GAPFINDER_ENV_FILE = $script:EnvFile

$settings = Read-EnvFile $script:EnvFile
foreach ($name in @('POSTGRES_PASSWORD', 'DATABASE_URL')) {
    if ([string]::IsNullOrWhiteSpace($settings[$name])) {
        Fail "$name is empty in $EnvFile. The production stack has no working default for it."
    }
}

# A DATABASE_URL whose password disagrees with POSTGRES_PASSWORD starts a database the app can
# never log in to - and the failure surfaces much later, as a 500. Check it here instead.
$url = [regex]::Match($settings['DATABASE_URL'], '^postgresql\+asyncpg://([^:]+):([^@]*)@([^:/]+):(\d+)/(.+)$')
if (-not $url.Success) {
    Fail 'DATABASE_URL is not postgresql+asyncpg://user:password@host:port/database.'
}
if ($url.Groups[2].Value -ne $settings['POSTGRES_PASSWORD']) {
    Fail 'DATABASE_URL''s password does not match POSTGRES_PASSWORD. A URL-safe password (letters, digits, - and _) is the simplest fix.'
}

$dataDir = $settings['GAPFINDER_DATA_DIR']
if ([string]::IsNullOrWhiteSpace($dataDir)) { $dataDir = '/var/lib/gapfinder/data' }
$rootFull = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
$dataFull = [IO.Path]::GetFullPath($dataDir).TrimEnd('\', '/')
if ($dataFull.StartsWith($rootFull, [StringComparison]::OrdinalIgnoreCase)) {
    Fail "GAPFINDER_DATA_DIR ($dataFull) is inside the repository. The user data must live outside it."
}
foreach ($child in @($dataFull, (Join-Path $dataFull 'uploads'), (Join-Path $dataFull 'artifacts'))) {
    if (-not (Test-Path -LiteralPath $child)) { New-Item -ItemType Directory -Path $child -Force | Out-Null }
}

if ([string]::IsNullOrWhiteSpace($settings['AI_MANAGER_API_KEY']) -or
    [string]::IsNullOrWhiteSpace($settings['AI_WORKER_API_KEY'])) {
    Write-Host 'warning: AI_MANAGER_API_KEY / AI_WORKER_API_KEY are empty - the stack will start, but' -ForegroundColor Yellow
    Write-Host '         every analysis will fail at its first model call.' -ForegroundColor Yellow
}
else {
    # A key without a model is the failure this pre-flight exists for: the service falls back to
    # its built-in default (a BARE slug such as `deepseek-v4-pro`), the gateway rejects the call,
    # and forty seconds into the first analysis the user sees "The profile extraction call failed."
    # The model identity is a product decision, so a production release has to state it.
    $missingModels = @()
    foreach ($role in @(
            [pscustomobject]@{ Key = 'AI_MANAGER_API_KEY'; Models = @('AI_MANAGER_MODEL', 'AI_MANAGER_FAST_MODEL') },
            [pscustomobject]@{ Key = 'AI_WORKER_API_KEY'; Models = @('AI_WORKER_MODEL', 'AI_WORKER_FAST_MODEL') }
        )) {
        if ([string]::IsNullOrWhiteSpace($settings[$role.Key])) { continue }
        foreach ($name in $role.Models) {
            if ([string]::IsNullOrWhiteSpace($settings[$name])) { $missingModels += $name }
        }
    }
    if ($missingModels.Count -gt 0) {
        $message = "the env file sets a provider key but not its model name(s): " +
            ($missingModels -join ', ') + "." + [Environment]::NewLine +
            "         The service would fall back to its built-in default (a bare slug), which an " +
            "OpenRouter-style gateway rejects - the job then fails at its first model call." +
            [Environment]::NewLine +
            "         Set them, e.g. AI_MANAGER_MODEL=minimax/minimax-m3.1-flash and " +
            "AI_WORKER_MODEL=deepseek/deepseek-v4-pro (see .env.example)."
        Fail $message
    }
    Write-Host "models:    manager $($settings['AI_MANAGER_MODEL']) / $($settings['AI_MANAGER_FAST_MODEL'])"
    Write-Host "           worker  $($settings['AI_WORKER_MODEL']) / $($settings['AI_WORKER_FAST_MODEL'])"
}

# The browser's API origin is baked into the web bundle at build time (Next inlines NEXT_PUBLIC_*),
# so it has to reach `docker compose build` as a build arg - a runtime value would do nothing.
$browserOrigin = $settings['NEXT_PUBLIC_API_URL']
$publicOrigin = $settings['GAPFINDER_PUBLIC_ORIGIN']
if ([string]::IsNullOrWhiteSpace($browserOrigin)) {
    if (-not [string]::IsNullOrWhiteSpace($publicOrigin) -and
        $publicOrigin -notmatch '^https?://(localhost|127\.0\.0\.1)(:|\z|/)') {
        Write-Host "warning: GAPFINDER_PUBLIC_ORIGIN is $publicOrigin but NEXT_PUBLIC_API_URL is unset." -ForegroundColor Yellow
        Write-Host '         The web bundle will upload to http://localhost:8000 - the BROWSER''s own machine,' -ForegroundColor Yellow
        Write-Host '         not this server. Set NEXT_PUBLIC_API_URL to the public API origin and rebuild.' -ForegroundColor Yellow
    }
}

if ((Invoke-Compose config --quiet) -ne 0) { Fail 'docker-compose.prod.yml is not a valid compose file.' }
Write-Host "env:       $script:EnvFile"
Write-Host "data:      $dataFull"
Write-Host 'compose:   docker-compose.prod.yml (valid)'

# --- build --------------------------------------------------------------------------------------

if (-not $SkipBuild) {
    Step 'build the images (the same Dockerfiles as dev)'
    # Next INLINES NEXT_PUBLIC_* at build time: the browser's API origin must be a build arg, not a
    # runtime value. With the env unset, nothing is passed and the bundle keeps its
    # http://localhost:8000 fallback (right when the browser runs on the app's own host).
    if (-not [string]::IsNullOrWhiteSpace($browserOrigin)) {
        Write-Host "browser API origin: $browserOrigin (baked into the web bundle)"
        if ((Invoke-Compose build --build-arg "NEXT_PUBLIC_API_URL=$browserOrigin" web) -ne 0) {
            Fail 'docker compose build failed (web).'
        }
        if ((Invoke-Compose build api ai worker) -ne 0) { Fail 'docker compose build failed (api/ai/worker).' }
    }
    else {
        Write-Host 'browser API origin: the built-in http://localhost:8000 (same-machine deployment)'
        if ((Invoke-Compose build) -ne 0) { Fail 'docker compose build failed.' }
    }
}

# --- the database must be up before anything can migrate ----------------------------------------

Step 'start postgres and redis'
if ((Invoke-Compose up -d --wait --wait-timeout 180 postgres redis) -ne 0) {
    Fail 'postgres/redis did not become healthy.'
}

# The healthcheck above is a TCP probe, but a release is not the place to trust one line of YAML:
# wait until a TCP connection really is accepted before migrating (a fresh volume initialises the
# cluster and restarts the server; a socket-only probe would pass mid-init).
$dbUser = $settings['POSTGRES_USER']; if ([string]::IsNullOrWhiteSpace($dbUser)) { $dbUser = 'gapfinder' }
$dbName = $settings['POSTGRES_DB']; if ([string]::IsNullOrWhiteSpace($dbName)) { $dbName = 'gapfinder' }
$deadline = (Get-Date).AddSeconds(120)
$ready = $false
while ((Get-Date) -lt $deadline) {
    & docker compose --env-file $script:EnvFile -f $script:Prod exec -T postgres `
        pg_isready -h 127.0.0.1 -U $dbUser -d $dbName *> $null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) { Fail 'postgres never accepted a TCP connection within 120 s.' }
Write-Host 'postgres accepts connections (TCP)'

# --- migrations: the api FIRST, the ai SECOND (AD-012) ------------------------------------------

Step 'migrate the api schema (alembic_version)'
if ((Invoke-Compose run --rm --no-deps api alembic upgrade head) -ne 0) {
    Fail 'the api migration failed. Nothing was started; fix it and re-run.'
}
$current = Invoke-ComposeCaptured run --rm --no-deps api alembic current
if ($current.Code -ne 0) { Fail 'alembic current (api) failed.' }
$text = $current.Lines -join "`n"
if ($text -notmatch '\(head\)') { Fail "the api schema is not at head:`n$text" }
Write-Host (($current.Lines | Where-Object { $_ -match '^\s*[0-9a-f]+ \(head\)' }) -join "`n")

Step 'migrate the ai schema (alembic_version_ai)'
if ((Invoke-Compose run --rm --no-deps ai alembic upgrade head) -ne 0) {
    Fail 'the ai migration failed. Nothing was started; fix it and re-run.'
}
$current = Invoke-ComposeCaptured run --rm --no-deps ai alembic current
if ($current.Code -ne 0) { Fail 'alembic current (ai) failed.' }
$text = $current.Lines -join "`n"
if ($text -notmatch '\(head\)') { Fail "the ai schema is not at head:`n$text" }
Write-Host (($current.Lines | Where-Object { $_ -match '^\s*[0-9a-f]+ \(head\)' }) -join "`n")

# --- the catalogue: data, not a migration - and idempotent ------------------------------------

if (-not $SkipSeed) {
    Step 'seed the skill catalogue (twice: the second run must change nothing)'
    $seed = Get-Content -LiteralPath (Join-Path $Root 'scripts/seed_catalog.py') -Raw
    $counts = @()
    for ($run = 1; $run -le 2; $run++) {
        $output = @($seed | & docker compose --env-file $script:EnvFile -f $script:Prod run --rm -T --no-deps ai python - 2>&1)
        if ($LASTEXITCODE -ne 0) { Fail "the catalogue seed failed (run $run):`n$($output -join "`n")" }
        $match = [regex]::Match(($output -join "`n"), 'skill_catalog: (\d+) rows')
        if (-not $match.Success) { Fail "the seed did not report the catalogue size:`n$($output -join "`n")" }
        $counts += [int]$match.Groups[1].Value
    }
    if ($counts[0] -ne $counts[1]) {
        Fail "the seed is not idempotent: run 1 left $($counts[0]) rows, run 2 left $($counts[1])."
    }
    if ($counts[1] -le 0) {
        Fail 'the catalogue is empty after seeding - the release would report "strong match" for everything.'
    }
    Write-Host "skill_catalog: $($counts[1]) rows (stable across two runs)"
}

# --- start everything ---------------------------------------------------------------------------

Step 'start the stack (recreating the services this release builds)'
# Compose keys a `build:` service on the image NAME, not its content: `up -d` alone leaves the old
# container - and the old code - running (T-051: the worker ran a pre-T-047 image for a day while the
# `ai` container had the fix). The four services we build are recreated; postgres and redis are not
# (they hold the data and nothing about them changed).
if ((Invoke-Compose up -d --force-recreate --wait --wait-timeout $TimeoutSeconds api ai worker web) -ne 0) {
    Fail "the stack did not become healthy within $TimeoutSeconds s. See: docker compose -f docker-compose.prod.yml logs --tail 100"
}

Step 'check that every service runs the repository''s code (drift)'
& (Join-Path $Root 'scripts/check-drift.ps1') -ComposeFile $script:Prod -EnvFile $script:EnvFile
if ($LASTEXITCODE -ne 0) {
    Fail 'a running service does not carry the repository''s code. The release is not done: rebuild and recreate it.'
}

Write-Host ''
& docker compose --env-file $script:EnvFile -f $script:Prod ps
Write-Host ''
Write-Host 'release complete:' -ForegroundColor Green
$webPort = $settings['GAPFINDER_WEB_PORT']; if ([string]::IsNullOrWhiteSpace($webPort)) { $webPort = '3000' }
$apiPort = $settings['GAPFINDER_API_PORT']; if ([string]::IsNullOrWhiteSpace($apiPort)) { $apiPort = '8000' }
Write-Host "  web  http://localhost:$webPort"
Write-Host "  api  http://localhost:$apiPort/api/v1/health"
Write-Host ''
Write-Host "verify: ./scripts/verify_deploy.ps1 -EnvFile $script:EnvFile -Live"
exit 0
