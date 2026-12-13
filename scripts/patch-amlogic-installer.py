from pathlib import Path

plugin = Path("firmware/package/luci-app-amlogic/luci-app-amlogic/Makefile")
installer = Path("firmware/package/luci-app-amlogic/luci-app-amlogic/root/usr/sbin/openwrt-install-amlogic")

if not plugin.is_file():
    raise SystemExit(f"Amlogic package Makefile not found: {plugin}")
if not installer.is_file():
    raise SystemExit(f"Amlogic installer not found: {installer}")


def replace_once(text, old, new, label):
    """Apply one exact upstream-source patch, or fail instead of silently skipping it."""
    if new in text:
        return text
    count = text.count(old)
    if count != 1:
        raise SystemExit(
            f"Expected exactly one {label} anchor, found {count}; "
            "the upstream installer may have changed."
        )
    return text.replace(old, new, 1)


makefile = plugin.read_text()
old_dep = "+fdisk +jq +losetup +lsblk +parted +perl +pv +uuidgen"
new_dep = old_dep + " +btrfs-progs"
makefile = replace_once(makefile, old_dep, new_dep, "btrfs-progs dependency")
plugin.write_text(makefile)

script = installer.read_text()

# Fail before partitioning or formatting eMMC if Btrfs userspace tools are absent.
anchor = 'EMMC_DEVPATH="/dev/${EMMC_NAME}"\n'
preflight = '''EMMC_DEVPATH="/dev/${EMMC_NAME}"
# Btrfs userspace tools are mandatory for the rootfs partitions.
command -v mkfs.btrfs >/dev/null 2>&1 || error_msg "mkfs.btrfs is missing; install btrfs-progs before installing to eMMC."
command -v btrfs >/dev/null 2>&1 || error_msg "btrfs command is missing; install btrfs-progs before installing to eMMC."
'''
script = replace_once(script, anchor, preflight, "eMMC preflight insertion")

# fdisk asks for the partition number after "n" and "p"; explicitly select p4.
old_p4 = 'n\np\n$start4\n$end4\n'
new_p4 = 'n\np\n4\n$start4\n$end4\n'
script = replace_once(script, old_p4, new_p4, "fourth partition number")

# Stop immediately if either Btrfs filesystem creation fails.
script = replace_once(
    script,
    'mkfs.btrfs -f -U ${ROOTFS1_UUID} -L EMMC_ROOTFS1 -m single /dev/${EMMC_NAME}p2',
    'mkfs.btrfs -f -U ${ROOTFS1_UUID} -L EMMC_ROOTFS1 -m single /dev/${EMMC_NAME}p2 || error_msg "Failed to format rootfs1 with Btrfs."',
    "rootfs1 mkfs failure check",
)
script = replace_once(
    script,
    'mkfs.btrfs -f -U ${ROOTFS2_UUID} -L EMMC_ROOTFS2 -m single /dev/${EMMC_NAME}p3',
    'mkfs.btrfs -f -U ${ROOTFS2_UUID} -L EMMC_ROOTFS2 -m single /dev/${EMMC_NAME}p3 || error_msg "Failed to format rootfs2 with Btrfs."',
    "rootfs2 mkfs failure check",
)

# Preserve mount diagnostics instead of redirecting stderr to /dev/null.
script = replace_once(
    script,
    'mount -t btrfs -o compress=zstd:${ZSTD_LEVEL} /dev/${EMMC_NAME}p2 /mnt/${EMMC_NAME}p2 2>/dev/null',
    'mount -t btrfs -o compress=zstd:${ZSTD_LEVEL} /dev/${EMMC_NAME}p2 /mnt/${EMMC_NAME}p2',
    "rootfs mount diagnostic",
)

installer.write_text(script)
print("Amlogic installer patch verified: dependency, preflight, p4 selection, both mkfs checks, and visible mount diagnostics.")
