from pathlib import Path
import re
import subprocess

config = Path(".config")
if not config.is_file():
    raise SystemExit("firmware/.config 不存在；请先运行 scripts/configure.py")

enabled = {
    match.group(1)
    for line in config.read_text().splitlines()
    if (match := re.match(r"^CONFIG_PACKAGE_(.+)=y$", line))
}

result = subprocess.run(
    ["./scripts/feeds", "list"],
    check=True,
    text=True,
    stdout=subprocess.PIPE,
)
available = set()
for line in result.stdout.splitlines():
    if not line or line.startswith("TARGET:"):
        continue
    name = line.split(None, 1)[0]
    if re.fullmatch(r"[A-Za-z0-9_.+-]+", name):
        available.add(name)

selected = sorted(enabled & available)
if selected:
    print("只安装 .config 实际选择的 feed 软件包及其依赖：")
    print(" ".join(selected))
    subprocess.run(["./scripts/feeds", "install", *selected], check=True)
else:
    print("当前配置没有选择需要从 feeds 安装的软件包。")

print(f"Feed packages installed: {len(selected)}")
