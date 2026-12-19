// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.InteropServices;
using TaleWorlds.Engine.Options;

namespace BannerlordFG.Core
{
    // These items are attached ONLY to our visual-only OptionGroupVM, never to the
    // game's OptionCategory/OptionGroup provider. Bannerlord's enum-based save/reset
    // code must not receive our string identifiers.
    internal abstract class FgVisualOptionData : IOptionData
    {
        protected readonly FgController Controller;
        protected readonly Func<bool> Installed;
        protected readonly Action<string> Log;
        private readonly string _id;
        protected FgVisualOptionData(string id, FgController controller, Func<bool> installed, Action<string> log)
        { _id = id; Controller = controller; Installed = installed; Log = log; }
        public abstract float GetDefaultValue();
        public virtual void Commit() { }
        public abstract float GetValue(bool isApplied);
        public abstract void SetValue(float value);
        public object GetOptionType() => _id;
        public bool IsNative() => false;
        public bool IsAction() => false;
        public virtual ValueTuple<string, bool> GetIsDisabledAndReasonID() =>
            Installed() ? new ValueTuple<string, bool>(string.Empty, false) :
                new ValueTuple<string, bool>("Install the graphics component first.", true);
    }

    internal sealed class FgMultiplierData : FgVisualOptionData, ISelectionOptionData
    {
        internal int Maximum { get; }
        public FgMultiplierData(FgController controller, Func<bool> installed, Action<string> log, int maximum)
            : base("BannerlordFG.Multiplier", controller, installed, log) { Maximum = maximum; }
        public static bool IsArcAdapter() => false; // Kept for the legacy settings validation.
        public int GetSelectableOptionsLimit() => Maximum - 1;
        public IEnumerable<SelectionData> GetSelectableOptionNames() =>
            Enumerable.Range(2, GetSelectableOptionsLimit()).Select(value => new SelectionData(false, value + "x"));
        public override float GetDefaultValue() => 0f;
        public override float GetValue(bool isApplied) => Math.Min(Controller.ConfiguredMultiplier, Maximum) - 2;
        public override void SetValue(float value)
        {
            if (!Installed() || Maximum <= 2 || float.IsNaN(value) ||
                value < 0 || value > GetSelectableOptionsLimit() - 1 || value != (int)value) return;
            int multiplier = (int)value + 2;
            if (value == GetValue(false)) return;
            bool saved = Controller.TrySetMultiplier(multiplier, out string message);
            Log("Frame Generation multiplier " + (saved ? "saved" : "failed") + ": " + message);
            TaleWorlds.Library.InformationManager.DisplayMessage(
                new TaleWorlds.Library.InformationMessage("BannerlordFG: " + message));
            NativePerformancePatch.ScheduleSelectionRefresh();
        }
        public override ValueTuple<string, bool> GetIsDisabledAndReasonID()
        {
            if (!Installed()) return base.GetIsDisabledAndReasonID();
            if (!Controller.FgAssumedEnabled)
                return new ValueTuple<string, bool>("Turn on Frame Generation first.", true);
            return Maximum > 2 ? base.GetIsDisabledAndReasonID() :
                new ValueTuple<string, bool>("Only 2x is confirmed. Start XeFG and reopen Performance to detect higher multipliers.", true);
        }
    }

    // FSR 3.1 render quality, through the game's DLSS-labelled input that OptiScaler upscales with FSR 3.1.
    // Bannerlord's DLSS values (Native/ModuleData/global_strings.xml, str_options_type_DLSS_N):
    // 0 None, 1 Performance, 2 Balanced, 3 Quality, 4 Ultra Performance. Only 3, 2 and 1 are offered.
    internal sealed class FgFsrQualityData : FgVisualOptionData, ISelectionOptionData
    {
        private static readonly string[] Names = { "Quality", "Balanced", "Performance" };
        internal static readonly float[] NativeValues = { 3f, 2f, 1f };
        private const NativeOptions.NativeOptionsType Dlss = NativeOptions.NativeOptionsType.DLSS;

