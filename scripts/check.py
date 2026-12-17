"""Resolve the stable tag, detect retags and compare against published releases."""
import json
import os
from pathlib import Path
import re
import urllib.request
from urllib.error import HTTPError

UPSTREAM = "taengu/A2Tools-DPS-Meter"
VERSION = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"


def require(value, message):
    if not value:
        raise ValueError(message)


def parse(tag, atomic=False):
    pattern = "v" + VERSION + (r"-atomic\.([1-9][0-9]{0,5})" if atomic else "")
    m = re.fullmatch(pattern, tag)
    require(m, f"Unexpected release tag: {tag!r}")
    return tuple(map(int, m.groups()))


def api(endpoint):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "A2Tools-Atomic"}
    if os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    req = urllib.request.Request("https://api.github.com/repos/" + endpoint, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def resolve(tag):
    parse(tag)
    obj = api(f"{UPSTREAM}/git/ref/tags/{tag}")["object"]
    if obj["type"] == "tag":
        obj = api(f"{UPSTREAM}/git/tags/{obj['sha']}")["object"]
    require(obj["type"] == "commit" and re.fullmatch("[0-9a-f]{40}", obj["sha"]), "Unexpected tag object")
    return obj["sha"]


def plan(tag, sha, revision, previous, pin):
    current = parse(tag)
    require(current >= parse(pin["tag"]), "Upstream is older than baseline")
    if tag == pin["tag"]:
        require(sha == pin["commit"], "Baseline tag moved")
    require(re.fullmatch("[1-9][0-9]{0,5}", revision), "Invalid packaging revision")
    target = (*current, int(revision))
    if previous:
        published = parse(previous["tag_name"], True)
        if current == published[:3]:
            require(f"Upstream commit: {sha}" in previous["body"].splitlines(), "Upstream SHA changed")
        if target <= published:
            return False
    return True


def main():
    release = api(UPSTREAM + "/releases/latest")
    require(not release["draft"] and not release["prerelease"], "Stable release required")
    tag = release["tag_name"]
    sha = resolve(tag)
    repo = os.getenv("GITHUB_REPOSITORY")
    previous = None
    if repo:
        try:
            previous = api(repo + "/releases/latest")
        except HTTPError as exc:
            if exc.code != 404:
                raise
            # A private or inaccessible repository must not look like a first release.
            require(not api(repo)["private"], "Public repository required for client downloads")
    revision = os.getenv("REVISION") or "1"
    changed = plan(tag, sha, revision, previous, json.loads(Path("upstream.lock").read_text()))
    outputs = dict(version=tag[1:], commit=sha, revision=revision,
                   target=f"{tag}-atomic.{revision}", changed=str(changed).lower())
    print(json.dumps(outputs, indent=2))
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            for k, v in outputs.items():
                print(f"{k}={v}", file=out)
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print(f"### {outputs['target']}\nUpstream commit `{sha}`\n\n"
                  + ("This version is ready to package." if changed else "This version or a newer one has already been published."), file=out)


if __name__ == "__main__":
    main()
