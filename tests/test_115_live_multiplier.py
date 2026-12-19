"""Contracts for the live XeFG multiplier: OptiScaler patch, its build and the in-process bridge.

Static checks only. The patched OptiScaler build and in-game behaviour are verified on Windows.
"""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
PINS = json.loads((ROOT / "build/dependencies.json").read_text(encoding="utf-8"))["optiscalerLive"]
PATCH = (ROOT / PINS["patch"]).read_text(encoding="utf-8")
OPTI = (ROOT / "src/BannerlordFG.Setup/OptiInstaller.cs").read_text(encoding="utf-8")
BRIDGE = (ROOT / "src/BannerlordFG/Core/OptiLiveControl.cs").read_text(encoding="utf-8")
CONTROLLER = (ROOT / "src/BannerlordFG/Core/FgController.cs").read_text(encoding="utf-8")
SETUP_PROJECT = (ROOT / "src/BannerlordFG.Setup/BannerlordFG.Setup.csproj").read_text(encoding="utf-8")
BUILD_CMD = (ROOT / "BUILD_WINDOWS.cmd").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")


def test_patch_source_matches_the_installed_nightly():
    tag = re.search(r'internal const string Tag = "([^"]+)"', OPTI).group(1)
    asset = re.search(r'internal const string AssetName = "([^"]+)"', OPTI).group(1)
    commit = re.search(r'PatchedOptiScalerCommit = "([0-9a-f]{40})"', OPTI).group(1)
    assert PINS["nightly"] == tag
    assert PINS["commit"] == commit
    assert asset.endswith("_" + commit[:8] + ".7z")


def test_patch_is_lf_and_only_touches_xefg_and_upscaler_entries():
    raw = (ROOT / PINS["patch"]).read_bytes()
    assert b"\r" not in raw
    files = re.findall(r"^diff --git a/(\S+)", PATCH, re.M)
    assert files == ["OptiScaler/framegen/xefg/XeFG_Dx12.cpp", "OptiScaler/upscalers/IFeature.cpp",
                     "OptiScaler/upscalers/IFeature_Dx11.cpp", "OptiScaler/upscalers/IFeature_Dx11wDx12.cpp",
                     "OptiScaler/upscalers/IFeature_Dx12.cpp", "OptiScaler/upscalers/IFeature_Vk.cpp"]
    # Every upscaler Evaluate applies a pending sharpening request first.
    assert PATCH.count("+    ApplyLiveSharpeningRequest();") == 4


def test_sharpening_export_matches_the_bridge_and_menu():
    assert 'extern "C" __declspec(dllexport) int OptiScalerSetSharpening(int shader, float strength)' in PATCH
    assert '"OptiScalerSetSharpening"' in BRIDGE
    menu = (ROOT / "src/BannerlordFG/Core/FgMenuOptions.cs").read_text(encoding="utf-8")
    profile = (ROOT / "src/BannerlordFG/Core/OptiProfile.cs").read_text(encoding="utf-8")
    # Menu modes 1..3 are OptiScaler's SharpenShader DepthAware, DepthAwareDAS, BabaNeural and its INI codes.
    assert '{ "Off", "Depth Aware (RCAS)", "Depth Aware (DAS)", "Neural (BaBa)" }' in menu
    assert 'SharpeningShaders = { null, "da", "das", "baba" }' in profile
    # The slider is disabled while Sharpening is Off; the multiplier while Frame Generation is off.
    assert '"Choose a sharpening method first."' in menu
    assert '"Turn on Frame Generation first."' in menu
    layout = (ROOT / "src/BannerlordFG/Core/NativeMenuLayout.cs").read_text(encoding="utf-8")
    assert layout.index("NativeMenuRow.Multiplier);") < layout.index("NativeMenuRow.Sharpening);") < \
        layout.index("NativeMenuRow.SharpnessStrength);")


def test_exports_match_the_bridge():
    for name in ("OptiScalerXeFGRequestInterpolationCount", "OptiScalerXeFGGetState"):
        assert f'extern "C" __declspec(dllexport) int {name}(' in PATCH
        assert f'"{name}"' in BRIDGE
    # The request is applied on the FG path, through the same setting as the overlay slider.
    assert "liveRequestedCount.exchange(0)" in PATCH
    assert "Config::Instance()->FGXeFGInterpolationCount = count;" in PATCH


def test_bridge_only_resolves_the_game_folder_proxy():
    assert "GetModuleHandleW(Path.Combine(_gameBin, name))" in BRIDGE
    assert re.search(r'ProxyNames = \{ "winmm\.dll", "dxgi\.dll" \}', BRIDGE)


