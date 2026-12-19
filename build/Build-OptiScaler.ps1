# SPDX-License-Identifier: GPL-3.0-only
# Builds OptiScaler.dll from the pinned upstream commit plus patches/optiscaler (live XeFG multiplier).
# The result goes to deps/OptiScalerLive and is reused while the commit and the patch stay the same.
# Requires git and Visual Studio 2022 (or Build Tools) with the C++ desktop workload.
[CmdletBinding()]
param(
    [string]$WorkRoot = (Join-Path ([IO.Path]::GetTempPath()) 'BannerlordFG-optiscaler'),
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pin = (Get-Content -Raw (Join-Path $PSScriptRoot 'dependencies.json') | ConvertFrom-Json).optiscalerLive
if ($pin.commit -notmatch '^[0-9a-f]{40}$') { throw 'optiscalerLive.commit must be a full commit SHA.' }
$patch = Join-Path $root $pin.patch
$output = Join-Path $root $pin.output
$stampPath = "$output.source"
if (-not (Test-Path -LiteralPath $patch)) { throw "Missing patch: $patch" }
$patchHash = (Get-FileHash -LiteralPath $patch -Algorithm SHA256).Hash.ToLowerInvariant()
$stamp = "$($pin.commit) $patchHash"

if (-not $Force -and (Test-Path -LiteralPath $output) -and (Test-Path -LiteralPath $stampPath) -and
    ((Get-Content -Raw -LiteralPath $stampPath).Trim() -eq $stamp)) {
    Write-Host "OptiScaler live build is current: $output"
    exit 0
}

function Invoke-Native([string]$exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "$exe $($arguments -join ' ') failed with exit code $LASTEXITCODE" }
}

$source = Join-Path $WorkRoot $pin.commit.Substring(0, 12)
if (-not (Test-Path -LiteralPath (Join-Path $source '.git'))) {
    if (Test-Path -LiteralPath $source) { Remove-Item -LiteralPath $source -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $source | Out-Null
    Invoke-Native git @('-C', $source, 'init', '--quiet')
    # Keep upstream's LF bytes so the LF patch applies the same on every machine.
    Invoke-Native git @('-C', $source, 'config', 'core.autocrlf', 'false')
    Invoke-Native git @('-C', $source, 'remote', 'add', 'origin', $pin.repository)
}
Invoke-Native git @('-C', $source, 'fetch', '--quiet', '--depth', '1', 'origin', $pin.commit)
Invoke-Native git @('-C', $source, 'checkout', '--quiet', '--force', $pin.commit)
Invoke-Native git @('-C', $source, 'clean', '-ffdxq', '-e', 'external/')
Invoke-Native git @('-C', $source, 'submodule', 'update', '--init', '--recursive', '--depth', '1', '--jobs', '8')
Invoke-Native git @('-C', $source, 'apply', '--check', '--whitespace=nowarn', $patch)
Invoke-Native git @('-C', $source, 'apply', '--whitespace=nowarn', $patch)

$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (-not (Test-Path -LiteralPath $vswhere)) { throw 'vswhere.exe not found. Install Visual Studio 2022 with C++.' }
$msbuild = & $vswhere -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 `
    -find 'MSBuild\**\Bin\MSBuild.exe' | Select-Object -First 1
if (-not $msbuild) { throw 'MSBuild with the C++ x64 tools was not found by vswhere.' }

Invoke-Native $msbuild @((Join-Path $source 'OptiScaler.sln'), '/m', '/nologo', '/verbosity:minimal',
    '/p:Configuration=Release', '/p:Platform=x64')
$built = Join-Path $source 'x64\Release\a\OptiScaler.dll'
if (-not (Test-Path -LiteralPath $built)) { throw "OptiScaler build output not found: $built" }

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $output) | Out-Null
Copy-Item -LiteralPath $built -Destination $output -Force
Set-Content -LiteralPath $stampPath -Value $stamp -Encoding ascii
$hash = (Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Host "Built OptiScaler $($pin.nightly) ($($pin.commit.Substring(0, 8))) with the live XeFG patch: $hash"
