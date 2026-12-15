"""Repack the userspace rootfs into a flashable Phicomm N1 image.

The rootfs.tar.gz is not a firmware image. Ophub's pinned remake script must
assemble the N1 boot partition, U-Boot, DTB, matching kernel modules, Btrfs
rootfs and Amlogic metadata before the result can be booted or written to eMMC.
"""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import urllib.request

from prepare import PROJECT, checkout


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def copy_tree(source, destination, **kwargs):
    shutil.copytree(source, destination, dirs_exist_ok=True, symlinks=True, **kwargs)


def patch_exact(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError(f"Pinned packager anchor changed: {old[:70]}")
    path.write_text(text.replace(old, new, 1))


def prepare_packager():
    lock = json.loads((PROJECT / "scripts/sources.json").read_text())
    sources = lock["sources"]
    pack = PROJECT / ".sources/packager"
    checkout(sources["packager"], pack)
    for name in ("ophub-firmware", "armbian", "uboot"):
        checkout(sources[name], PROJECT / ".sources" / name)

    resources = pack / "make-openwrt"
    common = resources / "openwrt-files/common-files"
    copy_tree(PROJECT / ".sources/ophub-firmware/firmware", common / "lib/firmware")
    copy_tree(PROJECT / ".sources/uboot/u-boot", resources / "u-boot")

    armbian = PROJECT / ".sources/armbian/build-armbian/armbian-files"
    for name in ("platform-files", "different-files"):
        copy_tree(
            armbian / name,
            resources / "openwrt-files" / name,
            ignore=shutil.ignore_patterns(".git"),
        )
    # Keep OpenWrt service files; do not import Armbian platform sbin binaries.
    for path in (resources / "openwrt-files/platform-files").glob("*/rootfs/usr/sbin"):
        shutil.rmtree(path)

    shutil.copy2(
        armbian / "common-files/usr/sbin/balethirq.pl",
        common / "usr/sbin/balethirq.pl",
    )
    shutil.copy2(
        armbian / "common-files/etc/balance_irq",
        common / "etc/balance_irq",
    )

    plugin = PROJECT / "firmware/package/luci-app-amlogic/luci-app-amlogic/root"
    for name in ("usr/sbin", "usr/share/amlogic"):
        copy_tree(plugin / name, common / name)
    # Project files are applied last so the router layout and diagnostics win.
    copy_tree(PROJECT / "files", common)
    for path in (common / "usr/sbin").glob("openwrt-*"):
        path.chmod(0o755)

    kernel = lock["kernel"]
    archive = PROJECT / "downloads" / (kernel["version"] + ".tar.gz")
    archive.parent.mkdir(exist_ok=True)
    if not archive.exists():
        temporary = archive.with_suffix(".partial")
        urllib.request.urlretrieve(kernel["url"], temporary)
        temporary.replace(archive)
    if digest(archive) != kernel["sha256"]:
        raise RuntimeError("Pinned kernel SHA256 mismatch")
    with tarfile.open(archive) as stream:
        stream.extractall(resources / "kernel/stable", filter="data")

    remake = pack / "remake"
    # All dependency and kernel archives are supplied from the lock file.
    patch_exact(
        remake,
        "# Download the dependency files\ndownload_depends\n",
        "# Dependencies were populated from the project lock file.\n",
    )
    patch_exact(
        remake,
        "# Query the latest kernel version\n[[ \"${auto_kernel}\" =~ ^(true|yes)$ ]] && query_kernel\n",
        "# Kernel version and archives are pinned locally.\n",
    )
    patch_exact(
        remake,
        "# Download the kernel files\ndownload_kernel\n",
        "# Kernel archives are already present from the lock file.\n",
    )
    # Keep standard iw/nl80211 userspace for ImmortalWrt Wi-Fi.
    patch_exact(
        remake,
        'sed -i "s|iw |ipconfig |g" ${wireless_mac80211}',
        ": # Keep standard iw/nl80211 userspace for ImmortalWrt Wi-Fi.",
    )

    # Validate the mounted final rootfs before Ophub creates the image.
    anchor = "    # Create initial /etc snapshot\n"
    hook = (
        '    python3 "${N1_PROJECT}/scripts/verify-rootfs.py" '
        '"${tag_rootfs}" "${tag_bootfs}" "${kernel_name}" || '
        'error_msg "N1 final image validation failed."\n\n'
    )
    patch_exact(remake, anchor, hook + anchor)

    roots = sorted((PROJECT / "rootfs").glob("*rootfs.tar.gz"))
    if len(roots) != 1:
        raise RuntimeError(f"Expected one userspace rootfs, found: {roots}")

    # This is the actual repackage input. It is never published as flashable.
    shutil.rmtree(pack / "openwrt-armsr", ignore_errors=True)
    (pack / "openwrt-armsr").mkdir(exist_ok=True)
    shutil.copy2(roots[0], pack / "openwrt-armsr" / roots[0].name)
    shutil.rmtree(pack / "openwrt", ignore_errors=True)

    info = PROJECT / "build-info"
    (info / "kernel-asset.json").write_text(json.dumps(kernel, indent=2) + "\n")
    (info / "repack-plan.txt").write_text(
        "userspace_rootfs=" + roots[0].name + "\n"
        "packager=ophub/amlogic-s9xxx-openwrt\n"
        "board=s905d\n"
        "ip=192.168.3.1\n"
        "kernel=" + kernel["version"] + "\n"
        "mode=flashable-repack\n"
    )
    subprocess.run(["python3", "scripts/verify-kernel.py"], cwd=PROJECT, check=True)
    return pack, kernel


def main():
    pack, kernel = prepare_packager()
    environment = dict(os.environ, N1_PROJECT=str(PROJECT))
    command = [
        "sudo", "--preserve-env=N1_PROJECT", "bash", "./remake",
        "-b", "s905d",
        "-k", kernel["version"],
        "-a", "false",
        "-p", "192.168.3.1",
        "-s", "384/1536",
    ]
    print("Repacking userspace rootfs into a flashable Phicomm N1 image:")
    print(" ".join(command))
    subprocess.run(command, cwd=pack, env=environment, check=True)

    output = pack / "openwrt/out"
    images = sorted(
        path for path in output.glob("*")
        if path.is_file() and path.name.endswith((".img", ".img.gz", ".img.xz"))
    )
    if not images:
        raise RuntimeError(f"Ophub repack did not produce a flashable image: {output}")
    subprocess.run(["python3", "scripts/verify-n1-image.py", str(output)], cwd=PROJECT, check=True)
    with open(os.environ["GITHUB_ENV"], "a") as stream:
        stream.write(f"PACKAGED_OUTPUTPATH={output}\nPACKAGED_STATUS=success\n")


if __name__ == "__main__":
    main()
