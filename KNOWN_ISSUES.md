# TB520FU 已知问题与剩余限制

## 1. 硬件与系统已知限制

1. **WCN7850 高负载 Wi-Fi 固件复位**：在持续高负载双向并发传输下偶发 firmware assertion / RDDM 复位（驱动可自动恢复重连）。该问题尚未彻底消除；本版本按要求保留 RDDM 恢复及首条 SFR 故障原因输出，不得将裁剪日志视为故障已解决。
2. **电脑 USB 口供电净放电**：连接主机普通 USB 口（500 mA SDP）时，系统可识别 `ExternalConnected=Yes`，但在较高负载下可能处于净放电状态（实机测试 73% 电量下为 `AC attached; not charging`），需使用 PD 充电器充电。
3. **深度休眠、蓝牙配对、麦克风采集**：延续 E226/E227 状态，当前配置 `platform-sleep=0`、`bt=0`，深度休眠、蓝牙配对和麦克风采集未作为本发布版已验收功能。短按电源键仅关闭双 KTZ8866 背光，系统锁屏由 macOS 管理。
4. **RELEASE02 的计算提交**　原生程序和修正后的 JavaScript 脚本均在两种规模的 `dispatchThreadgroups` 和 `dispatchThreads` 首次提交时返回 `rc=-4`。两者在 RELEASE02 上均通过三项纹理测试。旧脚本直接传递结构体时驱动收到全零网格，旧脚本的读回结果也不能作为驱动缺陷的依据。
5. **视频转码**：两个版本使用同一段 1280×720、30 fps、3 秒的 H.264 测试片。两次 `avconvert --preset Preset640x480` 均记录两次 Metal 提交失败，仍输出 640×360 的 90 帧，整体 SSIM 均为 0.979577。此项只验证转码结果，未单独确认 IRIS33 路径。

### NativeMetal 主线候选的应用兼容性

**混合负载（`30ea633`）**　系统扩展只读视图已挂载。Safari WebGL 2 在三项混合负载下完成 65,800 帧绘制与读回。双路转码共 24 个任务，19 份与空载参考一致，3 份返回成功却分别缺少第 63、13、52 帧，2 个任务返回 205 且无输出，日志出现 `-12731`、`-16151`。主机能复现两个客户端互相覆盖 IOSurface 参数，但实机日志未记录当时的参数，尚不能归因全部五次异常。修复后需按 [BUILD.md](BUILD.md) 核对每一路输出。

**意外重启**　一次意外重启前的日志不完整，随后 225 秒原生压测期间未复现。测试中切换过供电，无法区分负载和电源影响。独立诊断版只拦截 XNU 的 panic 重启请求，不能判定硬件复位原因。

以下为 `14203b6` 的早期实机结果。

- **Safari**　RELEASE02 两次在 OpenGL 初始化期间触发 `MTLReleaseAssertionFailure` 并退出。候选镜像 `14203b6` 能启动 Safari、通过 Canvas 2D 像素读回并播放本地 H.264 到结束。[WebGL 2 测试](tests/tb520fu_webgl.html)在持续负载和停止负载后均于顶点着色器编译时报告上下文丢失。Safari 主进程加载了插件，独立的 `com.apple.WebKit.GPU` 进程日志显示文件系统沙箱拒绝映射 `/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/MacOS/NativeAdrenoMetal`。
- **转码**　候选在持续负载下三次 `avconvert` 中两次成功。失败时日志列出的 16 次 Metal 提交均成功，VTEncoderXPCService 报告 SampleBuffer 错误 `-12731` 和 FigXPCUtilities 错误 `-16151`。`-12731` 表示样本缓冲区缺少必需参数。上轮日志未记录具体缺失字段或分片次序，尚不能确认与发送并发有关。停止负载后复测成功。三份成功输出均为 640×360、90 帧 H.264。
- **桌面应用**　预览打开 PNG，QuickTime Player 打开 MP4，国际象棋创建窗口。三者均加载了候选插件。未验证 QuickTime 播放进度、棋局交互或窗口视觉质量。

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
