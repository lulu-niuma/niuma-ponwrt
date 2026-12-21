#!/usr/bin/env python3
"""Offline acceptance of TYFZA1 PassWall/Xray test artifacts; never flash."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile

FILES = ("sysupgrade.bin", "tyfza1-telnet-install.tar.gz", "tyfza1-apk.tar.gz")
BOARD = "sysupgrade-tianyi_tyfza1"
KERNEL_LIMIT = 6 * 1024 * 1024

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()

def file_digest(path):
    with path.open("rb") as stream:
        return digest(stream)

def magic(path, expected):
    with path.open("rb") as stream:
        require(stream.read(4) == expected, f"Bad file magic: {path.name}")

def verify(out, profile='passwall1-xray'):
    require(profile in ('baseline', 'passwall1-xray'), 'Unknown profile')
    for name in (*FILES, "SHA256SUMS", "kernel.itb", "rootfs.squashfs"):
        path = out / name
        require(path.is_file() and path.stat().st_size > 0, f"Missing/empty {name}")
    listed = {}
    for line in (out / "SHA256SUMS").read_text().splitlines():
        match = re.fullmatch(r"([a-f0-9]{64}) [ *](\S+)", line)
        require(match is not None, "Malformed SHA256SUMS entry")
        sha, name = match.groups()
        require(name in FILES and name not in listed, "Unexpected/duplicate checksum entry")
        listed[name] = sha
    require(set(listed) == set(FILES), "Incomplete checksums")
    for name, expected in listed.items():
        require(file_digest(out / name) == expected, f"SHA256 mismatch: {name}")
    kernel = out / "kernel.itb"
    rootfs = out / "rootfs.squashfs"
    require(kernel.stat().st_size <= KERNEL_LIMIT, "FIT exceeds documented 6 MiB loader limit")
    magic(kernel, b"\xd0\x0d\xfe\xed")
    magic(rootfs, b"hsqs")
    with tarfile.open(out / "sysupgrade.bin", mode="r:*") as tar:
        for member_name, expected in ((f"{BOARD}/kernel", kernel), (f"{BOARD}/root", rootfs)):
            members = [m for m in tar.getmembers() if m.name == member_name]
            require(len(members) == 1 and members[0].isreg(), f"Missing/duplicate/non-file {member_name}")
            # The pinned OpenWrt sysupgrade-tar.sh pads SquashFS to 1024-byte
            # boundaries using dd conv=sync; the padding must be all zero.
            size = expected.stat().st_size
            padding = (-size) % 1024 if expected == rootfs else 0
            require(members[0].size in (size, size + padding), f"Wrong member size: {member_name}")
            with tar.extractfile(members[0]) as stream, expected.open("rb") as original:
                while block := original.read(1024 * 1024):
                    require(stream.read(len(block)) == block, f"Image member mismatch: {member_name}")
                require(stream.read() == bytes(members[0].size - size), f"Nonzero image padding: {member_name}")
        control = tar.getmember(f"{BOARD}/CONTROL")
        require(control.isreg() and control.size <= 4096, "Invalid board CONTROL")
        with tar.extractfile(control) as stream:
            require(b"BOARD=tianyi_tyfza1" in stream.read().splitlines(), "Wrong board identity")
    listing = subprocess.run(["unsquashfs", "-ls", str(rootfs)], check=True, capture_output=True, text=True).stdout
    paths = {line.removeprefix("squashfs-root/") for line in listing.splitlines() if line.startswith("squashfs-root/")}
    if profile == 'passwall1-xray':
        for name in ("usr/bin/xray", "etc/init.d/passwall", "usr/share/passwall/app.sh"):
            require(name in paths, f"Required runtime file missing: {name}")
        require(any(p.endswith("/i18n/passwall.zh-cn.lmo") for p in paths), "Missing PassWall Chinese translation")
        for name in ("usr/bin/sing-box", "usr/bin/haproxy", "usr/bin/sslocal", "usr/bin/ssserver", "usr/bin/ssr-local", "usr/bin/ssr-redir"):
            require(name not in paths, f"Unexpected duplicate/optional proxy component: {name}")
    else:
        require('usr/bin/xray' not in paths and 'etc/init.d/passwall' not in paths, 'Baseline unexpectedly includes proxy profile')
    return {
        "result": "offline-checks-passed",
        "board": "tianyi_tyfza1",
        "profile": profile,
        "kernel_bytes": kernel.stat().st_size,
        "kernel_loader_limit_bytes": KERNEL_LIMIT,
        "rootfs_bytes": rootfs.stat().st_size,
        "sysupgrade_bytes": (out / "sysupgrade.bin").stat().st_size,
        "sha256": listed,
        "device_capacity_check": "required-on-device-sysupgrade-test",
        "fit_signature_authenticity": "not-verified-by-this-script",
        "boot_and_network_test": "pending"
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--profile", choices=("baseline", "passwall1-xray"), default="passwall1-xray")
    args = parser.parse_args()
    print(json.dumps(verify(args.artifact_dir, args.profile), ensure_ascii=False, indent=2))