def test_controller_applies_live_and_keeps_ini_fallback():
    assert "_liveControl.TryRequestMultiplier(value)" in CONTROLLER
    assert "OptiProfile.WriteXeFgMultiplier" in CONTROLLER
    assert '"XeFG multiplier saved for the next launch."' in CONTROLLER


def test_installer_accepts_only_the_compiled_hash():
    assert "UsePatchedOptiScaler(pkg, log);" in OPTI
    assert "PatchedOptiScaler.Sha256" in OPTI
    assert '<GetFileHash Files="$(PatchedOptiScalerDll)" Algorithm="SHA256">' in SETUP_PROJECT
    assert r"deps\OptiScalerLive\OptiScaler.dll" in SETUP_PROJECT


def test_package_and_ci_build_the_patched_dll():
    assert r"OptiScalerLive\OptiScaler.dll" in BUILD_CMD
    assert "powershell" not in BUILD_CMD.lower()
    build = WORKFLOW.index("./build/Build-OptiScaler.ps1")
    package = WORKFLOW.index("BUILD_WINDOWS.cmd --package-only")
    assert build < package


def test_sharpness_slider_never_reaches_the_native_value_text_cast():
    ui = (ROOT / "src/BannerlordFG/Core/NativePerformancePatch.cs").read_text(encoding="utf-8")
    # Vanilla GetValueAsString unboxes every non-native ID as ManagedOptionsType and crashes on our string IDs.
    assert 'AccessTools.Method(numericVm, "GetValueAsString", Type.EmptyTypes)' in ui
    assert "nameof(NumericValueTextPrefix)" in ui
    assert "if (!_numericTextPatched) break;" in ui


def test_version_row_sits_above_optiscaler_and_is_read_only():
    layout = (ROOT / "src/BannerlordFG/Core/NativeMenuLayout.cs").read_text(encoding="utf-8")
    assert layout.index("rows.Add(NativeMenuRow.Version);") < layout.index("rows.Add(installed ? NativeMenuRow.Uninstall")
    menu = (ROOT / "src/BannerlordFG/Core/FgMenuOptions.cs").read_text(encoding="utf-8")
    assert "internal static class FgVersion" in menu
    ui = (ROOT / "src/BannerlordFG/Core/NativePerformancePatch.cs").read_text(encoding="utf-8")
    # An enabled action button with an empty callback, so the caption is not greyed out.
    assert 'CreateAction(vm, IdVersion, () => { },' in ui
    assert '"{=BFGVersion}BannerlordFG Version", FgVersion.Text,' in ui


def test_diagnostics_report_build_multiplier_sharpening_and_live_state():
    bundle = (ROOT / "src/BannerlordFG/Diagnostics/DiagnosticsBundle.cs").read_text(encoding="utf-8")
    for key in ("optiScalerBuild", "xefgMultiplierConfigured", "sharpeningConfigured",
                "asiPluginsEnabled", "mfgUnlockerInstalled", "liveControls"):
        assert f'GraphicsStatus["{key}"]' in bundle
    controller = (ROOT / "src/BannerlordFG/Core/FgController.cs").read_text(encoding="utf-8")
    assert "SetLiveControlsProbe(_liveControl.Describe)" in controller


def test_mfg_unlocker_is_credited_and_its_logs_are_exported():
    for notices in ("THIRD_PARTY_NOTICES.txt", "Module/BannerlordFG/THIRD_PARTY_NOTICES.txt"):
        text = (ROOT / notices).read_text(encoding="utf-8")
        assert "MFG Unlocker v1.7.3" in text and "MIT License" in text and "Intel" in text
    export = (ROOT / "src/BannerlordFG/Diagnostics/DiagnosticsExportService.cs").read_text(encoding="utf-8")
    assert 'Directory.GetFiles(gameBin, "RTXMFG-*")' in export and '"logs/MFGUnlocker/"' in export


def test_uninstall_removes_mfg_unlocker_output_only_when_it_owned_the_plugin():
    src = (ROOT / "src/BannerlordFG.Setup/OptiInstaller.cs").read_text(encoding="utf-8")
    assert r'@"^RTXMFG-(Universal(\.status)?\.json|[A-Za-z0-9_.-]+\.log)$"' in src
    tail = src[src.index('log("Verified uninstall complete: removed "'):]
    assert tail.index("RemoveMfgUnlockerRuntimeFiles(gameBin, log)") < tail.index("catch (Exception ex)")
    assert "item.Relative.Equals(MfgUnlockerPath" in tail[:600]


