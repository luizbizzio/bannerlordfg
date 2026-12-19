"""Protect CI packaging and the local installation path from accidental overlap."""
from pathlib import Path
from version_contract import VERSION

ROOT = Path(__file__).resolve().parents[1]
CMD = (ROOT / 'BUILD_WINDOWS.cmd').read_text(encoding='utf-8')
WORKFLOW = (ROOT / '.github/workflows/build.yml').read_text(encoding='utf-8')


def test_package_only_exits_before_deployment():
    start = CMD.index(':validate_staged_module')
    guard = CMD.index('if defined PACKAGE_ONLY (', start)
    deploy = CMD.index('echo [5/5]', guard)
    assert 'exit /b 0' in CMD[guard:deploy]
    assert 'call :check_closed' in CMD[guard:deploy]
    assert CMD.index('tar.exe -a -cf') < guard
    assert 'if not defined PACKAGE_ONLY if not exist "%MODULES%\\"' in CMD


def test_version_and_tag_are_checked_before_build():
    assert f'set "MOD_VERSION={VERSION}"' in CMD
    assert 'call :check_version' in CMD
    assert 'if not "!FILE_VERSION!"=="%MOD_VERSION%"' in CMD
    assert 'Sync-Version.ps1 -Check -ExpectedTag' in WORKFLOW
    assert 'git merge-base --is-ancestor HEAD refs/remotes/origin/main' in WORKFLOW


def test_release_only_attaches_assets_on_tags():
    release = WORKFLOW.split('  release-assets:', 1)[1]
    helper = (ROOT / 'build/attach_release.py').read_text(encoding='utf-8')
    assert "startsWith(github.ref, 'refs/tags/v')" in release
    assert "github.event_name == 'release'" in release
    assert 'types: [published]' in WORKFLOW
    assert 'attach_release.py' in release
    assert '--release-id' in release
    assert '"--verify-tag", "--draft"' in helper
    assert '"attestation", "verify"' in helper
    assert '"--clobber"' not in helper


def test_runtime_dependencies_are_locked():
    import json
    from xml.etree import ElementTree as ET
    project = ROOT / 'src/BannerlordFG.Setup/BannerlordFG.Setup.csproj'
    ns = {'ms': 'http://schemas.microsoft.com/developer/msbuild/2003'}
    assert ET.parse(project).find('.//ms:RestoreLockedMode', ns).text == 'true'
    lock = json.loads(project.with_name('packages.lock.json').read_text(encoding='utf-8'))
    resolved = lock['dependencies']['.NETFramework,Version=v4.7.2']
    assert {'SharpCompress', 'Microsoft.Bcl.AsyncInterfaces', 'System.Text.Encoding.CodePages'} <= resolved.keys()
    assert all(v.get('resolved') and v.get('contentHash') for v in resolved.values())
