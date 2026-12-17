"""Generate the signed-channel metadata from the actual release files."""
import hashlib
import json
import os
from pathlib import Path
import re
from check import parse, require


def generate(directory, repo, version, revision, commit):
    tag = f"v{version}-atomic.{revision}"
    parse(tag, True)
    require(re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repo), "Invalid repository")
    require(re.fullmatch("[0-9a-f]{40}", commit), "Expected upstream SHA")
    archive = directory / "a2tools-atomic.tar.gz"
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (archive, directory / "sources.tar.gz")}
    # rpmUrl/rpmSha256 are the existing Linux dialog's package fields.
    manifest = dict(version=version, atomicRevision=int(revision), upstreamCommit=commit,
                    rpmUrl=f"https://github.com/{repo}/releases/download/{tag}/{archive.name}",
                    rpmSha256=hashes[archive.name], sourceSha256=hashes["sources.tar.gz"])
    (directory / "latest-v2.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (directory / "SHA256SUMS").write_text("".join(f"{h}  {p}\n" for p, h in hashes.items()))


if __name__ == "__main__":
    generate(Path("out"), os.environ["GITHUB_REPOSITORY"], os.environ["VERSION"],
             os.environ["REVISION"], os.environ["COMMIT"])
