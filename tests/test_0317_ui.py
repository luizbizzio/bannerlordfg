from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def get(p): return (ROOT/p).read_text()
def test_sharpness_is_player_controlled_and_overridden():
 s=get('src/BannerlordFG/Core/OptiProfile.cs'); assert 't = PutSharpening(t, setting.SharpeningMode, setting.SharpnessStrength);' in s; assert '"OverrideSharpness", "true"' in s; assert '"OverrideSharpness", "false"' not in s
def test_multiplier_is_its_own_selection_row():
 s=get('src/BannerlordFG/Core/NativePerformancePatch.cs'); assert 'new TextObject("{=BFGFrameGeneration}Frame Generation")' in s; assert 'case NativeMenuRow.Multiplier:' in s; assert 'CreateMultiplierChoice(vm, _controller.MaximumMultiplier)' in s
def test_fps_description_is_not_hotkey():
 s=get('src/BannerlordFG/Core/NativePerformancePatch.cs'); assert 'Toggle live with Page Up' not in s
def test_uninstall_has_feedback():
 s=get('src/BannerlordFG/SubModule.cs'); x=s.split('private void BeginUninstall()',1)[1].split('private bool IsManagedGraphicsInstalled()',1)[0]; assert x.count('ShowInstallFeedback(')>=4; assert 'QuitGame()' in x
def test_upscaling_quality_available():
 s=get('src/BannerlordFG/Core/NativePerformancePatch.cs'); assert 'if (__1 <= 0f)' in s; assert 'LastCompatibleDlss = __1' in s
