"""Pinned buildroot/feed preparation; no unrelated community package collection."""
from pathlib import Path
import json
import os
import re
import subprocess

PROJECT = Path(__file__).resolve().parents[1]
LOCK = PROJECT / "scripts/sources.json"


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, text=True)


def checkout(source, destination):
    destination = Path(destination).resolve()
    ref = source["ref"]
    if not re.fullmatch(r"[0-9a-f]{40}", ref):
        raise ValueError(f"Source must be a full commit: {ref!r}")
    if not (destination / ".git").is_dir():
        if destination.exists() and any(destination.iterdir()):
            raise RuntimeError(f"Refusing to overwrite non-git directory: {destination}")
        destination.mkdir(parents=True, exist_ok=True)
        run("git", "init", "-q", str(destination))
        run("git", "remote", "add", "origin", source["url"], cwd=destination)
    actual_url = subprocess.check_output(
        ["git", "remote", "get-url", "origin"], cwd=destination, text=True
    ).strip()
    if actual_url != source["url"]:
        raise RuntimeError(f"Unexpected origin for {destination}: {actual_url}")
    run("git", "fetch", "--no-tags", "--depth=1", "origin", ref, cwd=destination)
    run("git", "checkout", "--detach", ref, cwd=destination)
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=destination, text=True).strip()
    if actual != ref:
        raise RuntimeError(f"Wrong checkout: {destination}: {actual}")
    return actual


def prepare():
    os.umask(0o022)
    lock = json.loads(LOCK.read_text())
    sources = lock["sources"]
    revisions = {}
    for name, source in sources.items():
        if source["kind"] == "metadata":
            continue
        revisions[name] = checkout(source, PROJECT / source["path"])
        if name == "honk":
            run("git", "submodule", "update", "--init", "--recursive", "--depth=1",
                cwd=PROJECT / source["path"])
    firmware = PROJECT / "firmware"
    # src-link cannot fetch moving branches; all feed repositories above are pinned.
    # Keep feed checkouts separate from feeds/<name>, which src-link owns.
    feed_lines = []
    for name, source in sources.items():
        if source["kind"] == "feed":
            feed_lines.append(f"src-link {name} {(PROJECT / source['path']).resolve()}")
    (firmware / "feeds.conf").write_text("\n".join(feed_lines) + "\n")
    run("./scripts/feeds", "update", "-a", cwd=firmware)
    run("python3", "scripts/patch-amlogic-installer.py", cwd=PROJECT)
    info = PROJECT / "build-info"
    info.mkdir(exist_ok=True)
    (info / "sources.json").write_text(json.dumps(lock, indent=2) + "\n")
    (info / "dependencies.txt").write_text(
        "\n".join(f"{name}={ref}" for name, ref in revisions.items())
        + f"\npackager={sources['packager']['ref']}\nkernel={lock['kernel']['version']}\n"
    )
    for name in ("immortalwrt", "honk"):
        (info / f"{name}.commit").write_text(revisions[name] + "\n")


if __name__ == "__main__":
    prepare()
