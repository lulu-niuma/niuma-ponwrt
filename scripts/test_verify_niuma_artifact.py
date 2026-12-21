#!/usr/bin/env python3
"""Test offline acceptance with tiny synthetic images, not real firmware."""
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from verify_niuma_artifact import BOARD, FILES, verify

class ArtifactTests(unittest.TestCase):
    def fixture(self, base, missing=None, extra=None, baseline=False, pad=None):
        out = base / "out"
        out.mkdir()
        root = base / "fs"
        root.mkdir()
        paths = ["usr/bin/xray", "etc/init.d/passwall", "usr/share/passwall/app.sh",
                 "usr/lib/lua/luci/i18n/passwall.zh-cn.lmo"]
        if baseline:
            paths = ['etc/openwrt_release']
        if extra:
            paths.append(extra)
        for name in paths:
            if name == missing:
                continue
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("synthetic fixture\n")
        subprocess.run(["mksquashfs", str(root), str(out / "rootfs.squashfs"),
                        "-noappend", "-processors", "1", "-quiet"], check=True)
        if pad is not None:
            with (out / "rootfs.squashfs").open("ab") as stream:
                stream.write(b"\x00")
        image_root = (out / "rootfs.squashfs").read_bytes()
        if pad is not None:
            image_root += bytes([pad]) * ((-len(image_root)) % 1024)
        (out / "kernel.itb").write_bytes(b"\xd0\x0d\xfe\xedfixture")
        with tarfile.open(out / "sysupgrade.bin", "w") as tar:
            for name, data in [("CONTROL", b"BOARD=tianyi_tyfza1\n"),
                               ("kernel", (out / "kernel.itb").read_bytes()),
                               ("root", image_root)]:
                member = tarfile.TarInfo(f"{BOARD}/{name}")
                member.size = len(data)
                tar.addfile(member, io.BytesIO(data))
        for name in FILES[1:]:
            with tarfile.open(out / name, "w:gz"):
                pass
        (out / "SHA256SUMS").write_text("".join(
            f"{hashlib.sha256((out / name).read_bytes()).hexdigest()}  {name}\n"
            for name in FILES))
        return out

    def test_valid(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d))
            self.assertEqual(verify(out)["result"], "offline-checks-passed")

    def test_baseline(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d), baseline=True)
            self.assertEqual(verify(out, "baseline")["profile"], "baseline")

    def test_baseline_rejects_passwall(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d))
            with self.assertRaisesRegex(ValueError, "Baseline unexpectedly"):
                verify(out, "baseline")

    def test_zero_padding(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d), pad=0)
            self.assertEqual(verify(out)["result"], "offline-checks-passed")

    def test_nonzero_padding(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d), pad=1)
            with self.assertRaisesRegex(ValueError, "Nonzero image padding"):
                verify(out)

    def test_missing_xray(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d), missing="usr/bin/xray")
            with self.assertRaisesRegex(ValueError, "Required runtime file missing"):
                verify(out)

    def test_duplicate_core(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d), extra="usr/bin/sing-box")
            with self.assertRaisesRegex(ValueError, "Unexpected duplicate"):
                verify(out)

    def test_missing_translation(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d), missing="usr/lib/lua/luci/i18n/passwall.zh-cn.lmo")
            with self.assertRaisesRegex(ValueError, "Chinese translation"):
                verify(out)

    def test_bad_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d))
            (out / "sysupgrade.bin").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                verify(out)

    def test_mismatched_root(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.fixture(Path(d))
            with (out / "rootfs.squashfs").open("ab") as f:
                f.write(b"tampered")
            with self.assertRaisesRegex(ValueError, "Wrong member size"):
                verify(out)

if __name__ == "__main__":
    unittest.main(verbosity=2)
