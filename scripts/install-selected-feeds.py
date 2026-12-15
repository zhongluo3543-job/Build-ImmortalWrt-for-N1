"""Install metadata from the small, explicitly pinned official feed set.

Local packages (Honk/Argon/Amlogic) are not feeds: intersecting .config with
`feeds list` misses their transitive dependencies. Register all packages from
these official feeds, then make defconfig selects only the required packages.
No small-package feed and no forced overrides of local package sources.
"""
from pathlib import Path
import subprocess


def main():
    config = Path("feeds.conf")
    if not config.is_file():
        raise SystemExit("Run scripts/prepare.py before installing feeds")
    feeds = []
    for line in config.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fields = line.split()
        if len(fields) != 3 or fields[0] != "src-link":
            raise SystemExit(f"Unexpected unlocked feed: {line}")
        feeds.append(fields[1])
    if set(feeds) != {"packages", "luci", "routing"} or len(feeds) != 3:
        raise SystemExit(f"Unexpected feed set: {feeds}")
    subprocess.run(["./scripts/feeds", "install", "-a"], check=True)
    print("Official feed metadata registered; defconfig selects build packages.")


if __name__ == "__main__":
    main()
