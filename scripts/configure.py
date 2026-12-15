from pathlib import Path
import sys

root = Path("firmware")
info = Path("build-info")
selection = info / "honk-packages.txt"

base_packages = [
    "luci", "wifi-scripts", "luci-theme-argon", "luci-app-amlogic",
    # Explicitly select dependencies of the pinned Argon and Honk packages.
    # The feed installer runs before make defconfig resolves their dependencies.
    "wget-ssl", "v2ray-geoip", "v2ray-geosite", "honk", "luci-app-honk",
    "rtl8821ce-firmware", "kmod", "ip-full", "ethtool", "usbutils",
    # Firmware files are from ImmortalWrt; matching kernel modules are added
    # later by the Ophub packager with its exact N1 kernel release.
    "cypress-firmware-43455-sdio", "brcmfmac-nvram-43455-sdio",
    "wpad-mesh-openssl", "hostapd-common", "wpa-cli",
    "rpcd", "rpcd-mod-ucode", "bash", "blkid", "block-mount",
    "curl", "dosfstools", "e2fsprogs", "fdisk", "jq", "losetup",
    "lsblk", "parted", "perl", "pv", "uuidgen",
    "perl-http-date", "perlbase-file", "perlbase-getopt",
    "perlbase-time", "perlbase-unicode", "perlbase-utf8",
    "python3-ctypes", "python3-logging", "python3-yaml",
    "bsdtar", "pigz", "nano", "vim", "attr", "btrfs-progs",
    "chattr", "f2fs-tools", "f2fsck", "mkf2fs", "xfs-fsck",
    "xfs-mkfs", "acpid", "coremark", "coreutils-base64",
    "coreutils-dd", "coreutils-df", "coreutils-nohup",
    "coreutils-tail", "coreutils-timeout", "coreutils-touch",
    "coreutils-tr", "coreutils-truncate", "gawk", "getopt",
    "lm-sensors", "zoneinfo-america", "zoneinfo-asia",
    "zoneinfo-core", "zoneinfo-europe",
]


if "--verify" in sys.argv:
    enabled = set((root / ".config").read_text().splitlines())
    required = selection.read_text().split()
    required += base_packages + [
        "luci-i18n-base-zh-cn",
        "dnsmasq",
    ]
    missing = [
        package for package in required
        if f"CONFIG_PACKAGE_{package}=y" not in enabled
    ]
    required_modules = {
        "brcmfmac", "rtw88_8821cu", "cdc_ether", "cdc_ncm",
        "r8152", "ax88179_178a", "rndis_host",
    }
    module_file = Path("files/etc/modules.d/90-n1-network")
    configured_modules = set(module_file.read_text().split())
    missing_modules = sorted(required_modules - configured_modules)
    if missing_modules:
        raise SystemExit(
            "Ophub N1 kernel module autoload list is incomplete: "
            + ", ".join(missing_modules)
        )
    if missing:
        raise SystemExit(
            "软件包不存在或依赖不满足：" + ", ".join(missing)
        )
    print("Required packages are enabled.")
    raise SystemExit(0)

# Honk is a required feature, not an optional/guessed package selection.
packages = ["honk", "luci-app-honk"]

info.mkdir(exist_ok=True)
selection.write_text("\n".join(packages) + "\n")

config = [
    "CONFIG_TARGET_armsr=y",
    "CONFIG_TARGET_armsr_armv8=y",
    "CONFIG_TARGET_armsr_armv8_DEVICE_generic=y",
    "CONFIG_TARGET_ROOTFS_TARGZ=y",
    "# CONFIG_TARGET_ROOTFS_EXT4FS is not set",
    "# CONFIG_TARGET_ROOTFS_SQUASHFS is not set",
    "CONFIG_DEVEL=y",
    "CONFIG_CCACHE=y",
    f'CONFIG_CCACHE_DIR="{(root / ".ccache").resolve()}"',
    "CONFIG_PACKAGE_luci=y",
    "CONFIG_PACKAGE_luci-i18n-base-zh-cn=y",
    "CONFIG_PACKAGE_wpad-mesh-openssl=y",
    "CONFIG_DRIVER_11AC_SUPPORT=y",
    "# CONFIG_PACKAGE_wpad-basic-mbedtls is not set",
    "# CONFIG_PACKAGE_wpad-basic-openssl is not set",
    "# CONFIG_PACKAGE_wpad-basic-wolfssl is not set",
    "# CONFIG_PACKAGE_wpad-mini is not set",
    "CONFIG_PACKAGE_iw=y",
    "CONFIG_PACKAGE_iwinfo=y",
    "CONFIG_PACKAGE_wireless-regdb=y",
    "CONFIG_PACKAGE_dnsmasq=y",
    "# CONFIG_PACKAGE_dnsmasq-full is not set",
    "CONFIG_PACKAGE_firewall4=y",
    "CONFIG_PACKAGE_ca-bundle=y",
]

config += [f"CONFIG_PACKAGE_{package}=y" for package in base_packages]
config += [f"CONFIG_PACKAGE_{package}=y" for package in packages]
(root / ".config").write_text("\n".join(config) + "\n")