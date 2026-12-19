// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace BannerlordFG.Core
{
    internal sealed class XeFgCapabilities
    {
        private static readonly Regex LoadLine = new Regex(
            @"^\[(?<time>\d{2}:\d{2}:\d{2}\.\d{6})\] \[W\] OptiScaler v.+ loaded$",
            RegexOptions.Compiled);
        private static readonly Regex LimitLine = new Regex(
            @"\[I\] XeFG_Dx12::(?:QueryMaxInterpolationCount|CreateSwapchain1?Internal) Max supported interpolations: (?<count>\d+)$",
            RegexOptions.Compiled);

        private readonly string _logPath;
        private readonly DateTime _processStarted;
        private DateTime _readAfterUtc;
        private string _header;
        private long _position;
        private int _maximum = 2;

        internal XeFgCapabilities(string logPath, DateTime processStarted)
        {
            _logPath = logPath;
            _processStarted = processStarted;
        }

        internal int ReadMaximum()
        {
            var now = DateTime.UtcNow;
            if (now < _readAfterUtc) return _maximum;
            _readAfterUtc = now.AddSeconds(1);
            try
            {
                using (var stream = new FileStream(_logPath, FileMode.Open, FileAccess.Read,
                    FileShare.ReadWrite | FileShare.Delete))
                using (var reader = new StreamReader(stream, Encoding.UTF8, true, 4096))
                {
                    string header = reader.ReadLine();
                    if (!IsCurrentSession(header, File.GetLastWriteTime(_logPath), _processStarted))
                        return Reset();

                    if (header != _header || _position > stream.Length)
                    {
                        Reset();
                        _header = header;
                    }
                    else
                    {
                        reader.DiscardBufferedData();
                        stream.Position = _position;
                    }

                    string line;
                    while ((line = reader.ReadLine()) != null)
                    {
                        if (line.IndexOf("] [W] OptiScaler v", StringComparison.Ordinal) >= 0 &&
                            LoadLine.IsMatch(line)) _maximum = 2;
                        if (line.IndexOf("Max supported interpolations:", StringComparison.Ordinal) < 0) continue;
                        var limit = LimitLine.Match(line);
                        if (limit.Success && int.TryParse(limit.Groups["count"].Value,
                            NumberStyles.None, CultureInfo.InvariantCulture, out int count))
                            _maximum = Math.Max(2, Math.Min(count, 5) + 1);
                    }
                    _position = stream.Position;
                    return _maximum;
                }
            }
            catch (IOException) { return Reset(); }
            catch (UnauthorizedAccessException) { return Reset(); }
        }

        private int Reset()
        {
            _header = null;
            _position = 0;
            _maximum = 2;
            return _maximum;
        }

        private static bool IsCurrentSession(string header, DateTime lastWrite, DateTime processStarted)
        {
            if (header == null || lastWrite < processStarted) return false;
            var load = LoadLine.Match(header);
            if (!load.Success || !TimeSpan.TryParseExact(load.Groups["time"].Value,
                @"hh\:mm\:ss\.ffffff", CultureInfo.InvariantCulture, out TimeSpan time))
                return false;
            var loaded = lastWrite.Date.Add(time);
            if (loaded > lastWrite.AddSeconds(1)) loaded = loaded.AddDays(-1);
            return loaded >= processStarted;
        }
    }
}
