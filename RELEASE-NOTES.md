# Phicomm N1 / S905D

- 默认 LAN：192.168.3.1/24；DHCP 192.168.3.100–199。
- Argon 主题；Honk + LuCI + GeoIP/GeoSite，无预置订阅/节点。
- N1 BCM43455 SDIO Wi-Fi；RTL8821CU/RTL8811CU USB Wi-Fi（不承诺 AU）。
- USB 有线：AX88179/178A、RTL8152/8153/8156、CDC-Ether/NCM、RNDIS。第一个匹配 USB 有线接口默认 DHCP WAN。
- 最终镜像使用锁定 Ophub 内核/DTB/模块组合；构建阶段审核全部模块哈希、所需驱动、BPF/BTF 和 N1 firmware。
- 中间 rootfs.tar.gz 不能直接刷机；使用最终 s905d.img.gz，核对 SHA256SUMS，先 U 盘启动验证。
- eMMC 安装通过 Amlogic Service 由用户确认；会修改设备存储，先备份。不要向运行中的 eMMC 直接 dd。
- 固件构建及离线校验不等于 AP/STA、Honk 数据流、USB 插拔和 eMMC 启动已经通过实机测试。具体以本次 Actions 与设备实测为准。
