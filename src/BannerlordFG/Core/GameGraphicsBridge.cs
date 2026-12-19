// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.Linq;
using System.Collections.Generic;
using TaleWorlds.Engine.Options;

namespace BannerlordFG.Core
{
    /// <summary>Small, typed bridge to the engine. Deliberately does not guess which integer is DLSS Quality.</summary>
    public sealed class GameGraphicsBridge
    {
        private const NativeOptions.NativeOptionsType Dlss = NativeOptions.NativeOptionsType.DLSS;
        private const NativeOptions.NativeOptionsType Limit = NativeOptions.NativeOptionsType.FrameLimiter;
        public float CurrentDlss => NativeOptions.GetConfig(Dlss);
        public float CurrentFrameLimiter => NativeOptions.GetConfig(Limit);

        public bool ApplyEnabled(FgSettings s, out string warning, bool preferQualityOnFirstInstall = false)
        {
            warning = null;
            if (!NativeOptions.GetIsDLSSAvailable())
            { warning = "DLSS input is unavailable. Check the OptiScaler install/GPU spoofing."; return false; }
            if (!s.SavedGameDlss.HasValue) s.SavedGameDlss = CurrentDlss;
            float dlss = CurrentDlss;
            if (!preferQualityOnFirstInstall && dlss > 0)
                s.LastCompatibleDlss = dlss; // Keep a preset already chosen by the player.
            else if (!preferQualityOnFirstInstall && s.LastCompatibleDlss.HasValue)
                dlss = s.LastCompatibleDlss.Value; // Normal live toggles preserve the previous choice.
            else
            {
                // A new OptiScaler installation must ignore stale preferences from
                // older versions (which may have saved the Performance index).
                // Resolve Quality against the running game's option table.
                if (!TryFindQualityPreset(out dlss))
                {
                    warning = "DLSS was Off, but no usable Quality preset could be resolved. " +
                        "Select the highest-quality DLSS preset once before enabling FG.";
                    return false;
                }
                s.LastCompatibleDlss = dlss;
            }
            if (dlss >= 3.5f && FgFsrQualityData.NativeListMatches())
                dlss = 1f; // Ultra Performance is not offered with FG; use Performance.
            NativeOptions.SetConfig(Dlss, dlss);
            ForceFullResolution(s);
            NativeOptions.ApplyConfigChanges(false);
            // Render pipeline/upscaler changes may require restart; do not claim live FG state.
            return true;
        }

        // The FSR 3.1 row sets the render resolution while FG is on, and the menu hides the game's own scaling
        // rows. A scale below 100% or dynamic resolution left from before would still lower it unseen.
        private static float FullResolutionScale()
        {
            var scale = new NativeNumericOptionData(NativeOptions.NativeOptionsType.ResolutionScale);
            return Math.Max(scale.GetMinValue(), Math.Min(scale.GetMaxValue(), 100f));
        }

        // The first change saves the player's value for RestoreOriginal.
        // Returns true when a value changed; the caller applies the change.
        private static bool ForceFullResolution(FgSettings s)
        {
            bool changed = false;
            try
            {
                float full = FullResolutionScale();
                float current = NativeOptions.GetConfig(NativeOptions.NativeOptionsType.ResolutionScale);
                if (Math.Abs(current - full) > 0.01f)
                {
                    if (!s.SavedResolutionScale.HasValue) s.SavedResolutionScale = current;
                    NativeOptions.SetConfig(NativeOptions.NativeOptionsType.ResolutionScale, full);
                    changed = true;
                }
                float dynamic = NativeOptions.GetConfig(NativeOptions.NativeOptionsType.DynamicResolution);
                if (dynamic > 0.01f)
                {
                    if (!s.SavedDynamicResolution.HasValue) s.SavedDynamicResolution = dynamic;
                    NativeOptions.SetConfig(NativeOptions.NativeOptionsType.DynamicResolution, 0f);
                    changed = true;
                }
            }
            catch { /* Unknown option ABI: leave the game's values as they are. */ }
            return changed;
        }
        private static bool TryFindQualityPreset(out float index)
        {
            index = 0f;
            try
            {
                // Native selection IDs are not stable across game releases.
                // Prefer the named Quality preset; if localization hides that
                // English label, use the last valid choice only when it is not
                // Off, Performance or DLAA (which is not temporal upscaling).
                var items = NativeOptions.GraphicsOptions.Cast<IOptionData>()
                    .Concat(NativeOptions.VideoOptions.Cast<IOptionData>());
                foreach (var option in items)
                {
                    if (!(option.GetOptionType() is NativeOptions.NativeOptionsType type) || type != Dlss)
                        continue;
                    var selection = option as ISelectionOptionData;
                    if (selection == null) continue;
                    var labels = selection.GetSelectableOptionNames().ToList();
                    // Skip index zero (None). Deliberately do not use an old
                    // LastCompatibleDlss value for the first-install path.
                    int normalQuality = -1;
                    for (int i = labels.Count - 1; i >= 1; --i)
                    {
                        string label = labels[i].Data ?? string.Empty;
                        if (label.IndexOf("Quality", StringComparison.OrdinalIgnoreCase) < 0) continue;
                        // Ultra Quality is higher than Quality when available.
                        // Do not mistake Ultra Performance or DLAA for an upscaler.
                        if (label.IndexOf("Ultra", StringComparison.OrdinalIgnoreCase) >= 0)
                        { index = i; return true; }
                        if (normalQuality < 0) normalQuality = i;
                    }
                    if (normalQuality >= 1) { index = normalQuality; return true; }
                    // Some translations do not expose an English Quality label.
                    // In the supported Bannerlord menu the final positive item
                    // is highest quality; reject obvious unsafe mismatches.
                    if (labels.Count > 1)
                    {
                        string last = labels[labels.Count - 1].Data ?? string.Empty;
                        if (last.IndexOf("Performance", StringComparison.OrdinalIgnoreCase) < 0 &&
                            last.IndexOf("Off", StringComparison.OrdinalIgnoreCase) < 0 &&
                            last.IndexOf("None", StringComparison.OrdinalIgnoreCase) < 0 &&
                            last.IndexOf("DLAA", StringComparison.OrdinalIgnoreCase) < 0)
                        { index = labels.Count - 1; return true; }
                    }
                }
            }
            catch { /* Unknown game option ABI: fail safely rather than guess an enum. */ }
            return false;
        }

