"""Run inside the packager before unmounting: reject incomplete final images."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def resolve(root, relative):
    path = root / relative
    for _ in range(32):
        if not path.is_symlink():
            return path
        target = os.readlink(path)
        path = root / target.lstrip("/") if target.startswith("/") else path.parent / target
    raise ValueError(f"Symlink loop: {relative}")


def main():
    if len(sys.argv) != 4:
        raise SystemExit("Usage: verify-rootfs.py ROOTFS BOOTFS KERNELRELEASE")
    root, boot, release = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    record = json.loads((PROJECT / "build-info/kernel-audit.json").read_text())
    if release != record["release"]:
        raise SystemExit(f"Wrong packaged kernel: {release}")
    required = [
        "etc/openwrt_release", "etc/uci-defaults/99-n1-router", "usr/sbin/n1-check",
        "etc/init.d/honk", "usr/bin/honk-core", "etc/honk/config.dae",
        "usr/share/v2ray/geoip.dat", "usr/share/v2ray/geosite.dat",
        "www/luci-static/argon/css/cascade.css", "usr/share/rpcd/acl.d/luci-app-honk.json",
        "sbin/wifi", "usr/sbin/hostapd", "usr/sbin/wpa_supplicant", "usr/sbin/iw",
        "sbin/kmod", "usr/sbin/openwrt-install-amlogic",
        "lib/firmware/brcm/brcmfmac43455-sdio.bin",
        "lib/firmware/brcm/brcmfmac43455-sdio.clm_blob",
        "lib/firmware/brcm/brcmfmac43455-sdio.phicomm,n1.txt",
        "lib/firmware/rtw88/rtw8821c_fw.bin",
        "lib/firmware/regulatory.db", "lib/firmware/regulatory.db.p7s",
    ]
    for name in required:
        path = resolve(root, name)
        if not path.is_file() or path.stat().st_size == 0:
            raise SystemExit(f"Final rootfs missing required file: {name}")
    for relative in ("usr/bin/honk-core", "usr/sbin/openwrt-install-amlogic", "sbin/kmod", "sbin/wifi"):
        if not os.access(resolve(root, relative), os.X_OK):
            raise SystemExit(f"Required program is not executable: {relative}")
    modules = (root / 'etc/modules.d/90-n1-network').read_text()
    for name in ('brcmfmac', 'rtw88_8821cu', 'r8152', 'ax88179_178a'):
        if name not in modules.split():
            raise SystemExit(f"Missing driver autoload: {name}")
    for name in ("btrfs", "mkfs.btrfs", "fdisk", "parted", "blkid", "lsblk", "losetup", "jq", "curl", "pv", "uuidgen"):
        if not any(resolve(root, f"{prefix}/{name}").is_file()
                   for prefix in ("usr/bin", "usr/sbin", "bin", "sbin")):
            raise SystemExit(f"Final rootfs missing installer tool: {name}")
    dtb = boot / "dtb/amlogic/meson-gxl-s905d-phicomm-n1.dtb"
    if not dtb.is_file() or not any("meson-gxl-s905d-phicomm-n1.dtb" in p.read_text(errors="replace")
                                  for p in [boot / "uEnv.txt", boot / "extlinux/extlinux.conf", boot / "armbianEnv.txt"] if p.is_file()):
        raise SystemExit("Boot configuration does not select the N1 DTB")
    if not (boot / f"config-{release}").is_file():
        raise SystemExit("Final boot partition missing exact kernel configuration")
    for key in record["config"]:
        if f"{key}=y" not in (boot / f"config-{release}").read_text().splitlines():
            raise SystemExit(f"Final kernel configuration changed: {key}")
    module_root = root / "lib/modules"
    versions = [p.name for p in module_root.iterdir() if p.is_dir()]
    if versions != [release]:
        raise SystemExit(f"Mixed kernel module releases: {versions}")
    checked = set()
    for path in (module_root / release / "kernel").rglob("*.ko"):
        name = path.stem.replace("-", "_")
        expected = record["modules"].get(name)
        if not expected or sha256(path) != expected["sha256"]:
            raise SystemExit(f"Module is not from the pinned kernel bundle: {path.name}")
        checked.add(name)
    if checked != set(record["modules"]):
        raise SystemExit(f"Final image lost kernel modules: {sorted(set(record['modules']) - checked)}")
    subprocess.run(["depmod", "-b", str(root), release], check=True)
    installer = root / "usr/sbin/openwrt-install-amlogic"
    for anchor in ("command -v mkfs.btrfs", "Failed to format rootfs1 with Btrfs.", "Failed to format rootfs2 with Btrfs."):
        if anchor not in installer.read_text():
            raise SystemExit("Patched installer was overwritten during packaging")
    (PROJECT / "build-info/image-validation.txt").write_text(
        f"kernel={release}\nmodules_sha256_verified={len(checked)}\n"
        "N1 DTB, BCM43455/CU firmware, Honk, Argon, installer files: passed\n"
        "Hardware boot, Wi-Fi AP/STA, Honk traffic, eMMC install: not tested\n"
    )
    print(f"Final N1 rootfs passed: {release}, {len(checked)} original matching modules")


if __name__ == "__main__":
    main()
