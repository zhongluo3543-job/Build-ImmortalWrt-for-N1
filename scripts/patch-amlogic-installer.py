from pathlib import Path

plugin = Path("firmware/package/luci-app-amlogic/luci-app-amlogic/Makefile")
installer = Path("firmware/package/luci-app-amlogic/luci-app-amlogic/root/usr/sbin/openwrt-install-amlogic")

if not plugin.is_file():
    raise SystemExit(f"Amlogic package Makefile not found: {plugin}")
if not installer.is_file():
    raise SystemExit(f"Amlogic installer not found: {installer}")

makefile = plugin.read_text()
old_dep = "+fdisk +jq +losetup +lsblk +parted +perl +pv +uuidgen"
new_dep = "+fdisk +jq +losetup +lsblk +parted +perl +pv +uuidgen +btrfs-progs"
if new_dep not in makefile:
    if old_dep not in makefile:
        raise SystemExit("Cannot locate luci-app-amlogic dependency list; refusing an unsafe patch")
    makefile = makefile.replace(old_dep, new_dep, 1)
    plugin.write_text(makefile)

script = installer.read_text()

# Fail before any eMMC partitioning or formatting if Btrfs userspace tools are absent.
anchor = 'EMMC_DEVPATH="/dev/${EMMC_NAME}"\n'
preflight = '''EMMC_DEVPATH="/dev/${EMMC_NAME}"
# Btrfs userspace tools are mandatory for the rootfs partitions.
command -v mkfs.btrfs >/dev/null 2>&1 || error_msg "mkfs.btrfs is missing; install btrfs-progs before installing to eMMC."
command -v btrfs >/dev/null 2>&1 || error_msg "btrfs command is missing; install btrfs-progs before installing to eMMC."
'''
if 'command -v mkfs.btrfs' not in script:
    if anchor not in script:
        raise SystemExit("Cannot locate EMMC device initialization point in Amlogic installer")
    script = script.replace(anchor, preflight, 1)

# Correct the fdisk input: partition number 4 must precede its start sector.
old_p4 = 'n\np\n$start4\n$end4\n'
new_p4 = 'n\np\n4\n$start4\n$end4\n'
if new_p4 not in script:
    if old_p4 not in script:
        raise SystemExit("Cannot locate fourth-partition fdisk input; refusing an unsafe patch")
    script = script.replace(old_p4, new_p4, 1)

# Never continue after failed filesystem creation.
script = script.replace(
    'mkfs.btrfs -f -U ${ROOTFS1_UUID} -L EMMC_ROOTFS1 -m single /dev/${EMMC_NAME}p2',
    'mkfs.btrfs -f -U ${ROOTFS1_UUID} -L EMMC_ROOTFS1 -m single /dev/${EMMC_NAME}p2 || error_msg "Failed to format rootfs1 with Btrfs."',
    1,
)
script = script.replace(
    'mkfs.btrfs -f -U ${ROOTFS2_UUID} -L EMMC_ROOTFS2 -m single /dev/${EMMC_NAME}p3',
    'mkfs.btrfs -f -U ${ROOTFS2_UUID} -L EMMC_ROOTFS2 -m single /dev/${EMMC_NAME}p3 || error_msg "Failed to format rootfs2 with Btrfs."',
    1,
)

# Preserve the real mount error instead of hiding the diagnostic.
script = script.replace(
    'mount -t btrfs -o compress=zstd:${ZSTD_LEVEL} /dev/${EMMC_NAME}p2 /mnt/${EMMC_NAME}p2 2>/dev/null',
    'mount -t btrfs -o compress=zstd:${ZSTD_LEVEL} /dev/${EMMC_NAME}p2 /mnt/${EMMC_NAME}p2',
    1,
)

installer.write_text(script)
print("Amlogic installer patched: btrfs-progs dependency, preflight, fdisk p4, mkfs checks, visible mount errors.")
