from pathlib import Path
import os
import re
import sys

root = Path("firmware")
info = Path("build-info")
selection = info / "honk-packages.txt"

base_packages = [
    "luci", "wifi-scripts", "luci-theme-argon", "luci-app-amlogic",
    # Wireless userspace only. Kernel modules come from the exact Ophub Flippy kernel archive.
    "iw", "iwinfo", "wireless-regdb",
    "wpad-mesh-openssl", "hostapd-common", "wpa-cli",
    # Useful maintenance and network diagnostics absorbed from the other builds.
    "htop", "iperf3", "tcpdump", "ethtool",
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
    # Explicitly install feed packages required by custom Honk and Argon Makefiles.
    # Feed dependencies are not copied into package/ unless selected for feed install.
    "v2ray-geoip", "v2ray-geosite", "wget-ssl",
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
    forbidden_kmods = (
        "kmod-brcmfmac",
        "kmod-usb-net",
        "kmod-usb-net-cdc-ether",
        "kmod-usb-net-cdc-ncm",
        "kmod-usb-net-asix-ax88179",
        "kmod-usb-net-rtl8152",
        "kmod-rtw88-8821cu",
        "kmod-rtl8xxxu",
    )
    for package in forbidden_kmods:
        if f"CONFIG_PACKAGE_{package}=y" in enabled:
            missing.append(f"{package} must come from the Ophub kernel, not ImmortalWrt")
    if missing:
        raise SystemExit(
            "软件包不存在或依赖不满足：" + ", ".join(missing)
        )
    print("Required packages are enabled.")
    raise SystemExit(0)

requested = os.environ.get("HONK_PACKAGE", "").split()

if requested:
    packages = requested
else:
    candidates = set()
    for makefile in (root / "package/community-honk").rglob("Makefile"):
        if ".git" in makefile.parts:
            continue
        text = makefile.read_text(errors="replace")
        if (
            makefile.parent.name.startswith("luci-app-")
            and "luci.mk" in text
        ):
            candidates.add(makefile.parent.name)
        candidates.update(re.findall(
            r"^\s*define\s+Package/(luci-app-[A-Za-z0-9_.+-]+)\s*$",
            text,
            re.MULTILINE,
        ))

    if len(candidates) != 1:
        raise SystemExit(
            "无法自动确定 honk 包名。检测结果："
            + (", ".join(sorted(candidates)) or "未找到 LuCI 软件包")
            + "\n请在工作流 honk_package 输入实际包名。"
            + "\n如果该仓库是软件包集合，可以输入多个包名，用空格分隔。"
            + "\n如果没有 OpenWrt Makefile，需要另外添加打包文件。"
        )
    packages = sorted(candidates)

for package in packages:
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", package):
        raise SystemExit(f"非法软件包名称：{package}")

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
