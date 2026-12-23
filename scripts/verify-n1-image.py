#!/usr/bin/env python3
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

output = Path(os.environ["PACKAGED_OUTPUTPATH"])
series = os.environ.get("N1_KERNEL_SERIES", "6.18.y")
images = [
    p for p in output.iterdir()
    if p.is_file() and p.name.endswith((".img.gz", ".img.xz", ".img"))
]
if len(images) != 1:
    raise SystemExit(f"Expected exactly one N1 image, found: {[p.name for p in images]}")
source = images[0]


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


with tempfile.TemporaryDirectory(prefix="n1-image-check-") as tmp:
    tmp = Path(tmp)
    raw = tmp / "n1.img"
    if source.name.endswith(".img.gz"):
        with source.open("rb") as inp, raw.open("wb") as out:
            run(["gzip", "-dc"], stdin=inp, stdout=out)
    elif source.name.endswith(".img.xz"):
        with source.open("rb") as inp, raw.open("wb") as out:
            run(["xz", "-dc"], stdin=inp, stdout=out)
    else:
        shutil.copy2(source, raw)

    loop = subprocess.check_output(
        ["losetup", "--find", "--show", "--partscan", str(raw)],
        text=True,
    ).strip()
    mountpoint = tmp / "rootfs"
    mountpoint.mkdir()
    mounted = False
    try:
        run(["udevadm", "settle"])
        partition = Path(loop + "p2")
        for _ in range(30):
            if partition.exists():
                break
            time.sleep(1)
        if not partition.exists():
            raise SystemExit(f"N1 rootfs partition not found: {partition}")
        run(["mount", "-t", "btrfs", "-o", "ro", str(partition), str(mountpoint)])
        mounted = True

        release = mountpoint / "etc/ophub-release"
        if not release.is_file():
            raise SystemExit("Final image is missing /etc/ophub-release")
        release_text = release.read_text(errors="replace")
        if "KERNEL_TAGS='flippy'" not in release_text:
            raise SystemExit("Final image does not use the project-built N1 kernel")
        kernel_line = next(
            (line for line in release_text.splitlines()
             if line.startswith("KERNEL_VERSION=")),
            "",
        )
        expected_prefix = series.replace(".y", ".")
        if expected_prefix not in kernel_line:
            raise SystemExit(
                f"Kernel series mismatch: expected {series}, got {kernel_line}"
            )

        modules_root = mountpoint / "lib/modules"
        if not modules_root.is_dir():
            raise SystemExit("Final image has no /lib/modules from Ophub")

        # Ensure CDC-NCM is loaded automatically on boot for AX88179A devices
        # that expose their active USB interface as CDC-NCM (class 02/0d).
        autoload_file = mountpoint / "etc/modules.d/usb-net-cdc-ncm"
        if not autoload_file.is_file():
            raise SystemExit("Final image is missing CDC-NCM boot autoload configuration")
        autoload_modules = autoload_file.read_text(errors="replace").split()
        if "cdc_ncm" not in autoload_modules:
            raise SystemExit("CDC-NCM boot autoload configuration does not contain cdc_ncm")

        module_files = set()
        builtin_text = ""
        for current, dirs, files in os.walk(modules_root):
            for name in files:
                if ".ko" in name:
                    module_files.add(name.split(".ko", 1)[0])
                if name == "modules.builtin":
                    builtin_text += (Path(current) / name).read_text(errors="ignore")

        # Broad USB Ethernet / USB tethering support. These modules must come
        # from the project-built N1 kernel archive, never ImmortalWrt kmods.
        expected_modules = (
            # N1 onboard Wi-Fi and the existing USB Wi-Fi adapter.
            "brcmfmac", "brcmutil", "cfg80211", "mac80211",
            "rtw88_8821cu", "rtl8xxxu",
            # USB networking core and common Ethernet adapters.
            "usbnet", "mii", "r8152", "rtl8150", "asix",
            "ax88179_178a", "smsc95xx", "lan78xx",
            "dm9601", "gl620a",
            # USB Ethernet class devices and phone tethering.
            "cdc_ether", "cdc_subset", "cdc_eem",
            "rndis_host", "cdc_ncm", "cdc_mbim",
        )
        missing = [
            module for module in expected_modules
            if module not in module_files and module not in builtin_text
        ]
        if missing:
            raise SystemExit(
                "Ophub kernel module archive is missing required drivers: "
                + ", ".join(missing)
            )

        firmware = mountpoint / "lib/firmware/brcm"
        required_firmware = (
            "brcmfmac43455-sdio.phicomm,n1.bin",
            "brcmfmac43455-sdio.phicomm,n1.clm_blob",
            "brcmfmac43455-sdio.phicomm,n1.txt",
        )
        missing_firmware = [
            name for name in required_firmware
            if not (firmware / name).is_file() or (firmware / name).stat().st_size == 0
        ]
        if missing_firmware:
            raise SystemExit("Missing N1 firmware files: " + ", ".join(missing_firmware))

        nvram = (firmware / "brcmfmac43455-sdio.phicomm,n1.txt").read_text()
        for value in ("boardflags3=0x44200100", "pa2ga0=-129,6525,-718"):
            if value not in nvram:
                raise SystemExit(f"N1 NVRAM calibration missing: {value}")

        print(f"Verified final N1 image: {source.name}")
        print(f"Project-built N1 kernel: {kernel_line}")
        print("Required N1 Wi-Fi, broad USB Ethernet/tethering modules and BCM43455 firmware are present.")
    finally:
        if mounted:
            subprocess.run(["umount", str(mountpoint)], check=False)
        subprocess.run(["losetup", "-d", loop], check=False)