        public FgFsrQualityData(FgController controller, Func<bool> installed, Action<string> log)
            : base("BannerlordFG.FsrQuality", controller, installed, log) { }

        // The mapping above needs the game's five-entry DLSS list.
        internal static bool NativeListMatches()
        {
            try { return NativeOptions.GetIsDLSSAvailable() && NativeOptions.GetDLSSOptionCount() >= 4; }
            catch { return false; }
        }

        internal static int IndexOf(float native)
        {
            for (int i = 0; i < NativeValues.Length; i++)
                if (Math.Abs(NativeValues[i] - native) < 0.01f) return i;
            return native >= 3.5f ? 2 : 0; // Ultra Performance shows as Performance; None as Quality.
        }

        public int GetSelectableOptionsLimit() => Names.Length;
        public IEnumerable<SelectionData> GetSelectableOptionNames() =>
            Names.Select(name => new SelectionData(false, name)).ToArray();
        public override float GetDefaultValue() => 0f;
        public override float GetValue(bool isApplied)
        {
            try { return IndexOf(NativeOptions.GetConfig(Dlss)); }
            catch { return 0f; }
        }
        public override void SetValue(float value)
        {
            if (!Installed() || !Controller.NativeDlssManaged || !NativeListMatches() || float.IsNaN(value)) return;
            int index = (int)Math.Round(value);
            if (index < 0 || index >= Names.Length || index == (int)GetValue(false)) return;
            try
            {
                NativeOptions.SetConfig(Dlss, NativeValues[index]);
                NativeOptions.ApplyConfigChanges(false);
                Controller.Settings.LastCompatibleDlss = NativeValues[index];
                FgSettingsStore.Save(Controller.Settings);
                Log("FSR 3.1 quality set to " + Names[index] + ".");
            }
            catch (Exception ex) { Log("FSR 3.1 quality selection failed: " + ex); }
        }
        public override ValueTuple<string, bool> GetIsDisabledAndReasonID()
        {
            if (!Installed()) return base.GetIsDisabledAndReasonID();
            if (!Controller.NativeDlssManaged)
                return new ValueTuple<string, bool>("Turn on Frame Generation first.", true);
            if (!NativeListMatches())
                return new ValueTuple<string, bool>("The game's upscaling options are unavailable.", true);
            return base.GetIsDisabledAndReasonID();
        }
    }

    // Text of the version row: the running BannerlordFG assembly, so it can never drift from the build.
    internal static class FgVersion
    {
        internal static string Text
        {
            get
            {
                var v = typeof(FgVersion).Assembly.GetName().Version;
                return "v" + v.Major + "." + v.Minor + "." + v.Build;
            }
        }
    }

    // OptiScaler's sharpening pass after the upscaler. Off by default.
    internal sealed class FgSharpeningData : FgVisualOptionData, ISelectionOptionData
    {
        private static readonly string[] Names = { "Off", "Depth Aware (RCAS)", "Depth Aware (DAS)", "Neural (BaBa)" };
        public FgSharpeningData(FgController controller, Func<bool> installed, Action<string> log)
            : base("BannerlordFG.Sharpening", controller, installed, log) { }
        public int GetSelectableOptionsLimit() => Names.Length;
        public IEnumerable<SelectionData> GetSelectableOptionNames() =>
            Names.Select(name => new SelectionData(false, name)).ToArray();
        public override float GetDefaultValue() => 0f;
        public override float GetValue(bool isApplied) => Controller.Settings.SharpeningMode;
        public override void SetValue(float value)
        {
            if (!Installed() || float.IsNaN(value)) return;
            int mode = (int)Math.Round(value);
            if (mode < 0 || mode >= Names.Length || mode == Controller.Settings.SharpeningMode) return;
            bool saved = Controller.TrySetSharpening(mode, Controller.Settings.SharpnessStrength, out string message);
            Log("Sharpening " + Names[mode] + " " + (saved ? "saved" : "failed") + ": " + message);
            if (!saved)
                TaleWorlds.Library.InformationManager.DisplayMessage(
                    new TaleWorlds.Library.InformationMessage("BannerlordFG: " + message));
            NativePerformancePatch.ScheduleSelectionRefresh();
        }
    }

