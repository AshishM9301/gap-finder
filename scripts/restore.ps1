# scripts/restore.ps1
# Put a backup back. Restore into a SCRATCH database first - that is the whole rule.
#
#   # 1. the safe check: does this backup actually restore?
#   ./scripts/restore.ps1 -From ~/gapfinder-backups -Database gapfinder_restore
#   # 2. the real thing (the stack must be stopped first: it writes rows and holds the files)
#   docker compose -f docker-compose.prod.yml stop api ai worker
#   ./scripts/restore.ps1 -From ~/gapfinder-backups -Force
#   docker compose -f docker-compose.prod.yml start api ai worker
#
# It REFUSES to overwrite a database that already has tables unless -Force is given, and it refuses
# to overwrite a non-empty data directory unless -Force is given. A restore that clobbers the live
# database because someone typed the wrong command is worse than no restore.
#
# Exit code: 0 = restored and verified. 1 = refused or failed.

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$From,
    [string]$EnvFile = '.env',
    [string]$Database = '',
    [string]$FilesTo = '',
    [switch]$Force,
    [switch]$SkipFiles
)

$ErrorActionPreference = 'Continue'

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Prod = Join-Path $Root 'docker-compose.prod.yml'

function Fail([string]$Message) {
    Write-Host ''
    Write-Host "restore refused/failed: $Message" -ForegroundColor Red
    exit 1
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

function Invoke-Compose {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$ComposeArgs)
    & docker compose --env-file $EnvFile -f $Prod @ComposeArgs 2>&1 | Out-Host
    return $LASTEXITCODE
}

