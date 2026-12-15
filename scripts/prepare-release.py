from pathlib import Path
import hashlib
import os
import shutil


def main():
    output = os.environ.get("PACKAGED_OUTPUTPATH")
    if not output:
        marker = Path("build-info/packaged-output-path")
        if not marker.is_file():
            raise SystemExit("PACKAGED_OUTPUTPATH is not set and no local package marker exists")
        output = marker.read_text().strip()
    source = Path(output)
    images = sorted(p for p in source.iterdir() if p.name.endswith((".img", ".img.gz", ".img.xz")))
    if not images or not Path("build-info/image-validation.txt").is_file():
        raise SystemExit("No validated N1 image; refusing release")
    destination = Path("release")
    destination.mkdir(exist_ok=True)
    checksums = []
    for image in images:
        target = destination / image.name
        shutil.copy2(image, target)
        digest = hashlib.sha256()
        with target.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        checksums.append(f"{digest.hexdigest()}  {target.name}")
    (destination / "SHA256SUMS").write_text("\n".join(checksums) + "\n")
    for name in ("sources.json", "dependencies.txt", "firmware.config", "kernel-asset.json",
                 "image-validation.txt", "honk-packages.txt"):
        shutil.copy2(Path("build-info") / name, destination / name)


if __name__ == "__main__":
    main()
