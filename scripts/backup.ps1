# scripts/backup.ps1
# Back up all three things the product's data is: the database, data/uploads and data/artifacts.
#
#   ./scripts/backup.ps1                              # to GAPFINDER_BACKUP_DIR or ~/gapfinder-backups
#   ./scripts/backup.ps1 -BackupDir D:\backups
#   ./scripts/backup.ps1 -SkipFiles                   # the database only
#
# A database dump alone is not a backup: the user's documents and the generated reports live on
# the disk. This script writes, in one directory outside the repository:
#
#   db-<stamp>.dump        pg_dump --format=custom (pg_restore reads it, and it is compressed)
#   files-<stamp>.tar.gz   data/uploads + data/artifacts
#   manifest-<stamp>.json  sizes, sha256, row counts, both Alembic revisions
#
# It never touches the live database beyond reading it, and it never writes inside the repo.
# Exit code: 0 = all three written and the dump verified; 1 = failure.

[CmdletBinding()]
param(
    [string]$EnvFile = '.env',
    [string]$BackupDir = '',
    [switch]$SkipFiles
)

$ErrorActionPreference = 'Continue'

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Prod = Join-Path $Root 'docker-compose.prod.yml'

function Fail([string]$Message) {
    Write-Host ''
    Write-Host "backup failed: $Message" -ForegroundColor Red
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

function Get-RowCount([string]$Table) {
    $out = @(& docker compose --env-file $EnvFile -f $Prod exec -T postgres `
            psql -U $User -d $Database -tAc "select count(*) from $Table" 2>&1)
    if ($LASTEXITCODE -ne 0) { return $null }
    $value = ($out | Where-Object { $_ -match '^\s*\d+\s*$' } | Select-Object -First 1)
    if ($null -eq $value) { return $null }
    return [int]$value.Trim()
}

function Get-Revision([string]$Table) {
    $out = @(& docker compose --env-file $EnvFile -f $Prod exec -T postgres `
            psql -U $User -d $Database -tAc "select version_num from $Table" 2>&1)
    if ($LASTEXITCODE -ne 0) { return $null }
    $value = ($out | Where-Object { $_.Trim() -ne '' } | Select-Object -First 1)
    if ($null -eq $value) { return $null }
    return $value.Trim()
}

# --- resolve where things are -------------------------------------------------------------------

if (-not (Test-Path -LiteralPath $EnvFile)) { Fail "the env file '$EnvFile' does not exist." }
$EnvFile = (Resolve-Path -LiteralPath $EnvFile).Path
$env:GAPFINDER_ENV_FILE = $EnvFile
$settings = Read-EnvFile $EnvFile

$User = $settings['POSTGRES_USER']; if ([string]::IsNullOrWhiteSpace($User)) { $User = 'gapfinder' }
$Database = $settings['POSTGRES_DB']; if ([string]::IsNullOrWhiteSpace($Database)) { $Database = 'gapfinder' }
$dataDir = $settings['GAPFINDER_DATA_DIR']; if ([string]::IsNullOrWhiteSpace($dataDir)) { $dataDir = '/var/lib/gapfinder/data' }

if ([string]::IsNullOrWhiteSpace($BackupDir)) {
    if (-not [string]::IsNullOrWhiteSpace($env:GAPFINDER_BACKUP_DIR)) { $BackupDir = $env:GAPFINDER_BACKUP_DIR }
    elseif (-not [string]::IsNullOrWhiteSpace($settings['GAPFINDER_BACKUP_DIR'])) { $BackupDir = $settings['GAPFINDER_BACKUP_DIR'] }
    else { $BackupDir = Join-Path $HOME 'gapfinder-backups' }
}
$BackupDir = [IO.Path]::GetFullPath($BackupDir)
$rootFull = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
if ($BackupDir.TrimEnd('\', '/').StartsWith($rootFull, [StringComparison]::OrdinalIgnoreCase)) {
    Fail "the backup directory ($BackupDir) is inside the repository. A backup of user data must not live in the code tree."
}
if (-not (Test-Path -LiteralPath $BackupDir)) { New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null }

$stamp = (Get-Date).ToString('yyyyMMdd-HHmmss')
$dumpName = "db-$stamp.dump"
$filesName = "files-$stamp.tar.gz"
$manifestName = "manifest-$stamp.json"
$dumpPath = Join-Path $BackupDir $dumpName
$filesPath = Join-Path $BackupDir $filesName
$manifestPath = Join-Path $BackupDir $manifestName

Write-Host "backup:    $BackupDir"
Write-Host "database:  $Database (user $User)"
Write-Host "data dir:  $dataDir"

# --- the database -------------------------------------------------------------------------------

Write-Host ''
Write-Host '== the database (pg_dump --format=custom)' -ForegroundColor Cyan
if ((Invoke-Compose up -d --wait --wait-timeout 120 postgres) -ne 0) {
    Fail 'postgres is not running.'
}

$remoteDump = "/tmp/gapfinder-$stamp.dump"
if ((Invoke-Compose exec -T postgres pg_dump -U $User -d $Database --format=custom --file=$remoteDump) -ne 0) {
    Fail 'pg_dump failed.'
}
# Verify it is a readable archive before declaring it a backup.
$check = @(& docker compose --env-file $EnvFile -f $Prod exec -T postgres pg_restore --list $remoteDump 2>&1)
$checkCode = $LASTEXITCODE
if ($checkCode -ne 0) {
    Invoke-Compose exec -T postgres rm -f $remoteDump | Out-Null
    Fail "the dump is not readable by pg_restore:`n$($check -join "`n")"
}
if ((Invoke-Compose cp "postgres:$remoteDump" $dumpPath) -ne 0) {
    Invoke-Compose exec -T postgres rm -f $remoteDump | Out-Null
    Fail 'could not copy the dump out of the container.'
}
Invoke-Compose exec -T postgres rm -f $remoteDump | Out-Null

if (-not (Test-Path -LiteralPath $dumpPath)) { Fail 'the dump file was not written.' }
if ((Get-Item -LiteralPath $dumpPath).Length -le 0) { Fail 'the dump file is empty.' }
Write-Host "dump:      $dumpName ($((Get-Item -LiteralPath $dumpPath).Length) bytes, sha256 $((Get-FileHash -LiteralPath $dumpPath -Algorithm SHA256).Hash.Substring(0, 12))...)"

# --- the files ----------------------------------------------------------------------------------

$filesWritten = $false
if ($SkipFiles) {
    Write-Host ''
    Write-Host '== the files: skipped (-SkipFiles)' -ForegroundColor Yellow
}
else {
    Write-Host ''
    Write-Host '== the files (data/uploads + data/artifacts)' -ForegroundColor Cyan
    if (-not (Test-Path -LiteralPath $dataDir)) {
        Fail "the data directory '$dataDir' does not exist. Set GAPFINDER_DATA_DIR to the directory the stack mounts."
    }
    $tar = if (Get-Command tar.exe -ErrorAction SilentlyContinue) { 'tar.exe' } else { 'tar' }
    $members = @()
    foreach ($name in @('uploads', 'artifacts')) {
        if (Test-Path -LiteralPath (Join-Path $dataDir $name)) { $members += $name }
    }
    if ($members.Count -eq 0) {
        Write-Host 'no uploads/ or artifacts/ under the data dir: writing an empty archive' -ForegroundColor Yellow
    }
    & $tar -czf $filesPath -C $dataDir @members
    if ($LASTEXITCODE -ne 0) { Fail 'tar failed to archive the data directory.' }
    if (-not (Test-Path -LiteralPath $filesPath)) { Fail 'the files archive was not written.' }
    $filesWritten = $true
    Write-Host "files:     $filesName ($((Get-Item -LiteralPath $filesPath).Length) bytes)"
}

# --- the manifest: what a restore needs to know -------------------------------------------------

$filesEntry = $null
if ($filesWritten) {
    $filesEntry = [ordered]@{
        file   = $filesName
        bytes  = (Get-Item -LiteralPath $filesPath).Length
        sha256 = (Get-FileHash -LiteralPath $filesPath -Algorithm SHA256).Hash.ToLower()
    }
}

$manifest = [ordered]@{
    created_at = (Get-Date).ToUniversalTime().ToString('o')
    host       = $env:COMPUTERNAME
    database   = $Database
    user       = $User
    data_dir   = $dataDir
    dump       = [ordered]@{
        file   = $dumpName
        bytes  = (Get-Item -LiteralPath $dumpPath).Length
        sha256 = (Get-FileHash -LiteralPath $dumpPath -Algorithm SHA256).Hash.ToLower()
    }
    files      = $filesEntry
    revisions  = [ordered]@{
        api = (Get-Revision 'alembic_version')
        ai  = (Get-Revision 'alembic_version_ai')
    }
    rows       = [ordered]@{
        skill_catalog = (Get-RowCount 'skill_catalog')
        sessions      = (Get-RowCount 'sessions')
        analyses      = (Get-RowCount 'analyses')
        llm_calls     = (Get-RowCount 'llm_calls')
    }
}
$manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $manifestPath -Encoding UTF8

if ($manifest.rows.skill_catalog -eq 0) {
    Write-Host ''
    Write-Host 'warning: skill_catalog is empty in this database. A restore of this dump would report' -ForegroundColor Yellow
    Write-Host '         "strong match" for everything until the release seed runs (docs/RUNBOOK.md).' -ForegroundColor Yellow
}

Write-Host ''
Write-Host 'backup complete:' -ForegroundColor Green
Write-Host "  $dumpPath"
if ($filesWritten) { Write-Host "  $filesPath" }
Write-Host "  $manifestPath"
Write-Host ''
Write-Host "restore it into a scratch database first: ./scripts/restore.ps1 -From $BackupDir -Database gapfinder_restore"
exit 0
