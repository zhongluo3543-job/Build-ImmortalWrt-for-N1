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

## 默认网络

- 板载 eth0：LAN，192.168.3.1。
- AX88179：WAN，DHCP 自动获取地址。
- LAN DHCP：192.168.10.100—199。
- 仅提供基础 IPv4 NAT 主路由配置。
- 默认安装 wifi-scripts，提供完整的无线配置管理脚本。
- 默认安装 Argon 主题，并设置为 LuCI 默认主题。
- 默认集成 Ophub Amlogic Service（luci-app-amlogic），提供 eMMC 安装、固件/内核更新及配置备份恢复功能。
- Amlogic Service 的固件更新源指向本项目 GitHub Releases（标签前缀 n1-、文件后缀 .img.gz）；内核更新源指向 ophub/kernel 的 kernel_stable。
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

## N1 内核与网卡驱动

本项目使用 ImmortalWrt 的 armsr/armv8 根文件系统，
再由 ophub/amlogic-s9xxx-openwrt 使用 `ophub/kernel` 提供的内核打包为 N1 镜像。

编译配置中已明确选择：
- 内置 BCM43455 SDIO：`kmod-brcmfmac`、`CONFIG_BRCMFMAC_SDIO=y`、
  `cypress-firmware-43455-sdio`、`brcmfmac-nvram-43455-sdio`。
- USB 网卡通用层、CDC-Ether/NCM、ASIX AX88179、Realtek RTL8152 内核包。
- USB 无线网卡：`kmod-rtw88-8821cu`（覆盖 RTL8811CU/RTL8821CU 系列）及 `kmod-rtl8xxxu`。
- N1 板载 Meson DWMAC 有线控制器由最终 Amlogic 内核提供。

**重要限制：**这些 kmod 在 ImmortalWrt 根文件系统构建时选择和编译，
而最终启动内核来自独立的 `ophub/kernel`。两边的内核版本/ABI 必须一致；
仅在根文件系统配置中选择 kmod，并不能自动保证它们能被 Ophub 内核加载。
因此构建后还必须核对最终镜像的 `uname -r`、模块 vermagic 和驱动文件。

本项目当前还没有在最终 N1 镜像中验证所有驱动的 ABI 匹配。
RTL8811CU（USB Wi-Fi）驱动也需要由最终内核/匹配模块另行提供；
它不是 N1 板载 BCM43455 SDIO 驱动。

启动后通过 SSH 执行：
    n1-check

如果有无线 PHY 但没有 /etc/config/wireless，可以执行：
    wifi config

然后在 LuCI 配置无线。
网卡能连接上级 Wi-Fi，不等于支持稳定运行 AP；
以 iw phy 列出的接口模式及实机测试为准。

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

