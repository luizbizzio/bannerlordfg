BannerlordFG v1.2.0 - Player instructions
=======================================

INSTALL
1. Extract the BannerlordFG folder into Mount & Blade II Bannerlord\Modules.
2. Enable BannerlordFG in the Bannerlord launcher.
3. Start the game and open Options > Performance > Frame Generation.
4. Select OptiScaler > Install, confirm, and follow the on-screen prompts.
   The installer shows download progress, verification and extraction stages.
   BannerlordFG prepares and verifies both OptiScaler and MFG Unlocker before
   it closes the game.
   Once ready, it closes the game and finishes copying the files.
   It does not restart Bannerlord automatically. Wait for installation to
   finish, then open the game yourself through your normal launcher.
   Diagnostics are in %LOCALAPPDATA%\BannerlordFG\BannerlordFG.log.

USE
A compatible GPU supporting FSR or DLSS is required. A supported upscaling
backend must be available for Frame Generation to work.
- Frame Generation: On / Off.
- Multiplier: XeFG starts at 2x. Higher values (up to 6x) appear after XeFG
  reports its limit. Reopen Performance if you opened it before FG started.
  Disabled while Frame Generation is off.
- FSR 3.1: Quality, Balanced or Performance. Applies immediately.
  While FG is on it replaces the game's Resolution Scaling settings, which
  are hidden (Resolution Scale stays at 100%, Dynamic Resolution off).
- Sharpening: Off (default), Depth Aware (RCAS), Depth Aware (DAS) or
  Neural (BaBa).
- Sharpness: 0 to 100. Disabled while Sharpening is Off.
- Multiplier and sharpening apply immediately while XeFG runs; otherwise on
  the next launch.
- FPS Counter: On / Off (OptiScaler's post-FG overlay).
  The counter updates every 25 ms by default.
- BannerlordFG Version: the installed mod version (read only).
After initial setup, FG and FPS-counter changes can be requested live when
the graphics backend is ready. Some backend changes may require a relaunch.
The FG switch shows the last state requested by the mod, not proof that
OptiScaler is generating frames. Check the OptiScaler overlay to confirm.
The native Bannerlord FPS counter can require one relaunch to disappear
if it was enabled before installing the mod.

UPGRADE AN EXISTING INSTALLATION
Close the game. From this module folder, run in Windows PowerShell:

  powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\INSTALL_MFG_UNLOCKER.ps1"

Install and Repair already include MFG Unlocker. This script reinstalls an
existing verified BannerlordFG installation outside the game, with the
OptiScaler build from this module and MFGUnlocker.asi in OptiScaler\plugins.
XeFG starts at 2x.
On a fresh system with multiple GPU vendors, pass -Gpu NVIDIA, -Gpu AMD,
or -Gpu Intel to select the adapter vendor.
After launch, choose the multiplier in Options > Performance >
Frame Generation.

UNINSTALL
Preferred: Options > Performance > Frame Generation > OptiScaler > Uninstall.
Follow the on-screen prompts. In case recovery is needed, close the game
and run UNINSTALL_WINDOWS.ps1 with PowerShell before removing the
BannerlordFG folder. Read RECOVERY_GUIDE.txt for exact steps.
Uninstall also removes MFG Unlocker with its logs and settings (RTXMFG-*.log,
RTXMFG-Universal.json, RTXMFG-Universal.status.json). OptiScaler.log stays
for troubleshooting; delete it by hand with the game closed if you want.

NOTES
- Windows / DirectX 11 / single-player. This is an experimental release.
- Frame Generation increases displayed frames, not game simulation speed.
  Some hardware may show visual artifacts or additional latency.
- MFG Unlocker is what allows XeFG above 2x on NVIDIA and AMD GPUs.
- OptiScaler is downloaded from its official release, except OptiScaler.dll:
  this ZIP includes bin\Win64_Shipping_Client\OptiScalerLive\OptiScaler.dll,
  built from the same commit plus the patch in the BannerlordFG source
  (patches/optiscaler). It adds live multiplier and sharpening control.
- This build downloads official OptiScaler nightly-20261219 and checks SHA-256.
- BannerlordFG prefers winmm.dll to reduce DXGI conflicts (e.g. ReShade).
  If another mod already uses winmm.dll, BannerlordFG falls back to dxgi.dll
  when that name is free. Existing DLLs are never overwritten.
- If both dxgi.dll and winmm.dll are already occupied, installation stops.
- ReShade workaround (if the ReShade overlay does not open): close Bannerlord,
  verify dxgi.dll belongs to ReShade and that d3d11.dll is free, then rename
  only the ReShade dxgi.dll to d3d11.dll. An existing d3d11.dll no longer
  blocks setup simply because it exists; it is never modified or claimed.
  Other unsupported hooks and actual filename collisions still block; no DLLs
  are automatically renamed. Coexistence is not guaranteed on all setups.
  Once OptiScaler is installed, set LoadReshade=false under [Plugins] in
  OptiScaler.ini. This is a tested manual workaround, not a universal guarantee.
  ReShade menu hotkey F9: set KeyOverlay=120,0,0,0 in ReShade.ini.
- Existing complete managed installs must be safely uninstalled before upgrade.
- The installer extracts the official 7z with SharpCompress, without Windows tar.exe.
- Keep the extractor DLLs in the mod's bin folder when installing.
- Logs and recovery backups: %LOCALAPPDATA%\BannerlordFG

Source and license: https://github.com/luizbizzio/BannerlordFG
GPL-3.0-only
