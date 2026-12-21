# TB520FU 已知问题与剩余限制

## 1. 硬件与系统已知限制

1. **WCN7850 高负载 Wi-Fi 固件复位**：在持续高负载双向并发传输下偶发 firmware assertion / RDDM 复位（驱动可自动恢复重连）。该问题尚未彻底消除；本版本按要求保留 RDDM 恢复及首条 SFR 故障原因输出，不得将裁剪日志视为故障已解决。
2. **电脑 USB 口供电净放电**：连接主机普通 USB 口（500 mA SDP）时，系统可识别 `ExternalConnected=Yes`，但在较高负载下可能处于净放电状态（实机测试 73% 电量下为 `AC attached; not charging`），需使用 PD 充电器充电。
3. **深度休眠、蓝牙配对、麦克风采集**：延续 E226/E227 状态，当前配置 `platform-sleep=0`、`bt=0`，深度休眠、蓝牙配对和麦克风采集未作为本发布版已验收功能。短按电源键仅关闭双 KTZ8866 背光，系统锁屏由 macOS 管理。

### RELEASE04 实机观察

- **Terminal 内容区短横线再次出现。** E220 曾通过只读非缓存导入映射修复。此次复现原因尚未确定。历史粘贴卡死由 Block ABI 补丁单独修复，本轮 Win+C/V 验证正常。
- **触摸板。** 专用开关键是否发送 `0x0392` 尚未验证。双指横滑不产生水平滚动。主机模拟快速双指横滑可触发右键，本轮实机未复现。
- **电量。** 高电量区间已验证，仍需完成中低电量起充并复核末段跳变。详见下方对照记录。

### RELEASE03 实机观察

- **RELEASE03 充电时电量显示不同步，修复后高电量区间已验证。** 使用原装充电器持续混合负载时，`ioreg -r -c IOPMPowerSource` 的 `CurrentCapacity` 从 20% 升至 78%，原始容量为 6885/8827，`IsCharging=Yes`。此时 `pmset -g batt` 仍显示 20% 和正在充电。继续充电后临时启动 RELEASE02，两处均显示 99%。切换版本时也重启了系统，尚不能判定为 RELEASE03 回归。

  `c67d74a` 将已知的 USB 在线状态同步发布为 `AppleRawExternalConnected`。修复后同一次启动内，电池供电时电量从 96% 降至 94%，接入原装充电器后依次显示 95%、96%、97%、100%。11 分 01 秒内的 129 组 `ioreg` 与 `pmset` 配对读数一致，119 次 IOPS 采样记录到相同变化，菜单栏人工核对点一致。电脑 USB 净放电时两个连接标志均为真，`IsCharging=No`。

  **待观察**　充电末段 `CurrentCapacity` 从 97% 直接跳到 100%，`pmset` 显示 `finishing charge`。上报 100% 时电池仍有正向电流。中低电量起充及末段跳变需要长测。
- **意外重启原因未明。** 此前一次重启前的日志不完整。RELEASE03 在原装充电器供电下持续混合负载 30 分 25 秒未复现。独立 `--panic-hold` 镜像仅用于区分 XNU panic 重启请求与其他复位，不能保留跨重启日志。
- **WebKit 日志。** 长测中 WebKit GPU 输出 8 条内容为私有字段的 ANGLE 错误。测试页面全程可见，未观察到上下文丢失或像素错误，错误来源仍待确认。
- **转码覆盖范围。** 早期 `30ea633` 的 24 个任务中有 3 个静默缺帧、2 个失败。RELEASE03 两轮合计 844 个任务均通过，未见 `-12731` 或 `-16151`。验收限于 [固定 H.264 片源与预设](BUILD.md)，其他编码格式、分辨率及长片仍需专项验证。

## 2. RELEASE01 原始镜像的保留诊断项与验收范围

以下项目经 `RELEASE01` 最终打包产物反向核验确认仍然存在，原因明确如下：

1. **`Tb710fuWifiNet.cpp` 周期统计输出（`TB710FU Wifi[6]: wifi-net:`）**：实机 `dmesg` 检查发现 `Tb710fuWifiNet.cpp` 在网络活跃期间仍会输出若干行 TX/RX/DMA 统计摘要。属于非阻塞观测输出。
2. **闭源/预编译附件中的内置诊断开关**：
   - `power-wifi.addon` 内的 `NativeAdrenoMetal`（`NativeAdrenoMetalV2`）与 `unixnu-wpa_supplicant` 为预编译附件，未在本次任务中从零重编，其二进制内仍包含环境变量开关（如 `MESA_LOG*`、`NATIVE_METAL_DIAG_LOG`）及 `wpa_debug_*` 函数（默认不开启日志输出）。
3. **设备现有 192 GiB Data 卷上的历史调试服务**：
   - 现有 Data 卷保留了 `/Library/LaunchDaemons/local.lapis.wlan-ssh.plist`（无线 SSH，用于实机验收）以及旧 `apfs_boot_util`（实机 `dmesg` 观察到其尝试向 `192.168.77.1:52222` 发送 UDP 报文，内核已无对应接收/发送代码）。按授权要求未擅自改写设备 Data 卷，正式分发不含任何个人 SSH 密钥、Wi-Fi 密码或 Data 卷备份。
4. **待用户人工实机确认的项目**：
   - 本次已通过无线 SSH 自动验证：34 秒直达桌面、8 核、8.902 GiB 内存、192 GiB Data 续接、`WindowServer`/`Dock`/`Finder`/`coreaudiod` 在线、`TB710FU Speakers` 48 kHz + `afplay Glass.aiff` 返回 0、电池 73%/4000 mV、Wi-Fi 自动联网与 `HTTP/2 200`、6 项已删调试 sysctl 均返回 `unknown oid`。
   - 需要人工在平板本体上确认的项目：开机画面无色带/无调试文字、动态壁纸无绿块、120 Hz 流畅度、Terminal 输入/退格无短横线、菜单粘贴与 Win+V 不卡死、触摸拖动与触控板双指滚动、音量/亮度键、短按电源键熄屏及双背光全灭、短按电源键与双击触摸唤醒、单击不误唤醒、扬声器实际出声。
