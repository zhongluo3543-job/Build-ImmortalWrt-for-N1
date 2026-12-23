# N1 ImmortalWrt 25.12

用于斐讯 N1 / Amlogic S905D 的主路由构建项目。

## 使用

1. 把压缩包里的内容上传到 GitHub 仓库根目录。
   必须包含隐藏目录 `.github`。
2. 打开 Actions → Build ImmortalWrt for N1 → Run workflow。
3. 检查 source_ref 是否为 ImmortalWrt 官方实际存在的 25.12 分支或标签。
   默认填写 openwrt-25.12；如官方名称不同，请填写实际名称。
   项目不会静默回退到其他版本。
4. honk_package 留空时检测唯一的 LuCI 插件。
   若检测到多个插件，按日志填写需要的实际包名，空格分隔。
5. 成功后在 Releases 下载镜像与 SHA256SUMS。

如果仓库或组织禁用了 Actions 的写权限，需要在仓库设置中允许
工作流写入仓库内容，否则 Releases 发布步骤会失败。

## 标准构建流程

工作流：Actions → Build ImmortalWrt for N1 → Run workflow。

默认执行完整构建，按顺序完成：
1. 检查 N1 内核补丁能否干净应用到当前 unifreq/linux-6.18.y 主线源码；检查失败立即停止。
2. 编译 N1 专用 Flippy 内核，并检查内核构建状态。
3. 编译 ImmortalWrt ARM64 rootfs，收集配置、源码版本、软件包清单和构建日志。
4. 将本次构建的内核包与 rootfs 组合成 N1 镜像。
5. 挂载最终镜像，验证内核系列、驱动模块、USB 网卡支持和 N1 无线固件。
6. 生成 SHA256SUMS，上传 Actions artifact，并发布 GitHub Release。

手动运行参数：
- `source_ref`：ImmortalWrt 源码分支/标签，默认 `openwrt-25.12`。
- `honk_package`：需要时填写实际 Honk LuCI 包名；留空自动检测唯一候选。
- `kernel`：N1 内核系列，默认 `6.18.y`。
- `rootfs_run_id`：正常完整构建必须留空。只有在 rootfs 已经成功构建、且只想重新编译内核并重新打包时，才填写之前成功运行的 Actions Run ID。

快速重打包模式会复用指定运行的 rootfs，不会重新编译 ImmortalWrt 软件包；它仍会重新构建 N1 内核并重新执行镜像验证。不要把失败运行或缺少 `n1-rootfs`、`n1-build-info` artifacts 的运行 ID 填进去。

内核补丁验证是强制步骤。即使上游构建脚本把补丁应用失败当作警告，前置检查也会阻止工作流继续，避免出现“Actions 成功但补丁未进入内核”的假成功。

## 默认网络

- 板载 eth0：LAN，192.168.3.1。
- AX88179：WAN，DHCP 自动获取地址。
- LAN DHCP：192.168.3.100—199。
- 仅提供基础 IPv4 NAT 主路由配置。
- 默认安装 wifi-scripts，提供完整的无线配置管理脚本。
- 默认安装 Argon 主题，并设置为 LuCI 默认主题。
- 默认集成 Ophub Amlogic Service（luci-app-amlogic），提供 eMMC 安装、固件/内核更新及配置备份恢复功能。
- Amlogic Service 的固件更新源指向本项目 GitHub Releases（标签前缀 n1-、文件后缀 .img.gz）；内核更新源指向 ophub/kernel 的 kernel_flippy。
- N1 打包默认使用 Flippy 内核 6.18.y 系列，并自动选择 kernel_flippy 中该系列的最新版本；可在手动运行工作流时改选其他系列。
- 不预置无线名称与密码，首次启动后通过 LuCI 配置。
- 上级网络不能与 LAN 使用同一个网段。
- PPPoE 不在本项目的默认上网配置中。

## small-package feed

构建时注册并更新 `kenzok8/small-package` feed。为避免 OpenWrt 25.12 对整个 feed 执行 `install -a` 时引入大量无关软件包及 Kconfig 循环依赖，工作流只安装 `.config` 实际选择的软件包及其依赖；未选择的软件包不会参与编译。

## honk

来源：https://github.com/kenzok8/openwrt-honk

检测脚本只负责选择包，不假定第三方仓库的软件包结构。
若该仓库还依赖其他软件源，必须根据其说明补充 feeds 或软件包。
构建阶段会检查选定包是否进入最终配置。
不会预置订阅、账号、节点或第三方服务凭据。

