"""Attach tested CI assets without modifying existing release metadata or assets."""
# SPDX-License-Identifier: GPL-3.0-only
import argparse
import os
import urllib.request
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def asset_names(version):
    archive = f"BannerlordFG-v{version}.zip"
    return archive, archive + ".sha256", "build-info.json"


def validate_package(directory, version, commit):
    archive, checksum, evidence = asset_names(version)
    digest = sha256(directory / archive)
    if (directory / checksum).read_text(encoding="utf-8").split() != [digest, archive]:
        raise ValueError("ZIP checksum does not match")
    info = json.loads((directory / evidence).read_text(encoding="utf-8-sig"))
    expected = dict(version=version, sourceCommit=commit, archive=archive, sha256=digest)
    if any(info.get(key) != value for key, value in expected.items()):
        raise ValueError("Build evidence does not match the ZIP, version or source commit")


class GitHub:
    def __init__(self, repo, tag):
        self.repo = repo
        self.tag = tag

    def find(self):
        # List authenticated releases: this includes drafts, unlike public tag lookups.
        pages = json.loads(subprocess.check_output([
            "gh", "api", "--paginate", "--slurp",
            f"repos/{self.repo}/releases?per_page=100",
        ]))
        matches = [r for page in pages for r in page if r["tag_name"] == self.tag]
        if len(matches) > 1:
            raise ValueError("Multiple releases use this tag; resolve the conflict manually")
        if matches:
            return matches[0]
        # REST exposes some drafts as untagged-*. The CLI resolves the
        # pending tag via GraphQL. Fetch the REST record by numeric ID.
        if any(r["draft"] for page in pages for r in page):
            lookup = subprocess.run(["gh", "release", "view", self.tag, "--repo", self.repo,
                                     "--json", "databaseId"], capture_output=True, text=True)
            if lookup.returncode:
                if lookup.stderr.strip().lower() == "release not found":
                    return None
                raise RuntimeError("Cannot resolve draft: " + lookup.stderr)
            release_id = int(json.loads(lookup.stdout)["databaseId"])
            return json.loads(subprocess.check_output([
                "gh", "api", f"repos/{self.repo}/releases/{release_id}"
            ]))
        return None

    def create(self, version):
        subprocess.run([
            "gh", "release", "create", self.tag, "--repo", self.repo,
            "--verify-tag", "--draft", "--generate-notes",
            "--title", f"BannerlordFG v{version}",
        ], check=True)

    def download(self, names, directory):
        args = ["gh", "release", "download", self.tag, "--repo", self.repo,
                "--dir", str(directory)]
        for name in names:
            args.extend(["--pattern", name])
        subprocess.run(args, check=True)

    def check_tag(self, commit):
        # The commits API resolves lightweight and annotated tags.
        sha = subprocess.check_output([
            "gh", "api", f"repos/{self.repo}/commits/refs/tags/{self.tag}", "--jq", ".sha"
        ], text=True).strip()
        if sha != commit:
            raise ValueError("Release tag moved or was deleted")

    def upload(self, release_id, paths):
        # Bind writes to the selected release ID. GitHub rejects duplicate names.
        for path in paths:
            endpoint = f"https://uploads.github.com/repos/{self.repo}/releases/{release_id}/assets?name={path.name}"
            request = urllib.request.Request(endpoint, data=path.read_bytes(), headers={
                "Authorization": "Bearer " + os.environ["GH_TOKEN"],
                "Content-Type": "application/zip" if path.suffix == ".zip" else "application/octet-stream",
            })
            with urllib.request.urlopen(request, timeout=90) as response:
                if response.status != 201 or json.load(response)["state"] != "uploaded":
                    raise ValueError("Release upload failed: " + path.name)

    def verify(self, path, commit):
        subprocess.run([
            "gh", "attestation", "verify", str(path), "--repo", self.repo,
            "--source-ref", f"refs/tags/{self.tag}", "--source-digest", commit,
            "--signer-workflow", f"{self.repo}/.github/workflows/build.yml",
        ], check=True)


def verify_release_zip(client, release, version, commit, expected_digest=None):
    """Check the only public asset, including its provenance and release identity."""
    archive = asset_names(version)[0]
    matches = [a for a in release["assets"] if a["name"] == archive]
    if not matches:
        return False
    if len(matches) != 1 or matches[0]["state"] != "uploaded":
        raise ValueError("Missing or incomplete release asset: " + archive)
    with tempfile.TemporaryDirectory() as temp:
        downloaded = Path(temp)
        client.download([archive], downloaded)
        path = downloaded / archive
        if expected_digest is not None and sha256(path) != expected_digest:
            raise ValueError("Uploaded file differs: " + archive)
        client.verify(path, commit)
    current = client.find()
    if current is None or current["id"] != release["id"]:
        raise ValueError("Release changed during verification")
    current_assets = [a for a in current["assets"] if a["name"] == archive]
    identity = lambda a: tuple(a.get(key) for key in ("id", "name", "state", "size", "digest"))
    if len(current_assets) != 1 or identity(current_assets[0]) != identity(matches[0]):
        raise ValueError("Release asset changed during verification")
    client.check_tag(commit)
    return True



def wait_for_created_release(client):
    # GitHub can return success before a new draft appears in release lists.
    # Poll the read API only; never retry creation and risk a duplicate.
    for delay in (0, 1, 2, 4, 8, 15):
        if delay:
            time.sleep(delay)
        release = client.find()
        if release is not None:
            return release
    return None


def attach(client, directory, version, commit, event_release_id=None):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or client.tag != f"v{version}":
        raise ValueError("Release tag does not match VERSION")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid source commit")
    names = asset_names(version)
    validate_package(directory, version, commit)
    client.verify(directory / names[0], commit)
    client.verify(directory / names[2], commit)
    client.check_tag(commit)

    release = client.find()
    if event_release_id is not None:
        if release is None or release["id"] != event_release_id:
            raise ValueError("The published release no longer matches the workflow event")
    elif release is None:
        try:
            client.create(version)
        except subprocess.CalledProcessError:
            # The user may have created the release while the build was running.
            release = wait_for_created_release(client)
            if release is None:
                raise
        if release is None:
            release = wait_for_created_release(client)
        if release is None:
            raise ValueError("Draft creation did not return a release")

    # The checksum and build evidence remain in the CI artifact. An existing
    # published ZIP is accepted only with valid provenance for this tag/commit.
    if verify_release_zip(client, release, version, commit):
        print("Verified existing CI ZIP; no assets changed.")
        return

    current = client.find()
    if current is None or current["id"] != release["id"]:
        raise ValueError("Release changed during verification; no assets uploaded")
    client.check_tag(commit)
    archive = directory / names[0]
    client.upload(current["id"], [archive])
    final = client.find()
    if final is None or final["id"] != current["id"]:
        raise ValueError("Release changed during upload")
    if not verify_release_zip(client, final, version, commit, sha256(archive)):
        raise ValueError("Missing or incomplete release asset: " + archive.name)
    print("Verified the release ZIP after upload.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--release-id", type=int)
    args = parser.parse_args()
    attach(GitHub(args.repo, args.tag), args.directory, args.version,
           args.commit, args.release_id)


if __name__ == "__main__":
    main()
