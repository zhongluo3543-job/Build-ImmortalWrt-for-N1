"""Audit the actual locked Ophub bundle, not a different branch's config."""
from pathlib import Path
import hashlib
import json
import re
import tarfile

PROJECT = Path(__file__).resolve().parents[1]
REQUIRED_MODULES = {
    "brcmfmac", "brcmutil", "cfg80211", "mac80211", "rtw88_core",
    "rtw88_usb", "rtw88_8821c", "rtw88_8821cu", "r8152", "usbnet",
    "ax88179_178a", "cdc_ether", "cdc_ncm", "rndis_host",
    "sch_ingress", "cls_bpf", "act_bpf", "veth", "nft_queue",
    "nfnetlink_queue", "nf_tables", "nf_conntrack", "nf_nat",
}
REQUIRED_CONFIG = {
    "CONFIG_BPF", "CONFIG_BPF_SYSCALL", "CONFIG_BPF_JIT", "CONFIG_CGROUPS",
    "CONFIG_CGROUP_BPF", "CONFIG_NET_CLS_ACT", "CONFIG_DEBUG_INFO_BTF",
    "CONFIG_BRCMFMAC_SDIO", "CONFIG_STMMAC_ETH", "CONFIG_DWMAC_MESON",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def modinfo(data):
    result = {}
    for key, value in re.findall(rb"(?:^|\x00)(vermagic|depends|firmware)=([^\x00]*)", data):
        result.setdefault(key.decode(), []).append(value.decode())
    return result


def audit_bundle(directory):
    directory = Path(directory)
    boots = list(directory.glob("boot-*.tar.gz"))
    modules = list(directory.glob("modules-*.tar.gz"))
    dtbs = list(directory.glob("dtb-amlogic-*.tar.gz"))
    if any(len(items) != 1 for items in (boots, modules, dtbs)):
        raise ValueError("Expected exactly one boot/modules/Amlogic-DTB archive")
    release = boots[0].name.removeprefix("boot-").removesuffix(".tar.gz")
    with tarfile.open(boots[0]) as archive:
        config_member = next(m for m in archive if m.name.lstrip("./") == f"config-{release}")
        config_text = archive.extractfile(config_member).read().decode()
    config = set(config_text.splitlines())
    missing = sorted(key for key in REQUIRED_CONFIG if key + "=y" not in config)
    if missing:
        raise ValueError(f"Final kernel lacks required Honk/N1 capabilities: {missing}")
    with tarfile.open(dtbs[0]) as archive:
        if not any(m.name.endswith("meson-gxl-s905d-phicomm-n1.dtb") for m in archive):
            raise ValueError("Missing Phicomm N1 device tree")
    index = {}
    builtin = set()
    with tarfile.open(modules[0]) as archive:
        for member in archive:
            if member.isfile() and member.name.endswith(".ko"):
                data = archive.extractfile(member).read()
                name = Path(member.name).stem.replace("-", "_")
                values = modinfo(data)
                version = values.get("vermagic", [""])[0].split()
                if not version or version[0] != release:
                    raise ValueError(f"Wrong module vermagic: {member.name}: {version}")
                index[name] = {"sha256": sha256(data), "depends": values.get("depends", [""])[0].split(",")}
            elif member.name.endswith("/modules.builtin"):
                builtin = {Path(line).stem.replace("-", "_") for line in archive.extractfile(member).read().decode().splitlines()}
    missing = REQUIRED_MODULES - index.keys() - builtin
    if missing:
        raise ValueError(f"Kernel bundle lacks modules: {sorted(missing)}")
    for name, record in index.items():
        for dependency in filter(None, record["depends"]):
            if dependency.replace("-", "_") not in index and dependency.replace("-", "_") not in builtin:
                raise ValueError(f"Missing module dependency: {name} -> {dependency}")
    return {"release": release, "modules": index, "builtin": sorted(builtin), "config": sorted(REQUIRED_CONFIG)}


def main():
    lock = json.loads((PROJECT / "scripts/sources.json").read_text())
    directory = PROJECT / ".sources/packager/make-openwrt/kernel/stable" / lock["kernel"]["version"]
    record = audit_bundle(directory)
    output = PROJECT / "build-info/kernel-audit.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(record, indent=2) + "\n")
    print(f"Kernel audit passed: {record['release']}, {len(record['modules'])} matching modules; N1/CU/Honk BTF checked")


if __name__ == "__main__":
    main()
