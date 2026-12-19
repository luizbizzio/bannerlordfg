"""Skip a duplicate build only for a complete signed release at this commit."""
import os
from pathlib import Path
import subprocess

from attach_release import GitHub, verify_release_zip


def complete(client, version, commit, event_id=None):
    if client.tag != "v" + version:
        raise ValueError("Tag does not match VERSION")
    release = client.find()
    if event_id is not None and (not release or release["id"] != event_id):
        raise ValueError("Published release no longer matches the event")
    if not release or release["draft"]:
        return False
    return verify_release_zip(client, release, version, commit)


if __name__ == "__main__":
    env = os.environ
    client = GitHub(env["GITHUB_REPOSITORY"], env["GITHUB_REF_NAME"])
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    event_id = int(env["RELEASE_ID"]) if env.get("RELEASE_ID") else None
    verified = complete(client, Path("VERSION").read_text().strip(), commit, event_id)
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("complete=" + str(verified).lower(), file=output)
    print("Existing signed package verified." if verified else "Build required.")
