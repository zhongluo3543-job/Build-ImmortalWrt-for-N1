# N1 ImmortalWrt 25.12

用于斐讯 N1 / Amlogic S905D 的主路由构建项目。

## 使用

1. 把项目内容上传到 GitHub 仓库根目录，必须包含隐藏目录 `.github`。
2. 创建 Pull Request 时，命中工作流路径的变更只执行轻量验证，不会启动耗时的完整固件编译。
3. 合并到 `main` 后，涉及 `.github/workflows/**`、`scripts/**`、`files/**` 或 `RELEASE-NOTES.md` 的推送会启动完整构建；也可以在 **Actions → Build ImmortalWrt for N1 → Run workflow** 手动启动。
4. 检查 `source_ref` 是否为 ImmortalWrt 官方实际存在的 25.12 分支、标签或提交。默认值为 `openwrt-25.12`，项目不会静默回退到其他版本。
5. `honk_package` 留空时会检测唯一的 LuCI 插件。若检测到多个插件，按日志填写实际包名，多个包名之间使用空格分隔。
6. 构建成功后，在 **Releases** 下载镜像和 `SHA256SUMS`；构建日志及配置也会保留在 Actions artifact 中。

工作流默认只给构建 job 读取仓库的权限，Release job 才申请 `contents: write`。如果仓库或组织禁用了 Actions 的写权限，需要在仓库设置中允许工作流写入仓库内容，否则 Releases 发布步骤会失败。

## 工作流输入

| 输入 | 默认值 | 作用 |
| --- | --- | --- |
| `source_ref` | `openwrt-25.12` | ImmortalWrt 25.12 分支、标签或提交 |
| `honk_package` | 空 | honk 软件包名；留空时自动检测唯一的 LuCI 插件 |
| `kernel` | `6.12.y` | Ophub 使用的 N1 内核系列 |
| `build_jobs` | `2` | OpenWrt 编译并行度，可选 `1`、`2`、`3`、`4` |
| `publish_release` | `true` | 手动运行时是否在构建成功后发布 GitHub Release；推送到 `main` 时始终发布 |

`source_ref`、`kernel` 和 `build_jobs` 会在构建开始前校验。需要优先稳定性时保持 `build_jobs=2`；内存较小或出现随机编译失败时可改为 `1`。

## 构建产物

成功的构建会产生以下 Actions artifact，默认保留 14 天：

- `n1-rootfs`：ImmortalWrt ARM64 根文件系统压缩包。
- `n1-firmware-image`：Ophub 打包后的 N1 镜像。
- `n1-release-bundle`：用于发布的镜像、校验和及构建元数据。
- `n1-build-info`：构建日志、配置、软件包清单和依赖版本；完整编译日志位于 `build.log`。

Release 包通常包含镜像、`SHA256SUMS`、`firmware.config`、ImmortalWrt 和第三方依赖提交记录、`dependencies.txt`、目标文件清单以及 `honk-packages.txt`。

## 默认网络

- 板载 eth0：LAN，192.168.3.1/24。
- AX88179：WAN，DHCP 自动获取地址；插入后由启动脚本自动识别并绑定到 WAN。
- LAN DHCP：192.168.3.100—199。
- 仅提供基础 IPv4 NAT 主路由配置。
- 默认安装 wifi-scripts，提供完整的无线配置管理脚本。
- 默认安装 Argon 主题，并设置为 LuCI 默认主题。
- 默认集成 Ophub Amlogic Service（luci-app-amlogic），提供 eMMC 安装、固件/内核更新及配置备份恢复功能。
- Amlogic Service 的固件更新源指向本项目 GitHub Releases（标签前缀 `n1-`、文件后缀 `.img.gz`）；内核更新源指向 `ophub/kernel` 的 `kernel_stable`。
- 不预置无线名称与密码，首次启动后通过 LuCI 配置。
- 上级网络不能与 LAN 使用同一个网段。
- PPPoE 不在本项目的默认上网配置中。

## 固定依赖与更新方式

为减少连续构建之间的差异，工作流已经固定以下第三方提交：

| 组件 | 固定提交 |
| --- | --- |
| `kenzok8/small-package` | `4e282261541ec0934617cdea74d37c1de93da4da` |
| `kenzok8/openwrt-honk` | `8fbcf0317dfcb56270281523196eb6b7f3d6897c` |
| `ophub/luci-app-amlogic` | `006da042e401d381f793f48c4db0fbf3db7106ab` |
| `jerrykuku/luci-theme-argon` | `a21343ea7f5817e7aaacdab27dc729864590c417` |
| `ophub/amlogic-s9xxx-openwrt` | `57230c295951abe0f0cf93e1c9df08e392f6346a` |

