"""Release attachment tests with no real GitHub writes."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
from attach_release import attach, asset_names

VERSION = "1.1.5"
COMMIT = "a" * 40
NAMES = asset_names(VERSION)


def package(path, data=b"tested ZIP", commit=COMMIT):
    path.mkdir(exist_ok=True)
    (path / NAMES[0]).write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    (path / NAMES[1]).write_text(f"{digest}  {NAMES[0]}\n")
    (path / NAMES[2]).write_text(json.dumps(dict(
        version=VERSION, sourceCommit=commit, archive=NAMES[0], sha256=digest)))
    return path


class FakeGitHub:
    tag = f"v{VERSION}"

    def __init__(self, path, release_exists=False, draft=False):
        self.path = path
        self.path.mkdir()
        self.release = self.new_release(draft) if release_exists else None
        self.created = 0
        self.uploaded = []
        self.verified = []
        self.untrusted = set()
        self.creation_race = False

    def new_release(self, draft):
        return dict(id=10, draft=draft, name="Author's title", body="Author's notes")

    def find(self):
        if self.release is not None:
            return dict(self.release, assets=[
                {"name": file.name, "state": "uploaded"} for file in self.path.iterdir()
            ])
        return None

    def create(self, version):
        self.created += 1
        self.release = self.new_release(not self.creation_race)
        if self.creation_race:
            raise subprocess.CalledProcessError(1, ["gh", "release", "create"])

    def download(self, names, directory):
        for name in names:
            shutil.copyfile(self.path / name, directory / name)

    def check_tag(self, commit):
        assert commit == COMMIT

    def upload(self, release_id, paths):
        assert release_id == 10
        for path in paths:
            assert not (self.path / path.name).exists()
            shutil.copyfile(path, self.path / path.name)
            self.uploaded.append(path.name)

    def verify(self, path, commit):
        assert commit == COMMIT
        if path.read_bytes() in self.untrusted:
            raise subprocess.CalledProcessError(1, ["gh", "attestation", "verify"])
        self.verified.append(path.read_bytes())


@pytest.fixture
def local(tmp_path):
    return package(tmp_path / "local")


def test_tag_push_creates_draft(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote")
    attach(client, local, VERSION, COMMIT)
    assert client.created == 1
    assert client.release["draft"]
    assert client.uploaded == [NAMES[0]]


@pytest.mark.parametrize("event_release_id,draft", [(10, False), (None, False), (None, True)])
def test_attaches_to_existing_release_without_metadata_changes(tmp_path, local, event_release_id, draft):
    client = FakeGitHub(tmp_path / "remote", True, draft)
    before = client.release.copy()
    attach(client, local, VERSION, COMMIT, event_release_id)
    assert client.release == before
    assert client.created == 0
    assert client.uploaded == [NAMES[0]]


def test_created_during_tag_build(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote")
    client.creation_race = True
    attach(client, local, VERSION, COMMIT)
    assert not client.release["draft"]
    assert client.uploaded == [NAMES[0]]


def test_duplicate_event_keeps_previous_attested_zip(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    package(client.path, b"previous build, different raw ZIP")
    attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == []
    assert client.verified[-1] == b"previous build, different raw ZIP"
    assert (client.path / NAMES[0]).read_bytes() == b"previous build, different raw ZIP"


def test_recover_matching_partial_upload(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    shutil.copyfile(local / NAMES[0], client.path / NAMES[0])
    attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == []


def test_conflicting_partial_upload_is_untouched(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    (client.path / NAMES[0]).write_bytes(b"manual asset")
    client.untrusted.add(b"manual asset")
    with pytest.raises(subprocess.CalledProcessError):
        attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == []
    assert (client.path / NAMES[0]).read_bytes() == b"manual asset"


def test_invalid_existing_zip_is_untouched(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    package(client.path, b"untrusted ZIP")
    client.untrusted.add(b"untrusted ZIP")
    with pytest.raises(subprocess.CalledProcessError):
        attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == []


@pytest.mark.parametrize("release_exists,release_id", [(False, 10), (True, 11)])
def test_published_event_cannot_create_or_replace_release(tmp_path, local, release_exists, release_id):
    client = FakeGitHub(tmp_path / "remote", release_exists)
    with pytest.raises(ValueError, match="workflow event"):
        attach(client, local, VERSION, COMMIT, release_id)
    assert client.created == 0
    assert client.uploaded == []


def test_wrong_tag_never_writes(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote")
    client.tag = "v9.9.9"
    with pytest.raises(ValueError, match="does not match VERSION"):
        attach(client, local, VERSION, COMMIT)
    assert client.created == 0
    assert client.uploaded == []


def test_bad_new_package_never_writes(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote")
    (local / NAMES[0]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        attach(client, local, VERSION, COMMIT)
    assert client.created == 0
    assert client.uploaded == []


def test_unrelated_asset_is_preserved(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    (client.path / "manual.txt").write_text("keep this")
    attach(client, local, VERSION, COMMIT, 10)
    assert (client.path / "manual.txt").read_text() == "keep this"
    assert client.uploaded == [NAMES[0]]


@pytest.mark.parametrize("mask", range(8))
def test_preserve_old_release_assets_upload_only_zip(tmp_path, local, mask):
    client = FakeGitHub(tmp_path / "remote", True)
    for i, name in enumerate(NAMES):
        if mask & (1 << i):
            shutil.copyfile(local / name, client.path / name)
    attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == ([] if mask & 1 else [NAMES[0]])
    assert (client.path / NAMES[0]).read_bytes() == (local / NAMES[0]).read_bytes()
    for i, name in enumerate(NAMES[1:], 1):
        assert (client.path / name).exists() == bool(mask & (1 << i))


def test_lost_upload_is_detected(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    client.upload = lambda release_id, paths: None
    with pytest.raises(ValueError, match="Missing or incomplete"):
        attach(client, local, VERSION, COMMIT, 10)


def test_moved_tag_stops_upload(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    calls = []
    def check(commit):
        if calls:
            raise ValueError("Tag changed")
        calls.append(commit)
    client.check_tag = check
    with pytest.raises(ValueError, match="Tag changed"):
        attach(client, local, VERSION, COMMIT, 10)
    assert not client.uploaded


def test_bad_evidence_attestation_stops_upload(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    client.untrusted.add((local / NAMES[2]).read_bytes())
    with pytest.raises(subprocess.CalledProcessError):
        attach(client, local, VERSION, COMMIT, 10)
    assert not client.uploaded


def test_post_upload_corruption(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    upload = client.upload
    def corrupt(release_id, paths):
        upload(release_id, paths)
        (client.path / NAMES[0]).write_bytes(b"corrupt")
    client.upload = corrupt
    with pytest.raises(ValueError, match="Uploaded file differs"):
        attach(client, local, VERSION, COMMIT, 10)


def test_zip_normalization(tmp_path):
    import zipfile
    from normalize_zip import normalize
    module = tmp_path / "BannerlordFG"
    module.mkdir()
    for name in ("a", "b"):
        (module / name).write_bytes(name.encode())
    outputs = []
    for year, order in [(2020, "ab"), (2026, "ba")]:
        archive = tmp_path / f"{year}.zip"
        with zipfile.ZipFile(archive, "w") as z:
            for name in order:
                z.writestr(zipfile.ZipInfo("BannerlordFG/" + name, (year, 1, 1, 0, 0, 0)), name.encode())
        normalize(archive, module)
        outputs.append(archive.read_bytes())
    assert outputs[0] == outputs[1]
    (module / "a").write_bytes(b"changed")
    with pytest.raises(ValueError, match="differs"):
        normalize(archive, module)


def test_pending_tag_resolves_untagged_draft(monkeypatch):
    from attach_release import GitHub
    draft = dict(id=45, tag_name="untagged-abc", draft=True, assets=[])
    def api(args):
        if "--paginate" in args:
            return json.dumps([[draft]])
        assert args[-1].endswith("/releases/45")
        return json.dumps(draft)
    def lookup(args, **kwargs):
        assert args[1:4] == ["release", "view", "v1.1.5"]
        return subprocess.CompletedProcess(args, 0, '{"databaseId":45}', "")
    monkeypatch.setattr(subprocess, "check_output", api)
    monkeypatch.setattr(subprocess, "run", lookup)
    assert GitHub("owner/repo", "v1.1.5").find() == draft


def test_skip_only_complete_published_release(tmp_path):
    from check_existing import complete
    client = FakeGitHub(tmp_path / "remote", True)
    assert not complete(client, VERSION, COMMIT, 10)
    shutil.copyfile(package(tmp_path / "signed") / NAMES[0], client.path / NAMES[0])
    assert complete(client, VERSION, COMMIT, 10)
    client.release["draft"] = True
    assert not complete(client, VERSION, COMMIT)
    client.release["draft"] = False
    with pytest.raises(ValueError):
        complete(client, VERSION, COMMIT, 11)
    client.untrusted.add((client.path / NAMES[0]).read_bytes())
    with pytest.raises(subprocess.CalledProcessError):
        complete(client, VERSION, COMMIT, 10)


def test_new_release_only_one_file_and_artifact_unchanged(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote")
    before = {name: (local / name).read_bytes() for name in NAMES}
    attach(client, local, VERSION, COMMIT)
    assert set(p.name for p in client.path.iterdir()) == {NAMES[0]}
    assert {name: (local / name).read_bytes() for name in NAMES} == before
    assert before[NAMES[2]] in client.verified
    attach(client, local, VERSION, COMMIT)
    assert client.uploaded == [NAMES[0]]


def test_bad_internal_evidence_still_blocks_release(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote")
    info = json.loads((local / NAMES[2]).read_text())
    info["sourceCommit"] = "b" * 40
    (local / NAMES[2]).write_text(json.dumps(info))
    with pytest.raises(ValueError, match="Build evidence"):
        attach(client, local, VERSION, COMMIT)
    assert client.created == 0


def test_download_count_does_not_invalidate_asset(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    client.count = 0
    find = client.find
    download = client.download
    def counted_find():
        release = find()
        for asset in release["assets"]:
            asset.update(id=100, download_count=client.count)
        return release
    def counted_download(names, directory):
        download(names, directory)
        client.count += 1
    client.find = counted_find
    client.download = counted_download
    attach(client, local, VERSION, COMMIT)
    assert client.uploaded == [NAMES[0]]
    assert client.count == 1


def test_replaced_asset_is_detected(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    shutil.copyfile(local / NAMES[0], client.path / NAMES[0])
    find = client.find
    calls = []
    def changing_find():
        release = find()
        calls.append(1)
        release["assets"][0]["id"] = len(calls)
        return release
    client.find = changing_find
    with pytest.raises(ValueError, match="asset changed"):
        attach(client, local, VERSION, COMMIT)
    assert not client.uploaded


def test_new_draft_eventually_visible_without_duplicate_creation(tmp_path, local, monkeypatch):
    client = FakeGitHub(tmp_path / "remote")
    find = client.find
    observations = []
    def delayed_find():
        release = find()
        if release is not None and len(observations) < 3:
            observations.append(1)
            return None
        return release
    client.find = delayed_find
    monkeypatch.setattr("attach_release.time.sleep", lambda seconds: None)
    attach(client, local, VERSION, COMMIT)
    assert len(observations) == 3
    assert client.created == 1
    assert client.uploaded == [NAMES[0]]
