import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))
import check
import deploy
import manifest

PIN = json.loads((PROJECT / "upstream.lock").read_text())
TAG = PIN["tag"]
SHA = PIN["commit"]
REPO = "example/A2Tools-Atomic"


class Watch(unittest.TestCase):
    def setUp(self):
        self.published = {"tag_name": TAG + "-atomic.1", "body": "Upstream commit: " + SHA}

    def test_first_run(self):
        self.assertTrue(check.plan(TAG, SHA, "1", None, PIN))

    def test_skip_success(self):
        self.assertFalse(check.plan(TAG, SHA, "1", self.published, PIN))

    def test_repack_and_upgrade(self):
        self.assertTrue(check.plan(TAG, SHA, "2", self.published, PIN))
        self.assertTrue(check.plan("v100.1.0", "b"*40, "1", self.published, PIN))

    def test_no_downgrade(self):
        self.published["tag_name"] = "v100.0.0-atomic.3"
        self.assertFalse(check.plan(TAG, SHA, "1", self.published, PIN))

    def test_reject_retag_and_invalid(self):
        for tag, sha, rev in [(TAG, "a"*40, "1"), (TAG+"-rc", SHA, "1"), (TAG, SHA, "0"),
                              (TAG, SHA, "1\nfoo=bar"), ("v0.0.5", SHA, "1")]:
            with self.assertRaises(ValueError):
                check.plan(tag, sha, rev, None, PIN)

    def test_annotated(self):
        with patch.object(check, "api", side_effect=[
                {"object": {"type": "tag", "sha": "a"*40}},
                {"object": {"type": "commit", "sha": SHA}}]):
            self.assertEqual(check.resolve(TAG), SHA)


def payload(extra=None):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for name in sorted(deploy.BINS) + ["LICENSE", "data/data_version.json", "data/dot_skill_ids.json"]:
            item = tarfile.TarInfo(name)
            item.size = 2
            archive.addfile(item, io.BytesIO(b"{}"))
        if extra:
            archive.addfile(extra)
    return data.getvalue()


class Package(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "out"
        self.out.mkdir()
        self.data = payload()
        (self.out / "a2tools-atomic.tar.gz").write_bytes(self.data)
        (self.out / "sources.tar.gz").write_bytes(b"fixture")
        manifest.generate(self.out, REPO, TAG[1:], 1, SHA)
        self.body = (self.out / "latest-v2.json").read_bytes()
        key = Ed25519PrivateKey.generate()
        self.pub = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
        self.key = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()).decode("ascii")

    def sign(self, pub):
        subprocess.run(["bash", PROJECT / "scripts/sign.sh"], cwd=self.root, check=True,
                       stderr=subprocess.PIPE, env=dict(os.environ, ATOMIC_PUBLIC_KEY=pub,
                                                       ATOMIC_SIGNING_KEY=self.key))
        return (self.out / "latest-v2.json.sig").read_text()

    def test_openssl_and_client(self):
        sig = self.sign(self.pub)
        m, tag = deploy.verify(self.body, sig, REPO, self.pub)
        self.assertEqual(tag, TAG + "-atomic.1")
        self.assertEqual(m["rpmSha256"], hashlib.sha256(self.data).hexdigest())
        with self.assertRaises(InvalidSignature):
            deploy.verify(self.body + b" ", sig, REPO, self.pub)
        with self.assertRaises(ValueError):
            deploy.verify(self.body, sig, "wrong/repo", self.pub)

    def test_wrong_signer(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.sign("0"*64)

    def install(self, data, revision=1):
        deploy.activate(self.root, io.BytesIO(data), TAG + f"-atomic.{revision}",
                        hashlib.sha256(data).hexdigest(), lambda path, grant: None)

    def test_install_then_update(self):
        self.install(self.data)
        self.install(self.data, 2)
        with self.assertRaises(ValueError):
            self.install(self.data, 1)
        self.assertEqual((self.root / "current").resolve().name, TAG + "-atomic.2")
        self.assertTrue(os.access(self.root / "current" / deploy.METER, os.X_OK))

    def test_bad_path_and_symlink(self):
        for bad in (tarfile.TarInfo("../leak"), tarfile.TarInfo("data/link.json")):
            if "link" in bad.name:
                bad.type = tarfile.SYMTYPE
                bad.linkname = "/etc/passwd"
            with self.assertRaises(ValueError):
                self.install(payload(bad))
        self.assertFalse((self.root / "current").exists())

    def test_bad_hash(self):
        with self.assertRaises(ValueError):
            deploy.activate(self.root, io.BytesIO(self.data), TAG + "-atomic.1", "0"*64)


if __name__ == "__main__":
    unittest.main()