    // 0..100 slider under Sharpening, disabled while it is Off.
    internal sealed class FgSharpnessStrengthData : FgVisualOptionData, INumericOptionData
    {
        public FgSharpnessStrengthData(FgController controller, Func<bool> installed, Action<string> log)
            : base("BannerlordFG.SharpnessStrength", controller, installed, log) { }
        public float GetMinValue() => 0f;
        public float GetMaxValue() => 100f;
        public bool GetIsDiscrete() => true;
        public int GetDiscreteIncrementInterval() => 1;
        // One write when the slider is released, not one per step of a drag.
        public bool GetShouldUpdateContinuously() => false;
        public override float GetDefaultValue() => 50f;
        public override float GetValue(bool isApplied) => Controller.Settings.SharpnessStrength;
        public override void SetValue(float value)
        {
            if (!Installed() || Controller.Settings.SharpeningMode == 0 || float.IsNaN(value)) return;
            int strength = (int)Math.Round(Math.Max(0f, Math.Min(100f, value)));
            if (strength == Controller.Settings.SharpnessStrength) return;
            bool saved = Controller.TrySetSharpening(Controller.Settings.SharpeningMode, strength, out string message);
            Log("Sharpness " + strength + " " + (saved ? "saved" : "failed") + ": " + message);
            if (!saved)
                TaleWorlds.Library.InformationManager.DisplayMessage(
                    new TaleWorlds.Library.InformationMessage("BannerlordFG: " + message));
        }
        public override ValueTuple<string, bool> GetIsDisabledAndReasonID() =>
            Installed() && Controller.Settings.SharpeningMode == 0 ?
                new ValueTuple<string, bool>("Choose a sharpening method first.", true) :
                base.GetIsDisabledAndReasonID();
    }

    // Display adapter for Bannerlord's native DLSS input. The source selection
    // still uses native numeric IDs (0 = None), but the visual dropdown starts
    // at ID 1 while FG requires a temporal upscaler. Underlying vanilla data
    // remains in the provider and is never rewritten/reordered.
    internal sealed class FgUpscalingQualityData : FgVisualOptionData, ISelectionOptionData
    {
        private readonly ISelectionOptionData _native;
        private readonly NativeOptions.NativeOptionsType _type = NativeOptions.NativeOptionsType.DLSS;

        public FgUpscalingQualityData(ISelectionOptionData native, FgController controller,
            Func<bool> installed, Action<string> log)
            : base("BannerlordFG.QualityNoOff", controller, installed, log)
        {
            _native = native ?? throw new ArgumentNullException(nameof(native));
        }

        public int GetSelectableOptionsLimit() => Math.Max(0, _native.GetSelectableOptionsLimit() - 1);
        public IEnumerable<SelectionData> GetSelectableOptionNames() =>
            _native.GetSelectableOptionNames().Skip(1).ToArray();
        public override float GetDefaultValue() => GetValue(false);
        public override float GetValue(bool isApplied) =>
            Math.Max(0f, Math.Min(GetSelectableOptionsLimit() - 1f,
                NativeOptions.GetConfig(_type) - 1f));

        public override void SetValue(float value)
        {
            if (!Installed() || !Controller.NativeDlssManaged) return;
            int index = (int)Math.Round(value);
            int count = GetSelectableOptionsLimit();
            if (index < 0 || index >= count) return;
            float nativeIndex = index + 1f; // UI 0=Quality -> native 1; never native 0=None.
            try
            {
                NativeOptions.SetConfig(_type, nativeIndex);
                NativeOptions.ApplyConfigChanges(false);
                Controller.Settings.LastCompatibleDlss = nativeIndex;
                FgSettingsStore.Save(Controller.Settings);
            }
            catch (Exception ex) { Log("Native upscaler quality selection failed: " + ex); }
        }
    }