        public void Enforce(FgSettings s)
        {
            // Caller checks the backend's ACTUAL launch-time state. The
            // preference may already be disabled pending a restart.
            bool apply = false;
            if (CurrentDlss >= 3.5f && FgFsrQualityData.NativeListMatches())
            {
                NativeOptions.SetConfig(Dlss, 1f); // Ultra Performance is not offered with FG.
                apply = true;
            }
            if (CurrentDlss > 0) s.LastCompatibleDlss = CurrentDlss;
            else if (s.LastCompatibleDlss.HasValue)
            {
                NativeOptions.SetConfig(Dlss, s.LastCompatibleDlss.Value);
                apply = true;
            }
            if (ForceFullResolution(s)) apply = true;
            if (apply) NativeOptions.ApplyConfigChanges(false);
        }
        // One-time repair for v0.3.0, which incorrectly forced the vanilla
        // frame limiter to 60. A player who changed it afterwards is left alone.
        // New releases NEVER modify the native limiter during FG operation.
        public bool RepairOldFrameCap(FgSettings s)
        {
            if (s.ExplicitBaseLimit || !s.SavedGameFps.HasValue) return false;
            float current = CurrentFrameLimiter;
            if (Math.Abs(current - s.BaseFps) < 0.1f &&
                Math.Abs(current - s.SavedGameFps.Value) > 0.1f)
            {
                NativeOptions.SetConfig(Limit, s.SavedGameFps.Value);
                NativeOptions.ApplyConfigChanges(false);
            }
            s.SavedGameFps = null;
            return true;
        }

        // The user's original native limiter is saved only after they deliberately
        // choose a finite Base FPS in the v0.3.10 slider. At 70/Unlimited we don't
        // touch the native limiter, regardless of an old persisted BaseFps=60.
        public void ApplyExplicitBaseLimit(FgSettings s, int fps)
        {
            if (fps < 15 || fps > 360 || fps % 5 != 0)
                throw new ArgumentOutOfRangeException(nameof(fps));
            if (!s.SavedGameFps.HasValue) s.SavedGameFps = CurrentFrameLimiter;
            NativeOptions.SetConfig(Limit, fps);
            NativeOptions.ApplyConfigChanges(false);
        }
        public void RestoreOriginal(FgSettings s)
        {
            bool changes = false;
            if (s.SavedGameDlss.HasValue)
            {
                NativeOptions.SetConfig(Dlss, s.SavedGameDlss.Value);
                changes = true;
            }
            if (s.SavedGameFps.HasValue)
            {
                NativeOptions.SetConfig(Limit, s.SavedGameFps.Value);
                changes = true;
            }
            try
            {
                // Only undo what FG set: a value the player changed after turning FG off stays.
                if (s.SavedResolutionScale.HasValue && Math.Abs(
                    NativeOptions.GetConfig(NativeOptions.NativeOptionsType.ResolutionScale) - FullResolutionScale()) < 0.01f)
                {
                    NativeOptions.SetConfig(NativeOptions.NativeOptionsType.ResolutionScale, s.SavedResolutionScale.Value);
                    changes = true;
                }
                if (s.SavedDynamicResolution.HasValue &&
                    NativeOptions.GetConfig(NativeOptions.NativeOptionsType.DynamicResolution) <= 0.01f)
                {
                    NativeOptions.SetConfig(NativeOptions.NativeOptionsType.DynamicResolution, s.SavedDynamicResolution.Value);
                    changes = true;
                }
            }
            catch { /* Unknown option ABI: keep 100% and fixed resolution. */ }
            if (changes) NativeOptions.ApplyConfigChanges(false);
            s.SavedGameDlss = null; s.SavedGameFps = null;
            s.SavedResolutionScale = null; s.SavedDynamicResolution = null;
        }
        public void RestoreExplicitBaseLimit(FgSettings s)
        {
            if (!s.SavedGameFps.HasValue) return;
            NativeOptions.SetConfig(Limit, s.SavedGameFps.Value);
            NativeOptions.ApplyConfigChanges(false);
            s.SavedGameFps = null;
        }
    }
}