ImmortalWrt 由 `source_ref` 选择，实际解析到的提交会写入构建元数据。更新上述依赖时，应在 `.github/workflows/build.yml` 中修改对应的固定值，提交 Pull Request，先通过轻量验证，再用手动工作流进行完整构建检查。small-package 的提交同时通过 `SMALL_PACKAGE_REF` 写入生成的 feed 配置。

目前 Ophub 内核仍使用 `kernel_usage: stable` 从 `ophub/kernel` 获取 `kernel_stable` 资产。`kernel` 输入和构建元数据会记录内核系列，但没有锁定具体内核资产提交，因此当前还不能宣称整个镜像完全可复现；正式长期使用前还应核对最终镜像的 `uname -r`、模块 vermagic 和驱动文件。

## small-package feed

构建时注册并更新 `kenzok8/small-package` feed，但只安装 `.config` 实际选择的软件包及其依赖；未选择的软件包不会参与编译，以避免 OpenWrt 25.12 对整个 feed 执行 `install -a` 时引入大量无关软件包及 Kconfig 循环依赖。

## honk

来源：https://github.com/kenzok8/openwrt-honk

检测脚本只负责选择包，不假定第三方仓库的软件包结构。若该仓库还依赖其他软件源，必须根据其说明补充 feeds 或软件包。构建阶段会检查选定包是否进入最终配置，不会预置订阅、账号、节点或第三方服务凭据。

## DNS 离线缓存

dnsmasq 缓存最多 10000 条记录。记录过期后最多继续使用 86400 秒，并尝试刷新。

缓存位于内存，重启后消失。未查询过的域名不能离线解析。DNS 缓存无法让已经断开的互联网恢复连接。若 honk 接管 DNS，需要保证其转发链路仍使用该 dnsmasq 实例。

## N1 内核与网卡驱动

本项目使用 ImmortalWrt 的 armsr/armv8 根文件系统，再由 `ophub/amlogic-s9xxx-openwrt` 使用 `ophub/kernel` 提供的内核打包为 N1 镜像。

编译配置中已明确选择：

- 内置 BCM43455 SDIO：`kmod-brcmfmac`、`CONFIG_BRCMFMAC_SDIO=y`、`cypress-firmware-43455-sdio`、`brcmfmac-nvram-43455-sdio`。
- USB 网卡通用层、CDC-Ether/NCM、ASIX AX88179、Realtek RTL8152 内核包。
- USB 无线网卡：`kmod-rtw88-8821cu`（覆盖 RTL8811CU/RTL8821CU 系列）及 `kmod-rtl8xxxu`。
- N1 板载 Meson DWMAC 有线控制器由最终 Amlogic 内核提供。

**重要限制：**这些 kmod 在 ImmortalWrt 根文件系统构建时选择和编译，而最终启动内核来自独立的 `ophub/kernel`。两边的内核版本/ABI 必须一致；仅在根文件系统配置中选择 kmod，并不能自动保证它们能被 Ophub 内核加载。因此构建后还必须核对最终镜像的 `uname -r`、模块 vermagic 和驱动文件。

本项目当前还没有在最终 N1 镜像中验证所有驱动的 ABI 匹配。RTL8811CU（USB Wi-Fi）驱动也需要由最终内核/匹配模块另行提供；它不是 N1 板载 BCM43455 SDIO 驱动。

启动后通过 SSH 执行：

```sh
n1-check
```

如果有无线 PHY 但没有 `/etc/config/wireless`，可以执行：

```sh
wifi config
```

然后在 LuCI 配置无线。网卡能连接上级 Wi-Fi，不等于支持稳定运行 AP；以 `iw phy` 列出的接口模式及实机测试为准。

## 编译时间

开启下载缓存、ccache、多核编译。只生成 ARM64 根文件系统，只打包 N1，减少不必要的产物。首次构建仍然需要编译工具链。

## 验证状态

当前改进分支已经加入 PR 轻量验证、依赖固定、构建日志和元数据收集，但完整 Actions 构建及 N1 实机测试仍需实际运行后确认。构建成功仅代表编译和打包流程完成，不代表所有网卡、无线模式或 eMMC 写入流程已经通过实机验证。

正式长期使用前，建议先从 U 盘启动，检查网络、无线、USB 网卡、模块 vermagic 和 `n1-check` 输出，再决定是否写入 eMMC。
