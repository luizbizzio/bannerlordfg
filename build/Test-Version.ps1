# SPDX-License-Identifier: GPL-3.0-only
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$sync = Join-Path $PSScriptRoot 'Sync-Version.ps1'
& $sync -Check
# Exercise a real version bump on a disposable copy instead of changing the checkout.
$temp = Join-Path ([IO.Path]::GetTempPath()) ('BannerlordFG-version-test-' + [guid]::NewGuid())
$files = @('VERSION','BUILD_WINDOWS.cmd','README.md','RECOVER_OPTISCALER.cmd',
    'build/Sync-Version.ps1','Module/BannerlordFG/SubModule.xml','Module/BannerlordFG/README_FIRST_RUN.txt',
    'Module/BannerlordFG/RECOVERY_GUIDE.txt','src/BannerlordFG/Properties/AssemblyInfo.cs',
    'src/BannerlordFG.Setup/Properties/AssemblyInfo.cs','src/BannerlordFG.Setup/OptiInstaller.cs')
try {
    foreach ($file in $files) {
        $dest = Join-Path $temp $file
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
        Copy-Item -LiteralPath (Join-Path $root $file) -Destination $dest
    }
    $copy = Join-Path $temp 'build/Sync-Version.ps1'
    $current = (Get-Content -Raw (Join-Path $temp 'VERSION')).Trim()
    $next = if ($current -eq '9.8.7') { '9.8.8' } else { '9.8.7' }
    & $copy -Version $next
    & $copy -Check -ExpectedTag "v$next"
    if ((Get-Content -Raw (Join-Path $temp 'VERSION')).Trim() -ne $next) { throw 'Version was not updated' }
    $cmd = [IO.File]::ReadAllText((Join-Path $temp 'BUILD_WINDOWS.cmd'))
    if ($cmd.Contains("`n") -and $cmd.Replace("`r`n", '').Contains("`n")) { throw 'CMD line endings changed' }
    $rejected = $false
    try { & $copy -Check -ExpectedTag 'v0.0.0' } catch { $rejected = $true }
    if (!$rejected) { throw 'Mismatched tag was not blocked' }
    $rejected = $false
    try { & $copy -Version '1.02.3' } catch { $rejected = $true }
    if (!$rejected) { throw 'Invalid version was not blocked' }
    # Change only VERSION to verify that the check detects stale projections.
    [IO.File]::WriteAllText((Join-Path $temp 'VERSION'), "5.4.3`n")
    $rejected = $false
    try { & $copy -Check } catch { $rejected = $true }
    if (!$rejected) { throw 'Stale version fields were not blocked' }
    Write-Host 'Version sync, tag mismatch, invalid version and stale fields: PASS'
} finally {
    if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Recurse -Force }
}