## DNS 离线缓存

dnsmasq 缓存最多 10000 条记录。
记录过期后最多继续使用 86400 秒，并尝试刷新。

缓存位于内存，重启后消失。
未查询过的域名不能离线解析。
DNS 缓存无法让已经断开的互联网恢复连接。
若 honk 接管 DNS，需要保证其转发链路仍使用该 dnsmasq 实例。

## N1 板载无线与 Ophub 内核

本项目使用 ImmortalWrt 的 armsr/armv8 根文件系统，再由
`ophub/amlogic-s9xxx-openwrt` 打包为 N1 镜像。最终内核与
`/lib/modules` 均来自同一份 `ophub/kernel` 发布包，默认选择
`kernel_flippy`（Flippy 大佬维护的稳定主线内核），系列为 `6.18.y`，
自动跟随该系列最新版本。

### BCM43455 SDIO 固件移植

LEDE 的 `brcmfmac-firmware-43455-sdio-phicomm-n1` 包提供了 N1 固件文件名映射，
但其 N1 NVRAM 链接实际指向 Raspberry Pi 4 Model B 的 NVRAM，并非 N1 专用校准表。
本项目改用 `unifreq/openwrt_packit` 中的 N1 专用
`brcmfmac43455-sdio.phicomm,n1.txt`，同时配套同一来源的 BCM43455
`.bin` 固件和 `.clm_blob` 信道限制数据库。下载固定到已验证的源码提交，
并校验 Git blob SHA-1，避免上游文件意外变化。

文件安装到 `/lib/firmware/brcm/`，同时提供驱动可识别的 N1 专用文件名。
首次启动时根据板载 eth0 MAC 地址调整 NVRAM 中的 Wi-Fi MAC（减 1），
避免不同 N1 设备使用同一默认 MAC。工作流会检查固件文件和关键 NVRAM 校准字段。

### 内核模块与 ABI

**不再在 ImmortalWrt 根文件系统中编译/安装任何硬件 kmod。**
Ophub 打包器会先清空 rootfs 原有的 `/lib/modules`，再从所选 Flippy
内核发布包中提取匹配版本的模块。因此板载 `brcmfmac`、USB 网卡驱动、
RTL8811CU/RTL8821CU 相关模块必须由该 Ophub 内核包提供，不能混用
ImmortalWrt 编译出来的 kmod。

打包后验证步骤会挂载最终 N1 镜像，检查：
- Ophub 内核标签为 `flippy`，版本属于工作流选择的内核系列；
- `brcmfmac`、`brcmutil`、`cfg80211`、`mac80211`；
- `rtw88_8821cu`、`rtl8xxxu`、`ax88179_178a`、`cdc_ether`、`r8152`；
- N1 专用 BCM43455 `.bin`、NVRAM `.txt` 和 `.clm_blob`。

任一关键模块或固件缺失，工作流会停止，不发布不完整镜像。
这项检查验证的是镜像内模块与固件齐备；仍需 N1 实机确认无线能正常发射、
2.4GHz/5GHz 频段和信道符合实际地区要求。

启动后通过 SSH 执行 `n1-check` 查看内核、驱动、固件、无线 PHY 和监管域。
如果有无线 PHY 但没有 `/etc/config/wireless`，可以执行 `wifi config`，
然后在 LuCI 设置实际使用地区、SSID 和密码。项目不强制写入国家码，
请按设备实际使用国家/地区设置。

## 额外维护与网络诊断工具

吸收其他构建项目中实用且不接管代理/DNS 的工具：`htop`、
`iperf3`、`tcpdump` 和 `ethtool`。不默认安装 Nikki、PassWall、
OpenClash、v2rayA 或 MosDNS，避免与 Honk、dnsmasq 和防火墙规则重复接管。

## 编译时间

开启下载缓存、ccache、多核编译。
只生成 ARM64 根文件系统，只打包 N1，减少不必要的产物。
首次构建仍然需要编译工具链。

## 版本与验证状态

这是未经过实际 Actions 构建与 N1 实机测试的项目初版。
第三方打包 Action 使用 main；软件源和 honk 也会更新。
因此连续构建不保证完全一致。

正式长期使用前，建议把源码、feeds、honk 和打包 Action
固定到经过验证的提交，并记录实际可用的内核版本。

