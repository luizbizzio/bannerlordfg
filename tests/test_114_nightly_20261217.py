"""Contracts for the OptiScaler nightly-20261217 pin (upstream commit ce7aba6e).

Static checks only. Real install/uninstall and in-game behaviour are verified
separately on Windows (see benchmark/REPORT.md).
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OPTI = (ROOT / "src/BannerlordFG.Setup/OptiInstaller.cs").read_text(encoding="utf-8")
PROFILE = (ROOT / "src/BannerlordFG/Core/OptiProfile.cs").read_text(encoding="utf-8")
NOTICE = "!! EXTRACT ALL FILES TO GAME FOLDER !!"


def constants():
    return dict(re.findall(r'(?:internal|private) const string (\w+) = "([^"]+)";', OPTI))


def block(start, end):
    return OPTI.split(start, 1)[1].split(end, 1)[0]


def test_20261217_pin_is_explicit_and_sha_verified():
    c = constants()
    assert c["Tag"] == "nightly-20261217"
    assert c["AssetName"] == "OptiScaler_v10.0.0-pre1_20261217_ce7aba6e.7z"
    assert c["PinnedSha256"] == "05fbbbf55aa8dc65725246da984630ff318c25083fb79634090add4b899975df"
    assert "pkg.Sha256.Equals(PinnedSha256" in OPTI
    assert 'Str(release, "tag_name") != Tag' in OPTI
    assert "url.StartsWith(AssetUrlPrefix, StringComparison.Ordinal)" in OPTI


def test_previous_pins_remain_recoverable_but_are_never_downloaded():
    c = constants()
    matcher = block("private static bool IsKnownManagedArchive(", "internal const string ReleasePage")
    for prefix, tag, sha in (
            ("V113", "nightly-20261116", "6cd5704b47ff883666df7fec80ce55d113ecc1097a1db5caa3a1058bc007c2d0"),):
        assert c[f"{prefix}Tag"] == tag
        assert c[f"{prefix}PinnedSha256"] == sha
        assert f"string.Equals(tag, {prefix}Tag, StringComparison.Ordinal)" in matcher
        assert f"string.Equals(digest, {prefix}PinnedSha256" in matcher
    # Only the current pin is ever used to build download URLs.
    assert '"https://api.github.com/repos/optiscaler/OptiScaler-nightly/releases/tags/" + Tag' in OPTI
    assert "V113Tag +" not in OPTI


def test_upstream_extract_notice_is_not_installed():
    assert f'UpstreamExtractNotice = "{NOTICE}"' in OPTI
    policy = block("internal static bool IsRuntimePayloadFile(", "private static string[] RuntimePayloadFiles(")
    assert "!file.Equals(UpstreamExtractNotice, StringComparison.Ordinal)" in policy
    assert 'rel.StartsWith("Licenses/"' in policy


def test_extract_notice_is_not_an_owned_path():
    valid = block("private static bool ValidOwnedPath(", "private static string SafeManagedPath(")
    assert "UpstreamExtractNotice" not in valid
    assert 'return parts[0].Equals("OptiScaler", StringComparison.OrdinalIgnoreCase);' in valid


def test_fsr31_xefg_2x_contract_unchanged():
    for line in ('PatchIni(text, "Upscalers", "Dx11Upscaler", "fsr31")',
                 'PatchIni(text, "FrameGen", "FGOutput", "XeFG")',
                 'PatchIni(text, "XeFG", "InterpolationCount", "1")'):
        assert line in OPTI
    assert 'Put(t, "FrameGen", "FGOutput", "XeFG")' in PROFILE
    assert 'Put(t, "Upscalers", "Dx11Upscaler", "fsr31")' in PROFILE


def test_vendor_specific_spoofing_unchanged():
    assert 'if (vendor != "NVIDIA" && vendor != "AMD" && vendor != "Intel")' in OPTI
    assert 'PatchIni(pre, "Spoofing", "Dxgi", "true")' in OPTI


EXTRACTOR = (ROOT / "src/BannerlordFG.Setup/SafeSevenZipExtractor.cs").read_text(encoding="utf-8")


def test_only_zero_byte_entries_bypass_sharpcompress_encryption_flag():
    # SharpCompress flags the data-less notice entry as encrypted; that must not
    # weaken rejection of any entry that actually carries bytes.
    empty = EXTRACTOR.split("private static bool IsEmptyFile(", 1)[1].split("}", 1)[0]
    assert "!entry.IsDirectory && entry.Size == 0 && entry.LinkTarget == null && entry.IsComplete" in empty
    assert "(entry.IsEncrypted && !IsEmptyFile(entry))" in EXTRACTOR
    assert "entry.LinkTarget != null ||" in EXTRACTOR and "!entry.IsComplete" in EXTRACTOR


def test_empty_entries_are_created_without_reading_a_stream():
    create = EXTRACTOR.split("private static void CreateEmptyFile(", 1)[1].split("private static void CheckPath(", 1)[0]
    assert "CheckPath(root, target);" in create
    assert "FileMode.CreateNew" in create
    assert "if (!extracted.Contains(i) && IsEmptyFile(entries[i]))" in EXTRACTOR
    assert "extracted.Count != entries.Length || actualTotal != expectedTotal" in EXTRACTOR


def test_low_latency_keys_stay_auto():
    src = (ROOT / "src" / "BannerlordFG.Setup" / "OptiInstaller.cs").read_text(encoding="utf-8")
    assert '"ForceReflex"' not in src.split("private static void Configure")[1].split("backup =")[0]
    assert '"LowLatencyOutput"' not in src.split("private static void Configure")[1].split("backup =")[0]