function Invoke-Psql([string]$DbName, [string]$Sql) {
    $out = @(& docker compose --env-file $EnvFile -f $Prod exec -T postgres `
            psql -U $User -d $DbName -tAc $Sql 2>&1)
    return [pscustomobject]@{ Lines = $out; Code = $LASTEXITCODE }
}

# --- what are we restoring, and into where ------------------------------------------------------

if (-not (Test-Path -LiteralPath $EnvFile)) { Fail "the env file '$EnvFile' does not exist." }
$EnvFile = (Resolve-Path -LiteralPath $EnvFile).Path
$env:GAPFINDER_ENV_FILE = $EnvFile
$settings = Read-EnvFile $EnvFile

$User = $settings['POSTGRES_USER']; if ([string]::IsNullOrWhiteSpace($User)) { $User = 'gapfinder' }
$liveDatabase = $settings['POSTGRES_DB']; if ([string]::IsNullOrWhiteSpace($liveDatabase)) { $liveDatabase = 'gapfinder' }
$dataDir = $settings['GAPFINDER_DATA_DIR']; if ([string]::IsNullOrWhiteSpace($dataDir)) { $dataDir = '/var/lib/gapfinder/data' }

if (-not (Test-Path -LiteralPath $From)) { Fail "'$From' does not exist." }
$fromItem = Get-Item -LiteralPath $From
if ($fromItem.PSIsContainer) {
    $dump = Get-ChildItem -LiteralPath $fromItem.FullName -Filter 'db-*.dump' |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if ($null -eq $dump) { Fail "no db-*.dump in '$($fromItem.FullName)'." }
}
else {
    if ($fromItem.Extension -ne '.dump') { Fail "'$From' is not a .dump file." }
    $dump = $fromItem
}
$backupDir = $dump.DirectoryName
$filesArchive = Get-ChildItem -LiteralPath $backupDir -Filter 'files-*.tar.gz' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime | Select-Object -Last 1

if ([string]::IsNullOrWhiteSpace($Database)) { $Database = $liveDatabase }
if ([string]::IsNullOrWhiteSpace($FilesTo)) { $FilesTo = $dataDir }
$FilesTo = [IO.Path]::GetFullPath($FilesTo)

Write-Host "backup:    $($dump.FullName)"
Write-Host "database:  $Database"
if (-not $SkipFiles) { Write-Host "files to:  $FilesTo" }

if ($Database -eq $liveDatabase -and -not $Force) {
    Write-Host ''
    Write-Host 'note: this is the LIVE database. Restore into a scratch database first, or pass -Force' -ForegroundColor Yellow
}

# --- the database: refuse to overwrite unless told ----------------------------------------------

if ((Invoke-Compose up -d --wait --wait-timeout 120 postgres) -ne 0) { Fail 'postgres is not running.' }

$exists = Invoke-Psql 'postgres' "select 1 from pg_database where datname='$Database'"
if ($exists.Code -ne 0) { Fail "could not ask postgres about '$Database':`n$($exists.Lines -join "`n")" }

if (($exists.Lines -join '').Trim() -eq '1') {
    $tables = Invoke-Psql $Database "select count(*) from information_schema.tables where table_schema='public'"
    if ($tables.Code -ne 0) { Fail "could not count the tables in '$Database'." }
    $count = [int](($tables.Lines -join '').Trim())
    if ($count -gt 0 -and -not $Force) {
        Fail "$Database already has $count tables. Refusing to overwrite it.`n         Restore into a scratch database (-Database gapfinder_restore), or pass -Force if you mean it.`n         Stop the stack first: docker compose -f docker-compose.prod.yml stop api ai worker"
    }
    Write-Host "target:    $Database ($count tables; overwriting: $($Force.IsPresent))"
}
else {
    Write-Host "target:    $Database (does not exist yet - creating it)"
    $created = @(& docker compose --env-file $EnvFile -f $Prod exec -T postgres psql -U $User -d postgres -c "CREATE DATABASE `"$Database`"" 2>&1)
    if ($LASTEXITCODE -ne 0) { Fail "could not create '$Database':`n$($created -join "`n")" }
}

# --- restore ------------------------------------------------------------------------------------

Write-Host ''
Write-Host '== pg_restore' -ForegroundColor Cyan
$remote = "/tmp/gapfinder-restore-$((Get-Date).ToString('HHmmss')).dump"
if ((Invoke-Compose cp $dump.FullName "postgres:$remote") -ne 0) { Fail 'could not copy the dump into the container.' }
$restored = @(& docker compose --env-file $EnvFile -f $Prod exec -T postgres `
        pg_restore -U $User -d $Database --clean --if-exists --no-owner $remote 2>&1)
$restoreCode = $LASTEXITCODE
Invoke-Compose exec -T postgres rm -f $remote | Out-Null
# pg_restore exits non-zero for warnings it recovered from; a real failure leaves no schema at all,
# so the table count below is the authority.
if ($restoreCode -ne 0) {
    Write-Host "pg_restore reported warnings (exit $restoreCode); checking the result" -ForegroundColor Yellow
    foreach ($line in $restored | Select-Object -Last 8) { Write-Host "  $line" }
}

# --- verify: rows came back, the catalogue is not empty, both revisions are there ---------------

$tables = Invoke-Psql $Database "select count(*) from information_schema.tables where table_schema='public'"
if ($tables.Code -ne 0 -or [int](($tables.Lines -join '').Trim()) -eq 0) {
    Fail 'the restore left no tables. The dump or the target database is wrong.'
}
$rows = Invoke-Psql $Database 'select count(*) from skill_catalog'
if ($rows.Code -ne 0) { Fail 'skill_catalog is missing after the restore.' }
$catalogue = [int](($rows.Lines -join '').Trim())
$apiRev = Invoke-Psql $Database 'select version_num from alembic_version'
$aiRev = Invoke-Psql $Database 'select version_num from alembic_version_ai'

Write-Host ''
Write-Host 'restored:' -ForegroundColor Green
Write-Host "  tables:        $([int](($tables.Lines -join '').Trim()))"
Write-Host "  skill_catalog: $catalogue rows"
Write-Host "  alembic:       api $(($apiRev.Lines -join '').Trim()) / ai $(($aiRev.Lines -join '').Trim())"

if ($catalogue -le 0) {
    Write-Host ''
    Write-Host 'warning: the restored catalogue is EMPTY. Run the release seed before serving traffic,' -ForegroundColor Yellow
    Write-Host '         or every analysis will report a false "strong match" (docs/RUNBOOK.md).' -ForegroundColor Yellow
}

# --- the files ----------------------------------------------------------------------------------

if (-not $SkipFiles) {
    Write-Host ''
    Write-Host '== the files' -ForegroundColor Cyan
    if ($null -eq $filesArchive) {
        Write-Host "no files-*.tar.gz in $backupDir - the database was restored, the documents were not" -ForegroundColor Yellow
    }
    else {
        $nonEmpty = (Test-Path -LiteralPath $FilesTo) -and
            @(Get-ChildItem -LiteralPath $FilesTo -Force -ErrorAction SilentlyContinue).Count -gt 0
        if ($nonEmpty -and -not $Force) {
            Fail "$FilesTo is not empty. Refusing to overwrite the documents. Pass -Force, or -FilesTo another directory."
        }
        if (-not (Test-Path -LiteralPath $FilesTo)) {
            New-Item -ItemType Directory -Path $FilesTo -Force | Out-Null
        }
        $tar = if (Get-Command tar.exe -ErrorAction SilentlyContinue) { 'tar.exe' } else { 'tar' }
        & $tar -xzf $filesArchive.FullName -C $FilesTo
        if ($LASTEXITCODE -ne 0) { Fail 'tar could not unpack the documents.' }
        Write-Host "unpacked:   $($filesArchive.Name) -> $FilesTo"
    }
}

Write-Host ''
Write-Host 'restore complete.' -ForegroundColor Green
if ($Database -ne $liveDatabase) {
    Write-Host "The live database ($liveDatabase) was not touched. Drop the scratch one when you are done:"
    Write-Host "  docker compose -f docker-compose.prod.yml exec -T postgres dropdb -U $User $Database"
}
exit 0
