# Phicomm N1 · ImmortalWrt + Honk

面向斐讯 N1（S905D）的单设备固件项目。默认 LAN `192.168.3.1/24`、Argon 主题、Honk + LuCI、N1 板载 Wi-Fi，以及指定系列 USB 网卡。只发布经过文件/内核模块离线检查的整盘 `.img.gz`，不是将 rootfs 当成刷机包。

## 固定支持范围

| 功能 | 实现 |
| --- | --- |
| Honk | 固定上游 `honk` + `luci-app-honk`，内置 GeoIP/GeoSite，不预置订阅/节点 |
| N1 Wi-Fi | BCM43455 SDIO：brcmfmac + N1 专用 NVRAM/固件 + wifi-scripts/wpad |
| USB Wi-Fi | **RTL8821CU / RTL8811CU**：最终内核 rtw88_8821cu + rtw8821c 固件 |
| USB 有线 | AX88179/178A、RTL8152/8153/8156、CDC-Ether、CDC-NCM、RNDIS |
| 网络 | eth0 为 LAN，192.168.3.1；首个受支持的 USB 有线接口作为 DHCP WAN |
| 主题 | Argon，首次启动设置为默认主题 |
| 写入设备 | Ophub S905D/N1 镜像与 Amlogic Service eMMC 安装工具；先 U 盘验证再写入 |

“8821”不是完整型号。此版本按 CU/8811CU 适配，**不承诺 8821AU/其他后缀**。请用 `lsusb` 或 `n1-check` 确认 VID:PID。支持网卡驱动不等于所有硬件修订都通过实测；AP/STA 模式、USB供电、固件加载仍需设备测试。

## 为什么重构

旧实现添加整个 small-package 集合，却只注册手写配置中的 feed 包。本地 Honk/Argon 的间接依赖因此可能缺失，直到最后 apk 装 rootfs 时才失败。现在只注册锁定版本的官方 packages/luci/routing feeds，注册它们的包元数据后由 defconfig 选择实际需要编译的包。没有无关 small-package 集合，也不再猜测 Honk 包名。

旧流程还把 armsr 编译的网络 kmod 与另一套最终 N1 内核混为一谈。现在明确区分：

1. **ImmortalWrt buildroot** 构建用户态 rootfs。Honk/firewall4 仍可能通过依赖构建临时 kmod；它们不是最终 N1 驱动。
2. **固定 Ophub 内核包** 提供最终内核、N1 DTB 和全部匹配模块。打包器删除临时 rootfs 的 `/lib/modules/*`，整体换为这套模块。
3. 校验实际内核包中的 BPF/BTF/SDIO/DWMAC 配置、Wi-Fi/USB/防火墙/Honk 模块及依赖链；每个模块核对 vermagic。
4. 在最终镜像仍挂载时核对全部模块 SHA256、实际 firmware、Honk/Argon 文件、N1 DTB、安装工具。失败即终止，禁止发布。

不能从 ImmortalWrt 软件源随意安装/升级 kmod 来替代 Ophub 模块：包管理器记录不代表它和运行内核 ABI 兼容。不要强制加载不同内核的模块。修改内核时必须更新锁文件、整个内核/模块/DTB，并重新验证。

## 构建

在 **Actions → Build ImmortalWrt for N1 → Run workflow** 选择本重构分支：

- `build_jobs`：默认 2。
- `publish_release`：手动构建默认 false，验收后可启用发布。
- PR 仅执行离线测试，**不是完整固件构建**。
- main 上的代码推送经测试后构建，成功后发布。

分支、第三方组件、官方 feeds、资源仓库、具体内核资产及 SHA256 集中在 `scripts/sources.json`。不再提供随意选择不兼容源码/内核的输入。更新时修改锁文件并进行完整构建。打包资源也从锁定提交准备，不在打包过程中偷偷拉取 moving main。

## 项目结构

- `scripts/prepare.py`：精确提交检出 buildroot/feeds/Honk/Argon/Amlogic，执行安装工具安全补丁。
- `scripts/configure.py`：固定所需用户态软件包及前置配置验证。
- `scripts/install-selected-feeds.py`：官方 feeds 元数据注册（不等于编译所有包）。
- `scripts/build.py`：简洁实时进度、保留完整日志与真实退出码；不会因为命令中含 `echo ERROR:` 就当实际报错显示。
- `scripts/collect-rootfs.py`：检查并收集用户态 rootfs。
- `scripts/package.py`：锁定资源与内核包打包，保留标准 iw/nl80211 无线用户态。
- `scripts/verify-kernel.py`：真实内核资产 BTF/BPF/驱动/依赖/vermagic 审核。
- `scripts/verify-rootfs.py`：最终挂载镜像的模块哈希/固件/用户态/安装工具门禁。
- `scripts/verify-n1-image.py`：整盘镜像分区表和长度检查。
- `tests/`：不需要编译完整固件的回归测试。

## 产物

- `n1-rootfs`：仅中间用户态根文件系统，**不能直接刷入 N1**。
- `n1-build-info`：全部 compile/download 日志、配置、锁文件、内核审核报告。
- `n1-release-bundle`：最终镜像、SHA256SUMS、源码/内核记录、镜像审核结果。

下载最终 `*s905d*.img.gz` 并核对 SHA256，先写入 U 盘，按 N1 的 USB 启动要求从 U 盘启动。不要向正在运行的 eMMC 原始设备执行 dd。

## 首次启动与安装

1. N1 板载网口连接电脑，访问 `192.168.3.1`，先设置管理员密码。上级网络不能同为 192.168.3.0/24。
2. 默认不预置无线 SSID/密码、订阅或第三方账号，登录 LuCI 后配置。
3. USB 有线自动选第一个受支持接口作为 WAN，不覆盖仍存在的已绑定接口；多 USB WAN/自定义 LAN 布局需自行在 LuCI 调整。
4. SSH 执行 `n1-check`，确认 BTF、模块、两个 Wi-Fi PHY（插CU网卡时）、WAN DHCP；按需 `wifi config` 后在 LuCI 启用无线。
5. 配置 Honk 并测试实际 TCP/UDP/DNS 数据流，不能只看进程存在。
6. **备份原系统及重要数据**。U 盘启动和全部硬件验证通过后，再在“系统 → Amlogic Service → 安装 OpenWrt”中确认 N1 型号并安装到 eMMC。此操作会改写设备存储，由用户在设备上确认执行。

N1 的 Android 引导/USB 启动是否已准备就绪取决于设备现状；本项目不自动修改其引导。镜像离线检查不能保证未解锁/未准备 USB 启动的设备直接启动。

## 验证边界

本项目的门禁只覆盖构建、资源完整性、模块一致性和镜像文件结构，**不能代替 N1 实机验收**。只有看到相应 Actions 完整成功以及用户的 Wi-Fi/USB/Honk/eMMC 实测，才能宣称这些场景实际通过；不把 Python 单测通过称为固件编译成功。
