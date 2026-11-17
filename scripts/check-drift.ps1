# scripts/check-drift.ps1
# Fails when a running container is not running the code in the repository.
#
#   ./scripts/check-drift.ps1
#   ./scripts/check-drift.ps1 -Services api,worker
#
# **Why this exists.** On 2026-11-17 a user's analysis died on a PDF the chain could not cite, and
# the cause was not the document: the `worker` container was running an image built *before* the
# T-047/T-050 fixes, while the `ai` container had them. Same compose project, same `apps/ai`
# context, two versions of the code. `docker compose up -d` did not replace it - compose keys a
# `build:` service on the image NAME, not on its content, so a rebuild under the same name leaves
# the old container running. The failure was invisible: the code was only wrong in the one process
# that did the work.
#
# Three questions:
#
#   1. REPOSITORY - is the running container on the repository's code? (The repository's tree is
#      hashed in a throwaway container with the repo mounted read-only; the running container
#      hashes its own /app.)
#   2. THE IMAGE - the same question about the *image* the service points at, so a stale image is
#      caught even when the container happens to match.
#   3. THE PAIR - the `ai` and the `worker` are built from the same context (`apps/ai`), so they
#      MUST carry the same code. Two hashes that differ mean one of them was rebuilt and the other
#      was not.
#
# The hash covers every `*.py` file, keyed by its path relative to the service root, so
# `app/chains/profile.py` is the same key on every side.
#
# Exit code: 0 = every service runs the repository's code, 1 = something drifted.

[CmdletBinding()]
param(
    [string[]]$Services = @('api', 'ai', 'worker'),
    # The compose file to ask questions about. The dev overlay by default; the release passes the
    # production overlay (T-051: a deployment has the same stale-image trap).
    [string]$ComposeFile = 'docker-compose.yml',
    # The env file the compose file's services read (the prod overlay uses env_file:).
    [string]$EnvFile = ''
)

$ErrorActionPreference = 'Continue'

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# The service -> the repository directory that builds it.
$targets = @{
    api    = 'apps/api'
    ai     = 'apps/ai'
    worker = 'apps/ai'
}

$script = Get-Content -LiteralPath (Join-Path $Root 'scripts/check_drift.py') -Raw

$composePrefix = @('compose', '-f', $ComposeFile)
if (-not [string]::IsNullOrWhiteSpace($EnvFile)) {
    $composePrefix += @('--env-file', $EnvFile)
}
if ([string]::IsNullOrWhiteSpace($EnvFile)) {
    Write-Host "compose:   $ComposeFile"
}
else {
    Write-Host "compose:   $ComposeFile (env $EnvFile)"
}

function Fail([string]$Message) {
    Write-Host ''
    Write-Host "drift check failed: $Message" -ForegroundColor Red
    exit 1
}

function HashOf([string[]]$Arguments) {
    $output = @($script | & docker @($composePrefix + $Arguments) 2>&1)
    if ($LASTEXITCODE -ne 0) {
        return $null
    }
    $line = $output | Where-Object { $_ -match '^HASH ' } | Select-Object -First 1
    if ([string]::IsNullOrWhiteSpace($line)) {
        return $null
    }
    return ($line -split ' ')[1]
}

$problems = @()
$running = @{}

foreach ($service in $Services) {
    if (-not $targets.ContainsKey($service)) {
        Fail "unknown service '$service'."
    }
    $repo = $targets[$service]

    # The repository's side: a throwaway container with the repository mounted read-only.
    $repoHash = HashOf @(
        'run', '--rm', '--no-deps', '-T',
        '-v', "${Root}:/repo:ro", $service, 'python', '-', '--root', "/repo/$repo"
    )

    # The running container's side: the process that is actually serving.
    $runningHash = HashOf @('exec', '-T', $service, 'python', '-', '--root', '/app')

    # The image's side: the tagged image the service points at.
    $imageHash = HashOf @(
        'run', '--rm', '--no-deps', '-T',
        $service, 'python', '-', '--root', '/app'
    )

    if ($null -eq $repoHash -or $null -eq $runningHash -or $null -eq $imageHash) {
        $problems += "${service}: could not hash the repository, the running container or the image"
        continue
    }

    if ($repoHash -ne $runningHash) {
        $problems += "${service}: the running container is NOT the repository's code (repo $repoHash / running $runningHash)"
        continue
    }
    if ($repoHash -ne $imageHash) {
        $problems += "${service}: the image is NOT the repository's code (repo $repoHash / image $imageHash) - the image is older than the code; run 'docker compose build ${service}'"
        continue
    }

    $running[$service] = $runningHash
    Write-Host "  $service  $runningHash  MATCH"
}

# The `ai` and the `worker` share one build context, so they must carry one code.
if ($running.ContainsKey('ai') -and $running.ContainsKey('worker')) {
    if ($running['ai'] -ne $running['worker']) {
        $problems += "ai and worker carry DIFFERENT code (ai $($running['ai']) / worker $($running['worker'])) - one of them was rebuilt and the other was not"
    }
}

if ($problems.Count -gt 0) {
    Write-Host ''
    foreach ($problem in $problems) { Write-Host "  $problem" -ForegroundColor Red }
    Fail @"
the running containers do not carry the repository's code. Fix it with:

  docker compose -f $ComposeFile build
  docker compose -f $ComposeFile up -d --force-recreate api ai worker web

(A rebuild alone is not enough: compose keys a ``build:`` service on the image NAME, so ``up -d``
leaves the old container - and the old code - running.)
"@
}

Write-Host ''
Write-Host 'no drift: every service runs the repository''s code.' -ForegroundColor Green
exit 0