def test_mfg_unlocker_failure_never_blocks_a_normal_install():
    src = (ROOT / "src/BannerlordFG.Setup/OptiInstaller.cs").read_text(encoding="utf-8")
    prepare = src[src.index('progress("plugin", -1, 0, 0);'):]
    assert prepare.index("try { await PrepareMfgUnlockerAsync(pkg, log); }") < prepare.index("pkg.Verify();")
    assert "DiscardMfgUnlocker(pkg);" in prepare[:800]
    manual = (ROOT / "src/BannerlordFG.Setup/AutoFirstRun.cs").read_text(encoding="utf-8")
    body = manual[manual.index("RunManualMfgInstall"):]
    assert body.index("if (!package.IncludesMfgUnlocker)") < body.index("OptiInstaller.Uninstall(gameBin, Log)")


def test_deploy_verifies_patched_optiscaler_and_profile_keeps_fsr31():
    cmd = (ROOT / "BUILD_WINDOWS.cmd").read_text(encoding="utf-8")
    assert 'Deployed patched OptiScaler differs from package' in cmd
    profile = (ROOT / "src/BannerlordFG/Core/OptiProfile.cs").read_text(encoding="utf-8")
    body = profile[profile.index("public static string PatchText"):]
    assert body.index('t = Put(t, "Upscalers", "Dx11Upscaler", "fsr31");') < body.index("PutSharpening(")


def test_optiscaler_overlay_key_is_never_assigned():
    for path in ("src/BannerlordFG/Core/OptiProfile.cs", "src/BannerlordFG.Setup/OptiInstaller.cs"):
        assert "0x2D" not in (ROOT / path).read_text(encoding="utf-8")


def test_fsr31_quality_replaces_native_scaling_while_fg_is_managed():
    layout = (ROOT / "src/BannerlordFG/Core/NativeMenuLayout.cs").read_text(encoding="utf-8")
    assert (layout.index("rows.Add(NativeMenuRow.Multiplier);") < layout.index("rows.Add(NativeMenuRow.UpscalingQuality);")
            < layout.index("rows.Add(NativeMenuRow.Sharpening);"))
    menu = (ROOT / "src/BannerlordFG/Core/FgMenuOptions.cs").read_text(encoding="utf-8")
    # Bannerlord's str_options_type_DLSS_N: 1 Performance, 2 Balanced, 3 Quality, 4 Ultra Performance.
    assert 'Names = { "Quality", "Balanced", "Performance" }' in menu
    assert "NativeValues = { 3f, 2f, 1f }" in menu
    ui = (ROOT / "src/BannerlordFG/Core/NativePerformancePatch.cs").read_text(encoding="utf-8")
    assert "if (scaling >= 0 && p.ManagesScaling()) p.HideScalingRows(groups, scaling);" in ui
    for kind in ("DLSS", "ResolutionScale", "DynamicResolution", "DynamicResolutionTarget"):
        assert "NativeOptions.NativeOptionsType." + kind in ui[ui.index("HiddenScalingTypes"):ui.index("private bool ManagesScaling")]
    bridge = (ROOT / "src/BannerlordFG/Core/GameGraphicsBridge.cs").read_text(encoding="utf-8")
    assert bridge.count("ForceFullResolution(s)") == 2  # enable and periodic enforce
    assert "private static bool ForceFullResolution(FgSettings s)" in bridge
    restore = bridge[bridge.index("public void RestoreOriginal"):]
    assert "s.SavedResolutionScale.Value" in restore and "s.SavedDynamicResolution.Value" in restore
    settings = (ROOT / "src/BannerlordFG/Core/FgSettings.cs").read_text(encoding="utf-8")
    assert '"originalResolutionScale"' in settings and '"originalDynamicResolution"' in settings
    assert "Math.Max(scale.GetMinValue(), Math.Min(scale.GetMaxValue(), 100f))" in bridge
    assert "- FullResolutionScale()) < 0.01f" in bridge  # a later player choice is kept


def test_release_never_opens_the_overlay_and_never_checks_for_updates():
    profile = (ROOT / "src/BannerlordFG/Core/OptiProfile.cs").read_text(encoding="utf-8")
    installer = (ROOT / "src/BannerlordFG.Setup/OptiInstaller.cs").read_text(encoding="utf-8")
    for text in (profile, installer):
        # Every *ShortcutKey/*Hotkey goes to -1; only F23 (FG) and F24 (FPS) are set again, for internal use.
        assert '"ShortcutKey", "FGShortcutKey", "FpsShortcutKey", "FpsCycleShortcutKey"' in text
        for key in ("0x2D", "0x2E", "0x24", "0x23"):  # Insert, Delete, Home, End
            assert key not in text
        assert '"Hotfix", "CheckForUpdate", "false"' in text
    assert profile.count("SetOrAppendMenuKey(result, ") == 3  # the -1 loop, F23, F24
