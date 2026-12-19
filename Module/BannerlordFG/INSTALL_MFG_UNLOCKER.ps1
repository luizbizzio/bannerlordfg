# SPDX-License-Identifier: GPL-3.0-only
[CmdletBinding()]
param([ValidateSet('NVIDIA', 'AMD', 'Intel')][string]$Gpu)

$ErrorActionPreference = 'Stop'
$gameRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$bin = Join-Path $gameRoot 'bin\Win64_Shipping_Client'
$helper = Join-Path $PSScriptRoot 'bin\Win64_Shipping_Client\BannerlordFG.Helper.cmd'
$previousGpu = $env:BFG_MFG_GPU
try {
    $env:BFG_MFG_GPU = switch ($Gpu) {
        NVIDIA { 'NVIDIA' }
        AMD { 'AMD' }
        Intel { 'Intel' }
    }
    & $helper --install-mfg-closed-game --gamebin $bin
    if ($LASTEXITCODE -ne 0) {
        throw "MFG Unlocker installation failed (exit code $LASTEXITCODE). See $env:LOCALAPPDATA\BannerlordFG\BannerlordFG.log."
    }
}
finally {
    $env:BFG_MFG_GPU = $previousGpu
}
Write-Host 'MFG Unlocker installed. Start Bannerlord and choose the multiplier in Options > Performance > Frame Generation.'
