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
                {"name": file.name} for file in self.path.iterdir()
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

    def upload(self, paths):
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
    assert client.uploaded == list(NAMES)


@pytest.mark.parametrize("event_release_id,draft", [(10, False), (None, False), (None, True)])
def test_attaches_to_existing_release_without_metadata_changes(tmp_path, local, event_release_id, draft):
    client = FakeGitHub(tmp_path / "remote", True, draft)
    before = client.release.copy()
    attach(client, local, VERSION, COMMIT, event_release_id)
    assert client.release == before
    assert client.created == 0
    assert client.uploaded == list(NAMES)


def test_created_during_tag_build(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote")
    client.creation_race = True
    attach(client, local, VERSION, COMMIT)
    assert not client.release["draft"]
    assert client.uploaded == list(NAMES)


def test_duplicate_event_keeps_previous_attested_zip(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    package(client.path, b"previous build, different raw ZIP")
    attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == []
    assert client.verified == [b"tested ZIP", b"previous build, different raw ZIP"]
    assert (client.path / NAMES[0]).read_bytes() == b"previous build, different raw ZIP"


def test_recover_matching_partial_upload(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    shutil.copyfile(local / NAMES[0], client.path / NAMES[0])
    attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == list(NAMES[1:])


def test_conflicting_partial_upload_is_untouched(tmp_path, local):
    client = FakeGitHub(tmp_path / "remote", True)
    (client.path / NAMES[0]).write_bytes(b"manual asset")
    with pytest.raises(ValueError, match="partial CI assets differ"):
        attach(client, local, VERSION, COMMIT, 10)
    assert client.uploaded == []
    assert (client.path / NAMES[0]).read_bytes() == b"manual asset"


@pytest.mark.parametrize("invalid", ["checksum", "commit", "provenance"])
def test_invalid_existing_bundle_is_untouched(tmp_path, local, invalid):
    client = FakeGitHub(tmp_path / "remote", True)
    package(client.path, b"previous ZIP", "b" * 40 if invalid == "commit" else COMMIT)
    if invalid == "checksum":
        (client.path / NAMES[1]).write_text("wrong checksum")
    if invalid == "provenance":
        client.untrusted.add(b"previous ZIP")
    with pytest.raises((ValueError, subprocess.CalledProcessError)):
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
    assert client.uploaded == list(NAMES)
