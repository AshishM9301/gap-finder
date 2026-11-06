# scripts/check-env.ps1
# Proves the pinned stack resolves on this machine.
#
#   * every `name==version` pin in apps/api/requirements.txt and apps/ai/requirements.txt
#     must be installed at exactly that version
#   * every pin in apps/web/package.json (dependencies + devDependencies) must match
#     what is installed under apps/web/node_modules
#   * both Python requirement files must stay identical (they share one list for now)
#
# Usage (from the repo root):
#   ./scripts/check-env.ps1          # uses .venv\Scripts\python.exe when present
#   .venv\Scripts\Activate.ps1; ./scripts/check-env.ps1
#
# Exit code: 0 = everything matches, 1 = at least one mismatch / missing pin.

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Failures = New-Object 'System.Collections.Generic.List[string]'

function Get-RepoPython {
    $venvPython = Join-Path $Root '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venvPython) { return $venvPython }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($null -eq $cmd) { throw 'python not found on PATH and no .venv exists' }
    return $cmd.Source
}

function Read-Pins {
    param([Parameter(Mandatory = $true)][string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) { throw "missing requirement file: $Path" }

    $pins = [ordered]@{}
    foreach ($line in Get-Content -LiteralPath $Path) {
        $trim = $line.Trim()
        if ($trim -eq '' -or $trim.StartsWith('#')) { continue }
        if ($trim -match '^(?<name>[A-Za-z0-9_.\-]+)==(?<version>[^;\s]+)$') {
            $pins[$Matches['name']] = $Matches['version']
        }
        else {
            throw "unpinned requirement in ${Path}: $trim"
        }
    }
    return $pins
}

function Format-Row {
    param([string]$Name, [string]$Pinned, [string]$Installed, [string]$State)
    '{0,-36} {1,-16} {2,-16} {3}' -f $Name, $Pinned, $Installed, $State
}

Write-Host '== runtime =='
$python = Get-RepoPython
Write-Host ("python  {0}" -f (& $python --version))
if (Get-Command node -ErrorAction SilentlyContinue) {
    Write-Host ("node    {0}" -f (& node --version))
}
if (Get-Command pnpm -ErrorAction SilentlyContinue) {
    Write-Host ("pnpm    {0}" -f (& pnpm --version))
}
Write-Host ''

# ---------------------------------------------------------------- python pins
Write-Host '== python pins (apps/api/requirements.txt) =='
$apiPins = Read-Pins (Join-Path $Root 'apps\api\requirements.txt')
$aiPins = Read-Pins (Join-Path $Root 'apps\ai\requirements.txt')

$apiNames = @($apiPins.Keys) | Sort-Object
$aiNames = @($aiPins.Keys) | Sort-Object
if (($apiNames -join ',') -ne ($aiNames -join ',')) {
    $Failures.Add('apps/api and apps/ai requirement files have different package sets')
}

$probe = @'
import importlib.metadata as md
import sys

for name in sys.argv[1:]:
    try:
        print(f'{name}={md.version(name)}')
    except md.PackageNotFoundError:
        print(f'{name}=MISSING')
'@

$installed = New-Object 'System.Collections.Hashtable' ([System.StringComparer]::OrdinalIgnoreCase)
$probeOutput = & $python -c $probe @apiNames
foreach ($row in $probeOutput) {
    $parts = $row -split '=', 2
    if ($parts.Count -eq 2) { $installed[$parts[0]] = $parts[1] }
}

Write-Host (Format-Row 'package' 'pinned' 'installed' 'state')
foreach ($name in $apiNames) {
    $pinned = $apiPins[$name]
    $actual = $installed[$name]
    if ($null -eq $actual -or $actual -eq 'MISSING') {
        $Failures.Add("python: $name==$pinned is not installed")
        Write-Host (Format-Row $name $pinned 'MISSING' 'FAIL')
    }
    elseif ($actual -ne $pinned) {
        $Failures.Add("python: $name pinned $pinned but installed $actual")
        Write-Host (Format-Row $name $pinned $actual 'MISMATCH')
    }
    else {
        Write-Host (Format-Row $name $pinned $actual 'ok')
    }
}
Write-Host ''

# ------------------------------------------------------------------- npm pins
Write-Host '== npm pins (apps/web/package.json) =='
$webDir = Join-Path $Root 'apps\web'
$packageJsonPath = Join-Path $webDir 'package.json'
$nodeModules = Join-Path $webDir 'node_modules'

if (-not (Test-Path -LiteralPath $packageJsonPath)) { throw "missing $packageJsonPath" }
if (-not (Test-Path -LiteralPath $nodeModules)) {
    $Failures.Add('apps/web/node_modules is missing - run `pnpm install` in apps/web')
    Write-Host 'apps/web/node_modules is missing - run `pnpm install` in apps/web'
}
else {
    $manifest = Get-Content -LiteralPath $packageJsonPath -Raw | ConvertFrom-Json

    $npmPins = [ordered]@{}
    foreach ($section in @('dependencies', 'devDependencies')) {
        $node = $manifest.PSObject.Properties[$section]
        if ($null -eq $node -or $null -eq $node.Value) { continue }
        foreach ($prop in $node.Value.PSObject.Properties) {
            $npmPins[$prop.Name] = [string]$prop.Value
        }
    }

    Write-Host (Format-Row 'package' 'pinned' 'installed' 'state')
    foreach ($name in ($npmPins.Keys | Sort-Object)) {
        $pinned = $npmPins[$name]
        if ($pinned -match '[\^~><=*]') {
            $Failures.Add("npm: $name uses a range ('$pinned') instead of an exact pin")
            Write-Host (Format-Row $name $pinned '-' 'RANGE')
            continue
        }

        $pkgJson = Join-Path (Join-Path $nodeModules ($name -replace '/', '\')) 'package.json'
        if (-not (Test-Path -LiteralPath $pkgJson)) {
            $Failures.Add("npm: $name is not installed under apps/web/node_modules")
            Write-Host (Format-Row $name $pinned 'MISSING' 'FAIL')
            continue
        }

        $actual = [string](Get-Content -LiteralPath $pkgJson -Raw | ConvertFrom-Json).version
        if ($actual -ne $pinned) {
            $Failures.Add("npm: $name pinned $pinned but installed $actual")
            Write-Host (Format-Row $name $pinned $actual 'MISMATCH')
        }
        else {
            Write-Host (Format-Row $name $pinned $actual 'ok')
        }
    }
}
Write-Host ''

if ($Failures.Count -gt 0) {
    Write-Host '== failures ==' -ForegroundColor Red
    foreach ($failure in $Failures) { Write-Host " - $failure" -ForegroundColor Red }
    exit 1
}

Write-Host 'CHECK-ENV OK - every pin resolves to the installed version.' -ForegroundColor Green
exit 0