    // Match the native Off/On selector used by the FPS overlay.  The display
    // reflects the state requested by this mod, NOT confirmed OptiScaler
    // readback: upstream exposes no in-process status API to this module.
    internal sealed class FgEnabledData : FgVisualOptionData, ISelectionOptionData
    {
        private readonly Action _requestRestart;
        private readonly Action _refreshUpscalingLocks;
        public FgEnabledData(FgController controller, Func<bool> installed,
            Action requestRestart, Action refreshUpscalingLocks, Action<string> log)
            : base("BannerlordFG.Toggle", controller, installed, log)
        {
            _requestRestart = requestRestart;
            _refreshUpscalingLocks = refreshUpscalingLocks;
        }
        public int GetSelectableOptionsLimit() => 2;
        public IEnumerable<SelectionData> GetSelectableOptionNames() =>
            new[] { new SelectionData(false, "Off"), new SelectionData(false, "On") };
        public override float GetDefaultValue() => 1f;
        public override float GetValue(bool isApplied) => Controller.FgAssumedEnabled ? 1f : 0f;
        public override void SetValue(float value)
        {
            if (!Installed()) return;
            bool desired = value >= 0.5f;
            if (desired == Controller.FgAssumedEnabled) return; // VM refresh must never flip FG.
            bool canToggleLive = Controller.CanToggleLive;
            string message;
            bool success = canToggleLive ? Controller.TryToggleLive(out message) :
                (desired ? Controller.TryEnable(out message) : Controller.TryDisable(out message));
            Log("Frame Generation " + (success ? "requested" : "failed") + ": " + message);
            if (!success)
            {
                TaleWorlds.Library.InformationManager.DisplayMessage(
                    new TaleWorlds.Library.InformationMessage(
                        "BannerlordFG: cannot change FG. See BannerlordFG.log."));
            }
            else
            {
                _refreshUpscalingLocks?.Invoke();
                if (!canToggleLive) _requestRestart?.Invoke(); // Backend not ready at launch.
            }
            NativePerformancePatch.ScheduleSelectionRefresh();
        }
    }

    // This selector owns OptiScaler's post-FG overlay, NOT engine_config.txt.
    // Runtime shortcuts are internal implementation details; keyboard
    // injection is best effort because the project has no status/readback API.
    internal sealed class FgShowFpsData : FgVisualOptionData, ISelectionOptionData
    {
        public FgShowFpsData(FgController controller, Func<bool> installed, Action<string> log)
            : base("BannerlordFG.ShowFps", controller, installed, log) { }
        public int GetSelectableOptionsLimit() => 2;
        public IEnumerable<SelectionData> GetSelectableOptionNames() =>
            new[] { new SelectionData(false, "Off"), new SelectionData(false, "On") };
        public override float GetDefaultValue() => 1;
        public override float GetValue(bool isApplied) => Controller.OverlayAssumedEnabled ? 1 : 0;
        public override void SetValue(float value)
        {
            bool desired = value > 0.5f;
            string message;
            bool ok = Controller.TrySetFpsOverlay(desired, out message);
            Log("OptiScaler FPS overlay " + (ok ? "requested" : "failed") + ": " + message);
            if (!ok || (!Controller.OverlayAssumedEnabled && desired) ||
                (Controller.OverlayAssumedEnabled && !desired))
                TaleWorlds.Library.InformationManager.DisplayMessage(
                    new TaleWorlds.Library.InformationMessage(
                        "BannerlordFG: FPS change not applied live; see BannerlordFG.log."));
            NativePerformancePatch.ScheduleSelectionRefresh();
        }
        public override ValueTuple<string, bool> GetIsDisabledAndReasonID() =>
            Installed() ? new ValueTuple<string, bool>(string.Empty, false) :
                new ValueTuple<string, bool>("Install the graphics component first.", true);
    }

}
