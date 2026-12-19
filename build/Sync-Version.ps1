# SPDX-License-Identifier: GPL-3.0-only
[CmdletBinding()]
param(
    [string]$Version,
    [switch]$Check,
    [string]$ExpectedTag
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$versionPath = Join-Path $root 'VERSION'
if ($Check -and $PSBoundParameters.ContainsKey('Version')) {
    throw '-Check cannot change the version.'
}
if (!$PSBoundParameters.ContainsKey('Version')) {
    $Version = [IO.File]::ReadAllText($versionPath).Trim()
}
if ($Version -notmatch '^(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})$' -or
    @($Version.Split('.') | Where-Object { [int]$_ -gt 65534 }).Count -ne 0) {
    throw 'VERSION must contain a numeric MAJOR.MINOR.PATCH version (0 through 65534 per part).'
}
if ($ExpectedTag -and $ExpectedTag -cne "v$Version") {
    throw "Tag $ExpectedTag does not match VERSION $Version."
}
# Keep tracked projections for the game, docs and deterministic compiler inputs.
# Replace only explicit version fields. Preserve existing line endings and encoding.
$number = '[0-9]+\.[0-9]+\.[0-9]+'
$rules = @(
    @{ Path = 'BUILD_WINDOWS.cmd'; Pattern = '(?m)(^set "MOD_VERSION=)' + $number + '(")'; Count = 1 },
    @{ Path = 'Module/BannerlordFG/SubModule.xml'; Pattern = '(<Version value="v)' + $number + '(")'; Count = 1 },
    @{ Path = 'Module/BannerlordFG/README_FIRST_RUN.txt'; Pattern = '(?m)(^BannerlordFG v)' + $number + '( - Player instructions)'; Count = 1 },
    @{ Path = 'Module/BannerlordFG/RECOVERY_GUIDE.txt'; Pattern = '(?m)(^BannerlordFG v)' + $number + '( - Recovery guide)'; Count = 1 },
    @{ Path = 'README.md'; Pattern = '(version-)' + $number + '(-blue)'; Count = 1 },
    @{ Path = 'RECOVER_OPTISCALER.cmd'; Pattern = '(deployed v)' + $number + '(\.)'; Count = 1 },
    @{ Path = 'src/BannerlordFG/Properties/AssemblyInfo.cs'; Pattern = '(Assembly(?:File)?Version\(")' + $number + '(\.0"\))'; Count = 2 },
    @{ Path = 'src/BannerlordFG.Setup/Properties/AssemblyInfo.cs'; Pattern = '(Assembly(?:File)?Version\(")' + $number + '(\.0"\))'; Count = 2 },
    @{ Path = 'src/BannerlordFG.Setup/OptiInstaller.cs'; Pattern = '(BannerlordFG-setup/)' + $number + '(")'; Count = 2 }
)
$pending = @{}
foreach ($rule in $rules) {
    $path = Join-Path $root $rule.Path
    $before = [IO.File]::ReadAllText($path)
    $pattern = [regex]::new($rule.Pattern)
    if ($pattern.Matches($before).Count -ne $rule.Count) { throw "Version field count changed: $($rule.Path)" }
    $after = $pattern.Replace($before, [Text.RegularExpressions.MatchEvaluator]{
        param($match)
        $match.Groups[1].Value + $Version + $match.Groups[2].Value
    })
    if ($before -cne $after) { $pending[$path] = $after }
}
$expectedVersion = "$Version`n"
if ([IO.File]::ReadAllText($versionPath) -cne $expectedVersion) { $pending[$versionPath] = $expectedVersion }
if ($Check -and $pending.Count -ne 0) {
    foreach ($path in $pending.Keys) { Write-Host "Out of sync: $path" }
    throw 'Version fields are out of sync. Run build/Sync-Version.ps1 and commit the changes.'
}
if (!$Check) {
    foreach ($path in $pending.Keys) {
        [IO.File]::WriteAllText($path, $pending[$path], [Text.UTF8Encoding]::new($false))
        Write-Host "Updated: $path"
    }
}
Write-Host "Version verified: v$Version"
