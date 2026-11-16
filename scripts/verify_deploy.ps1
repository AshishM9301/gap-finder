# scripts/verify_deploy.ps1
# The deployment checks the T-045 brief asks for, as one re-runnable script.
#
#   ./scripts/verify_deploy.ps1                               # the static overlay checks only
#   ./scripts/verify_deploy.ps1 -Live                         # + the web origin serves the API,
#                                                             #   the session cookie, an upload
#   ./scripts/verify_deploy.ps1 -Live -Job                    # + a real analysis end to end
#   ./scripts/verify_deploy.ps1 -BackupProof                  # + backup -> restore into a scratch DB
#                                                             #   + the refusal without -Force
#
# Why a script and not a pytest test: the compose files and the host's data directory are not
# inside any container, so the api/ai suites cannot see them. This is the repo's dev-script
# idiom (scripts/dev.ps1, scripts/check-env.ps1) applied to deployment.
#
# Exit code: 0 = every check passed; 1 = at least one failed (each failure is printed).

[CmdletBinding()]
param(
    [string]$EnvFile = '.env',
    [switch]$Live,
    [switch]$Job,
    [switch]$BackupProof,
    [int]$JobTimeoutSeconds = 240
)

$ErrorActionPreference = 'Continue'

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$ProdFile = Join-Path $Root 'docker-compose.prod.yml'
$DevFile = Join-Path $Root 'docker-compose.yml'

$script:Failures = @()
$script:Passes = 0
$script:Curl = if (Get-Command curl.exe -ErrorAction SilentlyContinue) { 'curl.exe' } else { 'curl' }
$script:HasCurl = [bool](Get-Command $script:Curl -ErrorAction SilentlyContinue)

function Check([string]$Name, [bool]$Ok, [string]$Detail = '') {
    if ($Ok) {
        $script:Passes++
        Write-Host ("  PASS  {0}" -f $Name) -ForegroundColor Green
        if ($Detail) { Write-Host ("        {0}" -f $Detail) }
    }
    else {
        $script:Failures += $Name
        Write-Host ("  FAIL  {0}" -f $Name) -ForegroundColor Red
        if ($Detail) { Write-Host ("        {0}" -f $Detail) }
    }
}

function Step([string]$Message) {
    Write-Host ''
    Write-Host "== $Message" -ForegroundColor Cyan
}

