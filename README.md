<div align="center">

<img src="assets/heading.png" alt="BannerlordFG" width="100%">

# BannerlordFG

**Frame Generation up to 6x for Mount & Blade II: Bannerlord, directly in the Performance menu.**

[![Version](https://img.shields.io/badge/version-1.2.0-blue)](https://github.com/luizbizzio/BannerlordFG/releases)
![Windows](https://img.shields.io/badge/platform-Windows-0078D4)
![DirectX 11](https://img.shields.io/badge/API-DirectX%2011-555555)
[![License: GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-green)](LICENSE)

[**Download on Nexus Mods**](https://www.nexusmods.com/mountandblade2bannerlord/mods/13629) · [**GitHub Releases**](https://github.com/luizbizzio/BannerlordFG/releases) · [Report a problem](https://github.com/luizbizzio/BannerlordFG/issues)

</div>

BannerlordFG adds **Intel XeFG Frame Generation** to Bannerlord through [OptiScaler](https://github.com/optiscaler/OptiScaler). It combines **FSR 3.1 upscaling** with **XeFG frame generation**. It starts at 2x (one generated frame between rendered frames), and you can raise the multiplier in game.

It uses the game's native options menu. No separate application is needed to manage installation or turn Frame Generation on and off.

## Installation

1. Download the compiled mod from [Nexus Mods](https://www.nexusmods.com/mountandblade2bannerlord/mods/13629).
2. Extract the **`BannerlordFG`** folder into `Mount & Blade II Bannerlord/Modules/`.
3. Enable **BannerlordFG** in the game launcher, then start Bannerlord.
4. Open **Options > Performance > Frame Generation** and select **OptiScaler > Install**.
5. Follow the on-screen instructions. After the files are downloaded and verified, the game closes so the installer can finish. **Wait for installation to complete, then start Bannerlord manually.**
6. Return to the same menu and set **Frame Generation > On**.

The first installation needs an internet connection and may require administrator permission. BannerlordFG downloads the official **OptiScaler `nightly-20261219`** package and verifies its SHA-256. It also downloads and verifies [MFG Unlocker v1.7.3](https://github.com/dashdogy/MFG-Unlocker/releases/tag/v1.7.3) and installs it as an OptiScaler ASI plugin. On NVIDIA and AMD GPUs, XeFG stops at 2x without it; MFG Unlocker raises the limit to 6x.

**One OptiScaler file comes with the mod.** The download includes `OptiScalerLive/OptiScaler.dll`, built from the same upstream commit plus [`patches/optiscaler`](patches/optiscaler). This patch lets the menu change the multiplier and sharpening while the game runs. The installer checks its SHA-256 and uses it in place of the official `OptiScaler.dll`. All other OptiScaler files come from the official package.

## In-game controls

<p align="center">
  <img src="assets/frame-generation.png" alt="Frame Generation options in Bannerlord's Performance menu" width="100%">
</p>

| Option | Action |
| --- | --- |
| **Frame Generation** | Turn Frame Generation on or off. |
| **Multiplier** | Choose 2x to 6x, up to the limit XeFG reports for your GPU. Disabled while Frame Generation is off. |
| **FSR 3.1** | Quality, Balanced or Performance: the render resolution FSR 3.1 upscales from. Applies immediately. |
| **Sharpening** | Off (default), Depth Aware (RCAS), Depth Aware (DAS) or Neural (BaBa). |
| **Sharpness** | Strength of the selected sharpening, from 0 to 100. Disabled while Sharpening is off. |
| **FPS Counter** | Show or hide OptiScaler's FPS counter. |
| **BannerlordFG Version** | Shows the installed mod version. Read only. |
| **OptiScaler** | Install or uninstall OptiScaler. |
| **Diagnostics** | Export a diagnostic ZIP and open its location in File Explorer. |

While Frame Generation is on, **FSR 3.1** replaces the game's Resolution Scaling settings, which are hidden: Resolution Scale stays at 100% and Dynamic Resolution off, so the FSR 3.1 preset alone sets the render resolution. They return the next time you open Options with Frame Generation off.

Multiplier and sharpening changes apply immediately while XeFG is running. Otherwise they are saved and apply the next time Bannerlord starts. Higher multipliers appear once XeFG has started; reopen Performance if you opened it earlier.

The menu shows the last requested state; a successful toggle does not prove that the graphics backend is generating frames. Some changes may require restarting the game.

> [!NOTE]
> Frame generation adds latency because it holds back one rendered frame. A higher base frame rate (FSR 3.1 Balanced or Performance) lowers it; the multiplier changes it much less. Use higher multipliers when the base frame rate is already steady.

### Sharpening comparison

The same frame with each Sharpening option, cropped to the face at 2x with no smoothing. Click an image for the full screenshot.

<table>
  <tr>
    <td align="center"><b>Off</b><br><a href="assets/sharpening-off.webp"><img src="assets/sharpening-off-face.png" alt="Sharpening off" width="100%"></a></td>
    <td align="center"><b>Depth Aware (RCAS)</b><br><a href="assets/sharpening-rcas.webp"><img src="assets/sharpening-rcas-face.png" alt="Sharpening Depth Aware RCAS" width="100%"></a></td>
  </tr>
  <tr>
    <td align="center"><b>Depth Aware (DAS)</b><br><a href="assets/sharpening-das.webp"><img src="assets/sharpening-das-face.png" alt="Sharpening Depth Aware DAS" width="100%"></a></td>
    <td align="center"><b>Neural (BaBa)</b><br><a href="assets/sharpening-baba.webp"><img src="assets/sharpening-baba-face.png" alt="Sharpening Neural BaBa" width="100%"></a></td>
  </tr>
</table>

## Compatibility

- **Windows, DirectX 11 and single-player.** Windows 11 is the main tested platform.
- **GPU support varies.** Results depend on the graphics card, driver and available upscaling features.
- **Other graphics mods:** the managed installer checks for occupied proxy DLL names. It prefers `winmm.dll` by default, can use `dxgi.dll` if that name is free, and does not overwrite unknown files.
- **RivaTuner Statistics Server (RTSS):** RTSS may prevent OptiScaler from loading or cause graphics crashes. If Frame Generation or the FPS overlay is not working, close RTSS completely and restart the game.

> [!NOTE]
> Frame Generation can make motion look smoother, but it does not double game simulation speed or input responsiveness. It uses GPU resources and can increase latency or cause visual artifacts.

### ReShade

On the original Bannerlord launcher, OptiScaler using `winmm.dll` was tested alongside ReShade 6.8.0 using either `dxgi.dll` or `d3d11.dll`. This is a tested configuration, not a guarantee of compatibility across game versions, drivers or other graphics mods. BannerlordFG does not automatically enable ReShade.

If another component needs the `dxgi.dll` filename, you can move **ReShade's own** `dxgi.dll` to `d3d11.dll` while the game is closed. First verify that `dxgi.dll` belongs to ReShade and that `d3d11.dll` does not already exist. Back up the original file and **never overwrite an unknown DLL**. BannerlordFG does not perform this workaround automatically. See [OptiScaler's compatibility guide](https://github.com/optiscaler/OptiScaler/wiki/Compatibility-with-other-mods-%28Reshade%2C-SpecialK%29) for other setups.

### BLSE compatibility

**BLSE is not fully supported by the automatic OptiScaler installation.** With BLSE 1.7.5, both `Bannerlord.BLSE.Launcher.exe` and `Bannerlord.BLSE.LauncherEx.exe` were observed loading the Windows system `WINMM.dll` instead of OptiScaler's local `winmm.dll`. In that case, installing OptiScaler through BannerlordFG does not make Frame Generation work.

**Community-tested configuration:** BannerlordFG v1.2.0 was reported working on the GOG version with BLSE, Novus Launcher and the TAOM modlist after closing RTSS. However, compatibility may vary between systems.

**Recommended:** use the **original Bannerlord launcher** with the managed OptiScaler installation.

**If you need BLSE**, you can try this advanced manual setup:

1. Close the game. Open Bannerlord through the original launcher and choose **OptiScaler > Uninstall** to remove the BannerlordFG-managed installation. Wait until removal is complete.
2. Make sure the game's `dxgi.dll` filename is available. If ReShade owns it, follow the [ReShade instructions](#reshade) above. Do not overwrite any existing DLL.
3. Follow [OptiScaler's official manual installation guide](https://github.com/optiscaler/OptiScaler/wiki/Manual-Installation), choosing the upstream `dxgi.dll` proxy where supported.
4. Start the game with BLSE and verify that OptiScaler loads and XeFG actually generates frames. If you use ReShade, check its overlay separately.

**This is an unverified workaround, not guaranteed BLSE support.** BannerlordFG cannot manage or uninstall OptiScaler files installed manually. If it does not work, remove only the files you can positively identify as belonging to that manual installation, following upstream guidance, and return to the original launcher.

> [!WARNING]
> **Never rename BannerlordFG-managed `winmm.dll` to `dxgi.dll`.** The installer records the proxy filename and hash for safe removal. Renaming it can break uninstall and recovery. Do not replace `dbghelp.dll` or Windows system DLLs to force loading.

## Diagnostics and troubleshooting

Select **Options > Performance > Frame Generation > Diagnostics > Export**. BannerlordFG creates a ZIP in `%LOCALAPPDATA%\BannerlordFG\Diagnostics` and opens File Explorer with the exported file selected.

The ZIP can include hardware details, game and mod information, graphics status (OptiScaler build, multiplier, sharpening, MFG Unlocker and live XeFG state) and available logs, including MFG Unlocker's. Current and historical warnings are separated. Logs are redacted during export, but **review the ZIP before sharing it publicly**.

| Problem | What to do |
| --- | --- |
| OptiScaler does not start with BLSE | Read [BLSE compatibility](#blse-compatibility). The local `winmm.dll` may not load. |
| Installation is blocked | Check whether another graphics mod owns `winmm.dll` or `dxgi.dll`. Do not overwrite it. |
| Frame Generation has no visible effect | Confirm OptiScaler is loaded, check a supported upscaling preset, and restart the game. |
| Frame Generation or FPS overlay is not working, or the game crashes | Close RivaTuner (RTSS) completely and restart the game. |
| ReShade overlay is missing | Check its DLL filename and the [ReShade section](#reshade). |
| Install or uninstall fails | Export diagnostics and check `%LOCALAPPDATA%\BannerlordFG\BannerlordFG.log`. |

OptiScaler logging is enabled at **Info** level for new managed installations. BannerlordFG does not delete or truncate an active OptiScaler log. Older logs may remain for troubleshooting.

## Uninstalling and updating

To remove the managed graphics component, open **Options > Performance > Frame Generation > OptiScaler > Uninstall** and follow the prompts. **Do this before deleting the BannerlordFG module folder.** Uninstall removes MFG Unlocker with OptiScaler, including the logs and settings it creates in the game folder (`RTXMFG-*.log`, `RTXMFG-Universal.json`, `RTXMFG-Universal.status.json`). `OptiScaler.log` stays for troubleshooting; you can delete it by hand with the game closed.

For an upgrade from an older managed installation, uninstall its OptiScaler component before replacing the module with a newer build. Updating the module alone does not automatically replace OptiScaler. An older OptiScaler still works with v1.2.0, but the multiplier and sharpening then apply only on the next launch. Uninstall and install again to get live changes.

If normal removal fails, close Bannerlord and follow [`RECOVERY_GUIDE.txt`](Module/BannerlordFG/RECOVERY_GUIDE.txt). The release package also includes `UNINSTALL_WINDOWS.ps1` for recovery. Do not delete proxy DLLs manually unless you have confirmed ownership.

## Building from source

The official ZIP is built on Windows by [GitHub Actions](https://github.com/luizbizzio/BannerlordFG/actions), using pinned Bannerlord reference assemblies and NuGet dependencies. The game is not required on the CI runner. Game reference DLLs are never included in the ZIP.

For a local build, install Visual Studio 2022 Build Tools / MSBuild with the **Desktop development with C++** workload, and the .NET Framework 4.7.2 targeting pack. First build the patched OptiScaler once (needs Git, takes several minutes; the result is cached in `deps/OptiScalerLive`):

- `powershell -ExecutionPolicy Bypass -File build\Build-OptiScaler.ps1`

Then, with Bannerlord installed at the configured Steam path:

- `BUILD_WINDOWS.cmd` compiles, packages and safely installs the mod. Close Bannerlord first.
- `BUILD_WINDOWS.cmd --package-only` compiles and packages without changing the game installation.
- `BUILD_WINDOWS.cmd --deploy-only "C:\path\BannerlordFG-vX.Y.Z.zip"` installs an existing ZIP without recompiling. Close Bannerlord first.

See [the release process](build/RELEASE.md) for version updates, CI builds, draft releases and artifact verification.

## Credits and license

BannerlordFG uses [OptiScaler](https://github.com/optiscaler/OptiScaler), [Intel XeFG](https://www.intel.com/), [AMD FidelityFX](https://gpuopen.com/fidelityfx-super-resolution/), [MFG Unlocker](https://github.com/dashdogy/MFG-Unlocker), [Harmony](https://github.com/pardeike/Harmony) and [SharpCompress](https://github.com/adamhathcock/sharpcompress).

Special thanks to [Shaddawen](https://www.nexusmods.com/profile/Shaddawen) for her help during development.

Original BannerlordFG code is licensed under **[GPL-3.0-only](LICENSE)**. Third-party licenses and notices are listed in [`THIRD_PARTY_NOTICES.txt`](THIRD_PARTY_NOTICES.txt). This project is not affiliated with TaleWorlds or the projects listed above.
