// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.IO;
using System.Runtime.InteropServices;

namespace BannerlordFG.Core
{
    /// <summary>
    /// In-process bridge to the BannerlordFG build of OptiScaler (patches/optiscaler). That build exports
    /// OptiScalerXeFGRequestInterpolationCount and OptiScalerXeFGGetState, so the XeFG multiplier changes
    /// on the next frame instead of the next launch. An official OptiScaler build has neither export:
    /// every call then reports unavailable and the caller keeps the next-launch INI path.
    /// </summary>
    internal sealed class OptiLiveControl
    {
        private const string RequestExport = "OptiScalerXeFGRequestInterpolationCount";
        private const string StateExport = "OptiScalerXeFGGetState";
        private const string SharpeningExport = "OptiScalerSetSharpening";
        private static readonly string[] ProxyNames = { "winmm.dll", "dxgi.dll" };

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int RequestFn(int interpolatedFrames);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int StateFn(out int configured, out int active, out int maximum);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int SharpeningFn(int shader, float strength);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern IntPtr GetModuleHandleW(string moduleName);
        [DllImport("kernel32.dll", CharSet = CharSet.Ansi, ExactSpelling = true, SetLastError = true)]
        private static extern IntPtr GetProcAddress(IntPtr module, string procName);

        private readonly string _gameBin;
        private RequestFn _request;
        private StateFn _state;
        private SharpeningFn _sharpening;
        private DateTime _retryAfterUtc;

        internal OptiLiveControl(string gameBin) { _gameBin = gameBin; }

        internal bool IsAvailable => Resolve();

        /// <summary>Multiplier (2x = 2) XeFG is set to, or 0 while unknown.</summary>
        internal int ConfiguredMultiplier => ReadState(out int configured, out _, out _) && configured > 0 ? configured + 1 : 0;

        /// <summary>Highest multiplier the running XeFG swapchain supports, or 0 while unknown.</summary>
        internal int MaximumMultiplier => ReadState(out _, out _, out int maximum) && maximum > 0 ? maximum + 1 : 0;

        // One line for diagnostics. Read-only: it never queues a request.
        internal string Describe()
        {
            if (!Resolve()) return "unavailable (official OptiScaler, or OptiScaler not loaded)";
            if (!ReadState(out int configured, out int active, out int maximum))
                return "available; waiting for XeFG" + (configured > 0 ? "; requested " + (configured + 1) + "x" : "");
            return "available; configured " + (configured + 1) + "x; active " +
                (active > 0 ? (active + 1) + "x" : "unknown") + "; maximum " + (maximum + 1) + "x" +
                (_sharpening == null ? "; sharpening export missing" : "");
        }

        internal bool TryRequestMultiplier(int multiplier)
        {
            if (multiplier < 2 || !Resolve()) return false;
            try { return _request(multiplier - 1) == 1; }
            catch (Exception) { Forget(); return false; }
        }

        // shader: -1 off, otherwise OptiScaler's SharpenShader value; strength 0.0..1.0.
        internal bool TryRequestSharpening(int shader, float strength)
        {
            if (!Resolve() || _sharpening == null) return false;
            try { return _sharpening(shader, strength) == 1; }
            catch (Exception) { Forget(); return false; }
        }

        private bool ReadState(out int configured, out int active, out int maximum)
        {
            configured = active = maximum = 0;
            if (!Resolve()) return false;
            try { return _state(out configured, out active, out maximum) == 1; }
            catch (Exception) { Forget(); return false; }
        }

        // OptiScaler is a proxy loaded at process start, but retry now and then rather than once,
        // so a slow start or a missing install never costs more than a cheap lookup per few seconds.
        private bool Resolve()
        {
            if (_request != null && _state != null) return true;
            var now = DateTime.UtcNow;
            if (now < _retryAfterUtc) return false;
            _retryAfterUtc = now.AddSeconds(5);
            foreach (string name in ProxyNames)
            {
                // A full path picks the game folder's proxy, never the system DLL of the same name.
                IntPtr module = GetModuleHandleW(Path.Combine(_gameBin, name));
                if (module == IntPtr.Zero) continue;
                IntPtr request = GetProcAddress(module, RequestExport);
                IntPtr state = GetProcAddress(module, StateExport);
                if (request == IntPtr.Zero || state == IntPtr.Zero) continue;
                _request = (RequestFn)Marshal.GetDelegateForFunctionPointer(request, typeof(RequestFn));
                _state = (StateFn)Marshal.GetDelegateForFunctionPointer(state, typeof(StateFn));
                IntPtr sharpening = GetProcAddress(module, SharpeningExport);
                _sharpening = sharpening == IntPtr.Zero ? null :
                    (SharpeningFn)Marshal.GetDelegateForFunctionPointer(sharpening, typeof(SharpeningFn));
                return true;
            }
            return false;
        }

        private void Forget()
        {
            _request = null;
            _state = null;
            _sharpening = null;
            _retryAfterUtc = DateTime.UtcNow.AddSeconds(5);
        }
    }
}
