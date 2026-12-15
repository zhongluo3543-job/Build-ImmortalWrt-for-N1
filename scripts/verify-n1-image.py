from gzip import open as gzip_open
from lzma import open as lzma_open
from pathlib import Path
import sys


def read_mbr(image: Path) -> bytes:
    name = image.name.lower()
    if name.endswith(".img.gz"):
        opener = gzip_open
    elif name.endswith(".img.xz"):
        opener = lzma_open
    elif name.endswith(".img"):
        opener = open
    else:
        raise ValueError(f"Unsupported image format: {image.name}")
    with opener(image, "rb") as stream:
        header = stream.read(512)
    if len(header) != 512:
        raise ValueError(f"Image is shorter than one sector: {image.name}")
    return header


def validate_image(image: Path) -> int:
    mbr = read_mbr(image)
    if mbr[510:512] != b"\x55\xaa":
        raise ValueError(f"Missing MBR signature: {image.name}")

    partitions = 0
    last_sector = 1
    for offset in range(446, 510, 16):
        entry = mbr[offset:offset + 16]
        partition_type = entry[4]
        start_lba = int.from_bytes(entry[8:12], "little")
        sectors = int.from_bytes(entry[12:16], "little")
        if partition_type and start_lba and sectors:
            if start_lba < last_sector:
                raise ValueError(f"Overlapping or invalid partitions: {image.name}")
            last_sector = start_lba + sectors
            partitions += 1
    if partitions < 2:
        raise ValueError(
            f"Expected boot and rootfs partitions, found {partitions}: {image.name}"
        )
    opener = gzip_open if image.name.endswith('.gz') else lzma_open if image.name.endswith('.xz') else open
    size = 0
    with opener(image, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            size += len(block)
    if size < last_sector * 512:
        raise ValueError(f"Image is truncated: {size} bytes, partitions need {last_sector * 512}")
    return partitions


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: verify-n1-image.py PACKAGED_OUTPUT_DIR")
    output = Path(sys.argv[1])
    images = sorted(
        path for path in output.iterdir()
        if path.is_file() and path.name.lower().endswith((".img", ".img.gz", ".img.xz"))
    ) if output.is_dir() else []
    if not images:
        raise SystemExit(f"No flashable image found in: {output}")

    for image in images:
        try:
            partitions = validate_image(image)
        except (OSError, ValueError) as exc:
            raise SystemExit(str(exc)) from exc
        print(f"Validated flash image: {image.name} ({partitions} MBR partitions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
