斐讯 N1 / S905D 主路由镜像。

默认配置：
- LAN：板载 eth0，192.168.3.1/24。
- DHCP：192.168.3.100—192.168.3.199。
- WAN：自动识别 AX88179，DHCP 上网。
- DNS：10000 条内存缓存，可使用过期 24 小时以内的记录。
- LuCI 中文管理界面，首次登录后设置 root 密码。
- 板载 BCM43455 使用 N1 专用 NVRAM、固件和 CLM；无线需按实际地区设置国家码、SSID 和密码后启用。
- 内核由本项目基于 unifreq/linux-6.18.y 独立编译，发布在本仓库的 kernel_flippy 资源标签中。
- N1 专用 brcmfmac 补丁跳过 BCM43455 的 dump_survey，避免无线信道统计拖慢 iwinfo 和 LuCI；其他设备不受该判断影响。
- honk 的选择结果见 honk-packages.txt。

请先从 U 盘启动验证，再决定是否写入 eMMC。
构建成功仅代表编译与打包成功，不代表已通过 N1 实机测试。
内置无线、RTL8811CU、AX88179 使用项目定制 Flippy 内核提供的匹配驱动；BCM43455 固件/NVRAM/CLM 仍使用 N1 专用文件。
启动后执行 n1-check 检查硬件。
