"""Collect only the selected generic rootfs and check required userspace files."""
from pathlib import Path
import shutil
import tarfile


def main():
    target = Path("firmware/bin/targets/armsr/armv8")
    roots = sorted(target.glob("*rootfs.tar.gz"))
    generic = [p for p in roots if p.name.endswith("-generic-rootfs.tar.gz")]
    candidates = generic or roots
    if len(candidates) != 1:
        raise SystemExit(f"Expected one generic ARM64 rootfs: {roots}")
    with tarfile.open(candidates[0]) as archive:
        names = {m.name.removeprefix("./").rstrip("/") for m in archive}
    required = {
        "etc/openwrt_release", "etc/uci-defaults/99-n1-router",
        "usr/sbin/n1-check", "usr/bin/honk-core", "etc/init.d/honk",
        "usr/share/v2ray/geoip.dat", "usr/share/v2ray/geosite.dat",
        "www/luci-static/argon/css/cascade.css", "usr/sbin/openwrt-install-amlogic",
        "lib/firmware/rtw88/rtw8821c_fw.bin",
    }
    if required - names:
        raise SystemExit(f"Rootfs missing features: {sorted(required - names)}")
    destination = Path("rootfs")
    destination.mkdir(exist_ok=True)
    shutil.copy2(candidates[0], destination / candidates[0].name)
    info = Path("build-info")
    (info / "target-files.txt").write_text("\n".join(p.name for p in sorted(target.iterdir())) + "\n")
    for manifest in target.glob("*.manifest"):
        shutil.copy2(manifest, info / manifest.name)
    print(f"Userspace rootfs ready: {candidates[0].name}; kernel drivers checked after N1 packaging")


if __name__ == "__main__":
    main()
