#!/usr/bin/env python3
from hashlib import sha1
from pathlib import Path
from urllib.request import urlopen

REVISION = "a0edf6d76599776e2c563092b3eb38fe5f89b155"
BASE_URL = (
    "https://raw.githubusercontent.com/unifreq/openwrt_packit/"
    + REVISION + "/files/firmware/brcm/"
)
FILES = {
    "brcmfmac43455-sdio.bin": "dcb959c895f30c553092fa942f50bb95be382ad3",
    "brcmfmac43455-sdio.clm_blob": "f44acd59f29ace489d706982d76e2f15bb97fb57",
    "brcmfmac43455-sdio.phicomm,n1.txt": "3b517e937f73a894940ca0f8b626157d4abc8576",
}


def git_blob_sha1(data: bytes) -> str:
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return sha1(header + data).hexdigest()


destination = Path("files/lib/firmware/brcm")
destination.mkdir(parents=True, exist_ok=True)
downloaded = {}

for filename, expected_sha in FILES.items():
    url = BASE_URL + filename.replace(",", "%2C")
    with urlopen(url, timeout=60) as response:
        data = response.read()
    actual_sha = git_blob_sha1(data)
    if actual_sha != expected_sha:
        raise SystemExit(
            f"Firmware integrity check failed for {filename}: "
            f"{actual_sha} != {expected_sha}"
        )
    downloaded[filename] = data
    (destination / filename).write_bytes(data)
    print(f"Verified {filename}: {len(data)} bytes, git-blob {actual_sha}")

nvram = downloaded["brcmfmac43455-sdio.phicomm,n1.txt"]
(destination / "brcmfmac43455-sdio.txt").write_bytes(nvram)
(destination / "brcmfmac43455-sdio.phicomm,n1.bin").write_bytes(
    downloaded["brcmfmac43455-sdio.bin"]
)
(destination / "brcmfmac43455-sdio.phicomm,n1.clm_blob").write_bytes(
    downloaded["brcmfmac43455-sdio.clm_blob"]
)

text = nvram.decode("ascii")
for required in (
    "boardflags3=0x44200100",
    "pa2ga0=-129,6525,-718",
    "pa5ga0=-185,6836,-815,-186,6838,-815,-184,6859,-815,-184,6882,-818",
):
    if required not in text:
        raise SystemExit(f"N1 NVRAM calibration value missing: {required}")

print("N1 BCM43455 firmware, NVRAM and CLM installed and verified.")
