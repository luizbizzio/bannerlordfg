# SPDX-License-Identifier: GPL-3.0-only
[CmdletBinding()]
param([string]$OutputRoot = 'out')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
& (Join-Path $PSScriptRoot 'Sync-Version.ps1') -Check
$version = (Get-Content -Raw (Join-Path $root 'VERSION')).Trim()
$archiveName = "BannerlordFG-v$version.zip"
$archive = Join-Path $root $archiveName
if (!(Test-Path -LiteralPath $archive)) { throw "Package missing: $archiveName" }
$dest = New-Item -ItemType Directory -Force -Path $OutputRoot
$moduleBin = Join-Path $root 'Module/BannerlordFG/bin/Win64_Shipping_Client'
foreach ($name in @('BannerlordFG.dll','BannerlordFG.Maintenance.dll')) {
    $file = Join-Path $moduleBin $name
    $assembly = [Reflection.AssemblyName]::GetAssemblyName($file).Version.ToString()
    $fileVersion = [Diagnostics.FileVersionInfo]::GetVersionInfo($file).FileVersion
    if ($assembly -ne "$version.0" -or $fileVersion -ne "$version.0") {
        throw "$name has assembly version $assembly and file version $fileVersion, expected $version.0"
    }
}
Copy-Item -LiteralPath $archive -Destination $dest.FullName
$hash = (Get-FileHash -LiteralPath (Join-Path $dest.FullName $archiveName)).Hash.ToLowerInvariant()
[IO.File]::WriteAllText((Join-Path $dest.FullName "$archiveName.sha256"), "$hash  $archiveName`n", [Text.UTF8Encoding]::new($false))
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$msbuild = & $vswhere -latest -prerelease -products '*' -find 'MSBuild\**\Bin\MSBuild.exe' | Select-Object -First 1
if (!$msbuild) { throw 'MSBuild identity unavailable' }
$compiler = Join-Path (Split-Path -Parent $msbuild) 'Roslyn/csc.exe'
$commit = (& git -C $root rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Could not identify source commit' }
$lock = Join-Path $root 'src/BannerlordFG.Setup/packages.lock.json'
if (!(Test-Path -LiteralPath $lock)) { throw 'NuGet lock missing' }
[ordered]@{
    version = $version
    sourceCommit = $commit
    archive = $archiveName
    sha256 = $hash
    runnerImage = $env:ImageVersion
    msbuild = [Diagnostics.FileVersionInfo]::GetVersionInfo($msbuild).FileVersion
    compiler = [Diagnostics.FileVersionInfo]::GetVersionInfo($compiler).FileVersion
    compileDependencies = (Get-Content -Raw (Join-Path $PSScriptRoot 'dependencies.json') | ConvertFrom-Json)
    nugetLockSha256 = (Get-FileHash -LiteralPath $lock).Hash.ToLowerInvariant()
} | ConvertTo-Json -Depth 6 | ForEach-Object {
    # Same bytes (UTF-8, no BOM) on Windows PowerShell 5.1 and PowerShell 7.
    [IO.File]::WriteAllText((Join-Path $dest.FullName 'build-info.json'), $_, [Text.UTF8Encoding]::new($false))
}
Write-Host "SHA-256: $hash"
