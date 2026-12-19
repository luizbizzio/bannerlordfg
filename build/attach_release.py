"""Attach tested CI assets without modifying existing release metadata or assets."""
# SPDX-License-Identifier: GPL-3.0-only
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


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
        return matches[0] if matches else None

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

    def upload(self, paths):
        # Deliberately omit the overwrite option. A concurrent upload must fail.
        subprocess.run(["gh", "release", "upload", self.tag, "--repo", self.repo,
                        *map(str, paths)], check=True)

    def verify(self, path, commit):
        subprocess.run([
            "gh", "attestation", "verify", str(path), "--repo", self.repo,
            "--source-ref", f"refs/tags/{self.tag}", "--source-digest", commit,
            "--signer-workflow", f"{self.repo}/.github/workflows/build.yml",
        ], check=True)


def attach(client, directory, version, commit, event_release_id=None):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or client.tag != f"v{version}":
        raise ValueError("Release tag does not match VERSION")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid source commit")
    names = asset_names(version)
    validate_package(directory, version, commit)
    client.verify(directory / names[0], commit)

    release = client.find()
    if event_release_id is not None:
        if release is None or release["id"] != event_release_id:
            raise ValueError("The published release no longer matches the workflow event")
    elif release is None:
        try:
            client.create(version)
        except subprocess.CalledProcessError:
            # The user may have created the release while the build was running.
            release = client.find()
            if release is None:
                raise
        if release is None:
            release = client.find()
        if release is None:
            raise ValueError("Draft creation did not return a release")

    assets = [asset["name"] for asset in release["assets"]]
    if any(assets.count(name) > 1 for name in names):
        raise ValueError("Duplicate CI asset names; resolve the conflict manually")
    existing = [name for name in names if name in assets]
    missing = [name for name in names if name not in assets]
    if existing:
        with tempfile.TemporaryDirectory() as temp:
            previous = Path(temp)
            client.download(existing, previous)
            if not missing:
                # A second event or rerun can build a ZIP with different timestamps.
                # Preserve the first complete, validated CI package for this commit.
                validate_package(previous, version, commit)
                client.verify(previous / names[0], commit)
                print("Verified existing CI package; no assets changed.")
                return
            if any(sha256(previous / name) != sha256(directory / name) for name in existing):
                raise ValueError("Existing partial CI assets differ; review manually. No assets overwritten.")

    # Ensure the same release still exists before writing. Never edit its metadata.
    current = client.find()
    if current is None or current["id"] != release["id"]:
        raise ValueError("Release changed during verification; no assets uploaded")
    client.upload([directory / name for name in missing])
    print("Attached missing CI assets without changing the release metadata.")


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
