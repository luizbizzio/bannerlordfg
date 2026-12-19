# SPDX-License-Identifier: GPL-3.0-only
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$ReferenceRoot)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pins = Get-Content -Raw (Join-Path $PSScriptRoot 'dependencies.json') | ConvertFrom-Json
$ReferenceRoot = [IO.Path]::GetFullPath($ReferenceRoot)
# A separate, empty compiler reference directory is mandatory. Never use a game directory.
if (Test-Path -LiteralPath $ReferenceRoot) { throw 'ReferenceRoot must be a new directory.' }
New-Item -ItemType Directory -Path $ReferenceRoot | Out-Null
$bin = New-Item -ItemType Directory -Force -Path (Join-Path $ReferenceRoot 'bin\Win64_Shipping_Client')
$temp = Join-Path ([IO.Path]::GetTempPath()) ('BannerlordFG-references-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $temp | Out-Null
function Get-Package($pin) {
    $id = $pin.package.ToLowerInvariant()
    $ver = $pin.version
    $file = Join-Path $temp "$id.zip"
    $url = "https://api.nuget.org/v3-flatcontainer/$id/$ver/$id.$ver.nupkg"
    & curl.exe --fail --location --retry 3 --silent --show-error --output $file $url
    if ($LASTEXITCODE -ne 0) { throw "Download failed: $id $ver" }
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $pin.sha256) { throw "Package hash mismatch: $id $ver" }
    $dir = Join-Path $temp $id
    Expand-Archive -LiteralPath $file -DestinationPath $dir -Force
    return (Join-Path $dir $pin.asset)
}
try {
    $refs = Get-Package $pins.bannerlord
    Copy-Item -Path (Join-Path $refs '*.dll') -Destination $bin.FullName
    Copy-Item -LiteralPath (Get-Package $pins.systemManagement) -Destination $bin.FullName
    $id = [Reflection.AssemblyName]::GetAssemblyName((Join-Path $bin.FullName 'System.Management.dll')).FullName
    if ($id -ne $pins.systemManagement.assemblyIdentity) { throw 'Incorrect System.Management reference identity' }
    foreach ($name in @('TaleWorlds.DotNet.dll','TaleWorlds.MountAndBlade.dll','TaleWorlds.Library.dll','TaleWorlds.Localization.dll','TaleWorlds.Core.dll','TaleWorlds.Engine.dll','TaleWorlds.MountAndBlade.ViewModelCollection.dll')) {
        if (!(Test-Path -LiteralPath (Join-Path $bin.FullName $name))) { throw "Missing reference: $name" }
    }
    # Harmony is a shipped dependency, unlike the compile-only game references.
    $harmony = Get-Package $pins.harmony
    Copy-Item -LiteralPath $harmony -Destination (Join-Path $root 'deps/Harmony/0Harmony.dll') -Force
    Write-Host "Prepared pinned compilation references: $ReferenceRoot"
} finally {
    Remove-Item -LiteralPath $temp -Recurse -Force
}