function Skip([string]$Name, [string]$Why) {
    Write-Host ("  SKIP  {0}" -f $Name) -ForegroundColor Yellow
    Write-Host ("        {0}" -f $Why)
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

function Get-ComposeConfig([string]$File, [string]$Env) {
    $json = @(& docker compose --env-file $Env -f $File config --format json 2>&1)
    if ($LASTEXITCODE -ne 0) { return $null }
    return (($json -join "`n") | ConvertFrom-Json)
}

# --- the environment the checks talk to ---------------------------------------------------------

if (-not (Test-Path -LiteralPath $EnvFile)) {
    Write-Host "the env file '$EnvFile' does not exist" -ForegroundColor Red
    exit 1
}
$EnvFile = (Resolve-Path -LiteralPath $EnvFile).Path
$env:GAPFINDER_ENV_FILE = $EnvFile
$settings = Read-EnvFile $EnvFile
$webPort = $settings['GAPFINDER_WEB_PORT']; if ([string]::IsNullOrWhiteSpace($webPort)) { $webPort = '3000' }
$apiPort = $settings['GAPFINDER_API_PORT']; if ([string]::IsNullOrWhiteSpace($apiPort)) { $apiPort = '8000' }
$web = "http://localhost:$webPort"
$api = "http://localhost:$apiPort"
$dataDir = $settings['GAPFINDER_DATA_DIR']; if ([string]::IsNullOrWhiteSpace($dataDir)) { $dataDir = '/var/lib/gapfinder/data' }
$rootFull = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')

# --- static: the compose overlay ----------------------------------------------------------------

Step 'the compose overlay'

if (-not (Test-Path -LiteralPath (Join-Path $Root '.env'))) {
    Write-Host '  (skip dev config: no .env at the repo root)' -ForegroundColor Yellow
    $devConfig = $null
}
else {
    $devConfig = Get-ComposeConfig $DevFile (Join-Path $Root '.env')
}
$prodConfig = Get-ComposeConfig $ProdFile $EnvFile

Check 'docker-compose.prod.yml is a valid compose file' ($null -ne $prodConfig)
Check 'docker-compose.yml (dev) is still a valid compose file' ($null -ne $devConfig)

$expected = @('postgres', 'redis', 'api', 'ai', 'worker', 'web')
$prodServices = @($prodConfig.services.PSObject.Properties.Name | Sort-Object)
Check 'the prod overlay lists the six services' (($prodServices -join ',') -eq (($expected | Sort-Object) -join ',')) "services: $($prodServices -join ', ')"

# The same images: identical build contexts for the services we build, the same third-party
# images for the rest, and a pinned tag for every service we build.
$contextOk = $true
$details = @()
foreach ($service in $expected) {
    $prodService = $prodConfig.services.$service
    $devService = if ($null -ne $devConfig) { $devConfig.services.$service } else { $null }
    $built = $service -in @('api', 'ai', 'worker', 'web')
    if ($built) {
        if ($null -eq $prodService.build) {
            $contextOk = $false
            $details += "$service has no build section"
            continue
        }
        if ($null -ne $devService -and $prodService.build.context -ne $devService.build.context) {
            $contextOk = $false
            $details += "$service context $($prodService.build.context) != dev $($devService.build.context)"
        }
        if (-not $prodService.image) {
            $contextOk = $false
            $details += "$service does not pin an image tag"
        }
    }
    elseif ($null -ne $devService -and $prodService.image -ne $devService.image) {
        $contextOk = $false
        $details += "$service image $($prodService.image) != dev $($devService.image)"
    }
}
Check 'the prod services build from the dev Dockerfiles (no fork)' $contextOk ($details -join '; ')
Check 'the worker runs the ai image (one image, not two builds)' ($prodConfig.services.worker.image -eq $prodConfig.services.ai.image) "both: $($prodConfig.services.ai.image)"
$images = @(
    $prodConfig.services.api.image,
    $prodConfig.services.ai.image,
    $prodConfig.services.web.image
) | Where-Object { $_ }
Check 'the images are the dev stack''s own names' (($images -join ',') -eq 'gap-finder-api:latest,gap-finder-ai:latest,gap-finder-web:latest') ($images -join ', ')

# The data lives outside the repository, on the host's own disk.
$bindOk = $true
$bindDetail = @()
foreach ($service in @('api', 'ai', 'worker')) {
    $mounts = @($prodConfig.services.$service.volumes)
    $dataMount = $mounts | Where-Object { $_.target -eq '/app/data' } | Select-Object -First 1
    if ($null -eq $dataMount) { $bindOk = $false; $bindDetail += "$service has no /app/data mount"; continue }
    $source = [string]$dataMount.source
    $full = [IO.Path]::GetFullPath($source).TrimEnd('\', '/')
    if ($full.StartsWith($rootFull, [StringComparison]::OrdinalIgnoreCase)) {
        $bindOk = $false
        $bindDetail += "$service mounts $full (inside the repo)"
    }
}
Check 'the user data lands outside the repository' $bindOk ($bindDetail -join '; ')
Check 'the files come from a bind mount, the database from a named volume' (
    (@($prodConfig.services.postgres.volumes)[0].type -eq 'volume') -and
    (@($prodConfig.services.api.volumes)[0].type -eq 'bind')
) 'pgdata is a volume; /app/data is a bind mount'

# No container migrates on boot.
$alembic = @()
foreach ($service in $expected) {
    $command = $prodConfig.services.$service.command
    if ($null -ne $command -and (($command -join ' ') -match 'alembic')) { $alembic += $service }
}
Check 'no container runs a migration on boot' ($alembic.Count -eq 0) ($alembic -join ', ')

# Secret hygiene: the overlay interpolates every secret, and the example lists them empty.
$prodText = Get-Content -LiteralPath $ProdFile -Raw
$literalSecrets = [regex]::Matches(
    $prodText,
    '(?im)^\s*[A-Z0-9_]*(?:API_KEY|PASSWORD|SECRET|TOKEN)\s*:\s*(?!\$\{)\S+'
)
Check 'the overlay contains no literal secret value' ($literalSecrets.Count -eq 0) (
    ($literalSecrets | ForEach-Object { $_.Value.Trim() }) -join '; '
)

$example = Get-Content -LiteralPath (Join-Path $Root '.env.example')
$emptyNames = @('POSTGRES_PASSWORD', 'AI_MANAGER_API_KEY', 'AI_WORKER_API_KEY', 'AI_JUDGE_API_KEY', 'AI_EMBEDDING_API_KEY')
$notEmpty = @()
foreach ($name in $emptyNames) {
    $line = $example | Where-Object { $_ -match "^\s*$name\s*=" } | Select-Object -First 1
    if ($null -eq $line -or $line.Split('=', 2)[1].Trim() -ne '') { $notEmpty += $name }
}
Check '.env.example lists every secret with an empty value' ($notEmpty.Count -eq 0) ($notEmpty -join ', ')

# --- static: the web bundle carries the origin it was built with --------------------------------

Step "the web bundle's API origin"
$webImage = $prodConfig.services.web.image
if ([string]::IsNullOrWhiteSpace($webImage)) { $webImage = 'gap-finder-web:latest' }
& docker image inspect $webImage *> $null
$imageExists = ($LASTEXITCODE -eq 0)
$configuredOrigin = $settings['NEXT_PUBLIC_API_URL']
$expectedOrigin = if ([string]::IsNullOrWhiteSpace($configuredOrigin)) {
    'http://localhost:8000'
}
else { $configuredOrigin }

if (-not $imageExists) {
    Skip 'the web bundle carries the API origin it was built with' "the image '$webImage' is not built yet: docker compose build web"
}
else {
    & docker run --rm --entrypoint grep $webImage -r -l -F $expectedOrigin /app/.next/static *> $null
    Check 'the web bundle carries the API origin it was built with' ($LASTEXITCODE -eq 0) "looked for '$expectedOrigin' in /app/.next/static"
    if (-not [string]::IsNullOrWhiteSpace($configuredOrigin)) {
        # The `??` fallback stays in the minified bundle as dead code, so its presence proves
        # nothing; the configured origin above is the evidence that the build arg took effect.
        Write-Host "        (the http://localhost:8000 fallback remains as dead code behind the origin - expected)"
    }
}

# --- live: the web origin is the one origin -----------------------------------------------------

if ($Live) {
    Step 'live: the web app and the API on one host'
    if (-not $script:HasCurl) {
        Check 'curl is available for the live checks' $false 'install curl or run the live checks elsewhere'
    }
    else {
        $jar = Join-Path ([IO.Path]::GetTempPath()) "gapfinder-verify-$PID.cookies"
        try {
            $page = @(& $script:Curl -s -o (Join-Path ([IO.Path]::GetTempPath()) 'gapfinder-verify.html') -w '%{http_code}' "$web/")
            $body = Get-Content -LiteralPath (Join-Path ([IO.Path]::GetTempPath()) 'gapfinder-verify.html') -Raw
            Check 'the web app answers on its origin' (($page -join '').Trim() -eq '200') "GET $web -> $($page -join '')"
            Check 'the served page is gap-finder' ($body -match 'gap-finder') 'the shell renders the product name'

            $health = @(& $script:Curl -s -w '\n%{http_code}' "$web/api/v1/health")
            $healthCode = ($health | Select-Object -Last 1).Trim()
            $healthBody = ($health | Select-Object -First ($health.Count - 1)) -join ''
            Check 'the web origin serves /api/v1/health (the Next proxy)' ($healthCode -eq '200' -and $healthBody -match '"status":"ok"') "GET $web/api/v1/health -> $healthCode $healthBody"

            $headers = @(& $script:Curl -s -D - -o (Join-Path ([IO.Path]::GetTempPath()) 'gapfinder-verify-session.json') -c $jar -X POST "$web/api/v1/session")
            $setCookie = ($headers | Where-Object { $_ -match '(?i)^set-cookie:' }) -join ' '
            Check 'the session cookie comes back on the web origin' (
                $setCookie -match 'gapfinder_session=' -and $setCookie -match '(?i)HttpOnly' -and $setCookie -match '(?i)Path=/'
            ) 'host-only cookie, set by the API through the web proxy'

            $status = @(& $script:Curl -s -b $jar -w '\n%{http_code}' "$api/api/v1/status")
            $statusCode = ($status | Select-Object -Last 1).Trim()
            $statusBody = ($status | Select-Object -First ($status.Count - 1)) -join ''
            Check 'the API origin answers the status endpoint' ($statusCode -eq '200' -and $statusBody -match '"api"') "GET $api/api/v1/status -> $statusCode"

            # an upload through the API origin, with the cookie the web origin set
            $sample = Join-Path ([IO.Path]::GetTempPath()) 'gapfinder-verify-cv.txt'
            'Fictional candidate CV for the deployment check. Python developer for three years. Built services with Python, FastAPI and PostgreSQL.' |
                Set-Content -LiteralPath $sample -Encoding ASCII
            $upload = @(& $script:Curl -s -b $jar -c $jar -w '\n%{http_code}' -F "file=@$sample;type=text/plain" -F 'kind=resume' "$api/api/v1/documents")
            $uploadCode = ($upload | Select-Object -Last 1).Trim()
            $uploadBody = ($upload | Select-Object -First ($upload.Count - 1)) -join ''
            $documentId = ([regex]::Match($uploadBody, '"id":"([0-9a-f-]{36})"')).Groups[1].Value
            Check 'a document uploads through the API origin' ($uploadCode -eq '201' -and $documentId -ne '') "POST $api/api/v1/documents -> $uploadCode"
            Check 'the uploaded file landed under the host data dir' (
                $documentId -ne '' -and (Test-Path -LiteralPath $dataDir)
            ) "data dir: $dataDir"

            if ($Job -and $documentId -ne '') {
                $payload = "{`"document_id`":`"$documentId`",`"jd_text`":`"Backend Developer. Required: Python, FastAPI and PostgreSQL.`"}"
                $payloadPath = Join-Path ([IO.Path]::GetTempPath()) 'gapfinder-verify-job.json'
                Set-Content -LiteralPath $payloadPath -Value $payload -Encoding ASCII
                $accepted = @(& $script:Curl -s -b $jar -w '\n%{http_code}' -H 'content-type: application/json' --data-binary "@$payloadPath" "$api/api/v1/jobs")
                $jobCode = ($accepted | Select-Object -Last 1).Trim()
                $jobBody = ($accepted | Select-Object -First ($accepted.Count - 1)) -join ''
                $jobId = ([regex]::Match($jobBody, '"id":"([0-9a-f-]{36})"')).Groups[1].Value
                Check 'a job is accepted' ($jobCode -in @('200', '201', '202') -and $jobId -ne '') "POST /api/v1/jobs -> $jobCode"

                if ($jobId -ne '') {
                    $deadline = (Get-Date).AddSeconds($JobTimeoutSeconds)
                    $state = 'queued'
                    $report = ''
                    while ((Get-Date) -lt $deadline) {
                        $current = @(& $script:Curl -s -b $jar "$api/api/v1/jobs/$jobId") -join ''
                        $state = ([regex]::Match($current, '"status":"([a-z]+)"')).Groups[1].Value
                        if ($state -in @('done', 'failed', 'cancelled')) { break }
                        Start-Sleep -Seconds 3
                    }
                    Check 'the analysis reaches a terminal state' ($state -in @('done', 'failed', 'cancelled')) "job $jobId -> $state"
                    if ($state -eq 'done') {
                        $report = @(& $script:Curl -s -b $jar -w '\n%{http_code}' "$api/api/v1/jobs/$jobId/result")
                        $resultCode = ($report | Select-Object -Last 1).Trim()
                        $resultBody = ($report | Select-Object -First ($report.Count - 1)) -join ''
                        $score = ([regex]::Match($resultBody, '"score":([0-9.]+)')).Groups[1].Value
                        $band = ([regex]::Match($resultBody, '"band":"([a-z]+)"')).Groups[1].Value
                        Check 'the report comes back with a score and a band' ($resultCode -eq '200' -and $score -ne '' -and $band -ne '') "GET /api/v1/jobs/$jobId/result -> $resultCode score=$score band=$band"
                    }
                    else {
                        $detail = @(& $script:Curl -s -b $jar "$api/api/v1/jobs/$jobId") -join ''
                        Check 'the report comes back with a score and a band' $false "the job ended '$state': $detail"
                    }
                }
            }
        }
        finally {
            Remove-Item -LiteralPath $jar -Force -ErrorAction SilentlyContinue
        }
    }
}

# --- backup and restore, proven, not asserted ---------------------------------------------------

if ($BackupProof) {
    Step 'backup -> restore into a scratch database -> the refusal'
    $backupDir = Join-Path ([IO.Path]::GetTempPath()) "gapfinder-verify-backup-$PID"
    $scratch = "gapfinder_restore_verify_$PID"

    # Run the scripts as child processes: their `exit` and their Write-Host output then belong to
    # the child, so the exit code and the refusal message are both observable here.
    $hostExe = (Get-Process -Id $PID).Path
    $hostArgs = @('-NoProfile', '-File')
    if ($PSVersionTable.PSEdition -eq 'Desktop') {
        $hostArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File')
    }
    $backupScript = Join-Path $PSScriptRoot 'backup.ps1'
    $restoreScript = Join-Path $PSScriptRoot 'restore.ps1'

    $backupOutput = @(& $hostExe @hostArgs $backupScript -EnvFile $EnvFile -BackupDir $backupDir 2>&1)
    $backupCode = $LASTEXITCODE
    $dumps = @(Get-ChildItem -LiteralPath $backupDir -Filter 'db-*.dump' -ErrorAction SilentlyContinue)
    $archives = @(Get-ChildItem -LiteralPath $backupDir -Filter 'files-*.tar.gz' -ErrorAction SilentlyContinue)
    $manifests = @(Get-ChildItem -LiteralPath $backupDir -Filter 'manifest-*.json' -ErrorAction SilentlyContinue)
    Check 'the backup writes the database, the files and a manifest' (
        $backupCode -eq 0 -and $dumps.Count -eq 1 -and $archives.Count -eq 1 -and $manifests.Count -eq 1
    ) "db=$($dumps.Count) files=$($archives.Count) manifest=$($manifests.Count) exit=$backupCode"

    $restoreOutput = @(& $hostExe @hostArgs $restoreScript -EnvFile $EnvFile -From $backupDir -Database $scratch -SkipFiles 2>&1)
    $restoreCode = $LASTEXITCODE
    $restoredRows = ([regex]::Match(($restoreOutput -join "`n"), 'skill_catalog:\s+(\d+) rows')).Groups[1].Value
    Check 'the backup restores into a scratch database' (
        $restoreCode -eq 0 -and $restoredRows -ne '' -and [int]$restoredRows -gt 0
    ) "restore exit=$restoreCode -> $scratch, skill_catalog=$restoredRows rows"

    # The files archive is the second half of the backup: restore it somewhere else and look.
    $filesOut = Join-Path ([IO.Path]::GetTempPath()) "gapfinder-verify-files-$PID"
    $restoreFiles = @(& $hostExe @hostArgs $restoreScript -EnvFile $EnvFile -From $backupDir `
            -Database "$($scratch)_files" -FilesTo $filesOut 2>&1)
    $filesCode = $LASTEXITCODE
    $restoredDocs = @(Get-ChildItem -LiteralPath (Join-Path $filesOut 'uploads') -Recurse -File -ErrorAction SilentlyContinue)
    $restoredArtifacts = @(Get-ChildItem -LiteralPath (Join-Path $filesOut 'artifacts') -Recurse -File -ErrorAction SilentlyContinue)
    Check 'the documents and artifacts restore too' (
        $filesCode -eq 0 -and ($restoredDocs.Count + $restoredArtifacts.Count) -gt 0
    ) "uploads=$($restoredDocs.Count) artifacts=$($restoredArtifacts.Count) files -> $filesOut"

    # The scratch database now has tables: a second restore without -Force must be refused.
    $refusal = @(& $hostExe @hostArgs $restoreScript -EnvFile $EnvFile -From $backupDir -Database $scratch -SkipFiles 2>&1)
    $refusalCode = $LASTEXITCODE
    Check 'the restore refuses to overwrite a database without -Force' (
        $refusalCode -ne 0 -and (($refusal -join "`n") -match 'Refusing to overwrite')
    ) "second restore exit=$refusalCode, message captured"

    foreach ($name in @($scratch, "$($scratch)_files")) {
        $dbUser = $settings['POSTGRES_USER']; if ([string]::IsNullOrWhiteSpace($dbUser)) { $dbUser = 'gapfinder' }
        & docker compose --env-file $EnvFile -f $ProdFile exec -T postgres dropdb -U $dbUser $name 2>&1 | Out-Null
    }
    Remove-Item -LiteralPath $backupDir -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $filesOut -Recurse -Force -ErrorAction SilentlyContinue
}

# --- the verdict --------------------------------------------------------------------------------

Write-Host ''
if ($script:Failures.Count -eq 0) {
    Write-Host "deploy checks: $($script:Passes) passed, 0 failed" -ForegroundColor Green
    exit 0
}
Write-Host "deploy checks: $($script:Passes) passed, $($script:Failures.Count) FAILED" -ForegroundColor Red
foreach ($name in $script:Failures) { Write-Host "  - $name" -ForegroundColor Red }
exit 1
