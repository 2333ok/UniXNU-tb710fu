# TB520FU 已知问题与剩余限制

## 1. 硬件与系统已知限制

1. **WCN7850 高负载 Wi-Fi 固件复位**：在持续高负载双向并发传输下偶发 firmware assertion / RDDM 复位（驱动可自动恢复重连）。该问题尚未彻底消除；本版本按要求保留 RDDM 恢复及首条 SFR 故障原因输出，不得将裁剪日志视为故障已解决。
2. **电脑 USB 口供电净放电**：连接主机普通 USB 口（500 mA SDP）时，系统可识别 `ExternalConnected=Yes`，但在较高负载下可能处于净放电状态（实机测试 73% 电量下为 `AC attached; not charging`），需使用 PD 充电器充电。
3. **深度休眠、蓝牙配对、麦克风采集**：延续 E226/E227 状态，当前配置 `platform-sleep=0`、`bt=0`，深度休眠、蓝牙配对和麦克风采集未作为本发布版已验收功能。短按电源键仅关闭双 KTZ8866 背光，系统锁屏由 macOS 管理。
4. **NativeMetal V2 计算和纹理读回**：RELEASE01 与 P0 使用同一份 `power-wifi.addon`。A750 上的 `dispatchThreadgroups` 测试（4,096 及 1,048,576 线程）均在首次提交返回 `rc=-4`，`dispatchThreads` 测试首个结果不匹配。512×512 BGRA8 普通纹理写入及渲染后读回的首 16 字节均为零。共享缓冲区纹理连续绘制 16 帧后像素抽检通过。
5. **视频转码**：两个版本使用同一段 1280×720、30 fps、3 秒的 H.264 测试片。两次 `avconvert --preset Preset640x480` 均记录两次 Metal 提交失败，仍输出 640×360 的 90 帧，整体 SSIM 均为 0.979577。此项只验证转码结果，未单独确认 IRIS33 路径。

### NativeMetal 主线候选的验证范围

RELEASE02 与初版主线候选在 JavaScript 测试中均仅通过缓冲区纹理渲染。初版候选的两种线程组提交均在 PM4 指令 11 返回 `-1`，`dispatchThreads` 的命令缓冲区完成但记录了零次派发。相同候选的转码日志中有 16 次成功的计算提交。有效网格在主机 PM4 测试中可正常编码，现有日志无法确定脚本传入的实际维度。

当前分支的网格校验和共享纹理布局变更尚待[原生测试与脚本对照](BUILD.md#六项-metal-对照测试)。线性布局省去读回所需的 A2D 转换，对应渲染目标失去 UBWC 压缩，带宽影响尚未测量。

## 2. RELEASE01 原始镜像的保留诊断项与验收范围

以下项目经 `RELEASE01` 最终打包产物反向核验确认仍然存在，原因明确如下：

1. **`Tb710fuWifiNet.cpp` 周期统计输出（`TB710FU Wifi[6]: wifi-net:`）**：实机 `dmesg` 检查发现 `Tb710fuWifiNet.cpp` 在网络活跃期间仍会输出若干行 TX/RX/DMA 统计摘要。属于非阻塞观测输出，可在后续 `RELEASE02` 中进一步静默。
2. **闭源/预编译附件中的内置诊断开关**：
   - `power-wifi.addon` 内的 `NativeAdrenoMetal`（`NativeAdrenoMetalV2`）与 `unixnu-wpa_supplicant` 为预编译附件，未在本次任务中从零重编，其二进制内仍包含环境变量开关（如 `MESA_LOG*`、`NATIVE_METAL_DIAG_LOG`）及 `wpa_debug_*` 函数（默认不开启日志输出）。
3. **设备现有 192 GiB Data 卷上的历史调试服务**：
   - 现有 Data 卷保留了 `/Library/LaunchDaemons/local.lapis.wlan-ssh.plist`（无线 SSH，用于实机验收）以及旧 `apfs_boot_util`（实机 `dmesg` 观察到其尝试向 `192.168.77.1:52222` 发送 UDP 报文，内核已无对应接收/发送代码）。按授权要求未擅自改写设备 Data 卷，正式分发不含任何个人 SSH 密钥、Wi-Fi 密码或 Data 卷备份。
4. **待用户人工实机确认的项目**：
   - 本次已通过无线 SSH 自动验证：34 秒直达桌面、8 核、8.902 GiB 内存、192 GiB Data 续接、`WindowServer`/`Dock`/`Finder`/`coreaudiod` 在线、`TB710FU Speakers` 48 kHz + `afplay Glass.aiff` 返回 0、电池 73%/4000 mV、Wi-Fi 自动联网与 `HTTP/2 200`、6 项已删调试 sysctl 均返回 `unknown oid`。
   - 需要人工在平板本体上确认的项目：开机画面无色带/无调试文字、动态壁纸无绿块、120 Hz 流畅度、Terminal 输入/退格无短横线、菜单粘贴与 Win+V 不卡死、触摸拖动与触控板双指滚动、音量/亮度键、短按电源键熄屏及双背光全灭、短按电源键与双击触摸唤醒、单击不误唤醒、扬声器实际出声。
