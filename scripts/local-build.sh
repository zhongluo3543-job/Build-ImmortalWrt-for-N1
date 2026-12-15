#!/usr/bin/env bash
set -euo pipefail
umask 022
cd "$(dirname "${BASH_SOURCE[0]}")/.."

python3 scripts/prepare.py
python3 scripts/configure.py
(
  cd firmware
  python3 ../scripts/install-selected-feeds.py
  make defconfig
)
python3 scripts/configure.py --verify
python3 scripts/build.py download
python3 scripts/build.py compile
python3 scripts/collect-rootfs.py
python3 scripts/package.py
python3 scripts/prepare-release.py

echo
printf '本地构建完成。最终镜像和校验文件位于: %s\n' "$PWD/release"
