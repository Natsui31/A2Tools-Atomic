#!/usr/bin/python3 -I
"""Atomic installer. Only activate runs as root, from a root-owned location."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROOT = Path("/var/opt/a2tools-atomic")
METER = "a2tools-dps-meter"
BINS = {METER, "a2tools-hotkeys"}
LIMIT = 256 * 1024 * 1024


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(body, sig, repo, key):
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(sig), body)
    m = json.loads(body)
    version, rev = m["version"], m["atomicRevision"]
    check(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version), "Invalid version")
    check(type(rev) is int and 0 < rev < 1000000, "Invalid revision")
    tag = f"v{version}-atomic.{rev}"
    url = f"https://github.com/{repo}/releases/download/{tag}/a2tools-atomic.tar.gz"
    check(m["rpmUrl"] == url, "Unexpected release URL")
    check(re.fullmatch("[0-9a-f]{64}", m["rpmSha256"]), "Invalid digest")
    return m, tag


def unpack(package, dest, digest):
    with package.open("rb") as f:
        check(hashlib.file_digest(f, "sha256").hexdigest() == digest, "Invalid archive digest")
    seen = set()
    total = 0
    (dest / "data").mkdir()
    with tarfile.open(package, "r:gz") as archive:
        for member in archive:
            name = member.name
            if name == "data" and member.isdir():
                continue
            total += member.size
            check(member.isfile() and name not in seen and total <= 512 * 1024 * 1024,
                  "Unexpected archive member")
            check(name in BINS or name == "LICENSE" or re.fullmatch(r"data/[a-zA-Z0-9_-]+\.json", name),
                  "Unexpected path in archive")
            seen.add(name)
            with archive.extractfile(member) as src, (dest / name).open("xb") as out:
                shutil.copyfileobj(src, out)
            (dest / name).chmod(0o755 if name in BINS else 0o644)
    check(BINS | {"data/data_version.json", "data/dot_skill_ids.json", "LICENSE"} <= seen, "Incomplete package")


def version_tuple(tag):
    return tuple(map(int, tag.removeprefix("v").replace("-atomic.", ".").split(".")))


def capability(path, grant):
    subprocess.run(["/usr/sbin/setcap", "cap_net_raw=ep" if grant else "-r", path / METER], check=True)


def activate(root, stream, tag, digest, set_cap=capability):
    releases = root / "releases"
    releases.mkdir(exist_ok=True)
    current = root / "current"
    old = current.resolve(strict=True) if current.is_symlink() else None
    if old:
        check(version_tuple(tag) > version_tuple(old.name), "Not newer than installed version")
    destination = releases / tag
    check(not destination.exists(), "Release already exists")
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        tmp = Path(scratch)
        package = tmp / "package"
        # Stdin is opened by the normal user. Only a private copy is unpacked.
        size = 0
        with package.open("xb") as out:
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                check(size <= LIMIT, "Package too large")
                out.write(chunk)
        stage = tmp / "new"
        stage.mkdir()
        unpack(package, stage, digest)
        link = tmp / "next"
        link.symlink_to(destination)
        set_cap(stage, True)
        if old:
            set_cap(old, False)
        try:
            stage.rename(destination)
            link.replace(current)
        except Exception:
            if destination.exists():
                destination.rename(stage)
            if old:
                set_cap(old, True)
            raise


def get(url, limit):
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(limit + 1)
    check(len(data) <= limit, "Oversized download")
    return data


def main():
    repo = (ROOT / "repository").read_text().strip()
    key = (ROOT / "public.hex").read_text().strip()
    if os.geteuid() == 0:
        check(len(sys.argv) == 4 and sys.argv[1] == "activate", "Run update as normal user")
        os.umask(0o022)
        m, tag = verify(bytes.fromhex(sys.argv[2]), sys.argv[3], repo, key)
        with (ROOT / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            activate(ROOT, sys.stdin.buffer, tag, m["rpmSha256"])
        print("Installed", tag)
        return
    check(len(sys.argv) in (2, 3) and sys.argv[1] == "update", "Expected update [package]")
    base = f"https://github.com/{repo}/releases/latest/download/latest-v2.json"
    body = get(base, 16384)
    sig = get(base + ".sig", 256).decode("ascii").strip()
    m, tag = verify(body, sig, repo, key)
    with tempfile.TemporaryDirectory() as tmp:
        if len(sys.argv) == 3:
            package = Path(sys.argv[2])
        else:
            package = Path(tmp) / "download"
            package.write_bytes(get(m["rpmUrl"], LIMIT))
        with package.open("rb") as f:
            check(hashlib.file_digest(f, "sha256").hexdigest() == m["rpmSha256"], "Unexpected download")
            f.seek(0)
            subprocess.run(["/usr/bin/pkexec", "/usr/bin/python3", "-I", ROOT / "deploy.py",
                            "activate", body.hex(), sig], stdin=f, check=True)


if __name__ == "__main__":
    main()
