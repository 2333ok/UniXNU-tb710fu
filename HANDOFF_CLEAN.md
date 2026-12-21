# TB520FU · UniXNU 发布精简交接

**以 E226 常驻版为起点。** Lenovo TB520FU / lapis / SM8650，macOS 27.3（26C5035r）。截至 2026-12-21，E229 已修复本机 B 槽成功标记。本文是发布裁剪指南，完整实验和授权记录见 [HANDOFF.md](HANDOFF.md)。

## 全部插桩索引

[分模块裁剪说明](release-audit/README.md) · [按文件定位](release-audit/FILES.md) · [逐行查找](release-audit/sites.tsv) · [E226 符号及引用](release-audit/symbols.tsv) · [启动参数](release-audit/options.tsv)

覆盖 E177 固件、E226 内核和驱动、用户态插件、Data 上的调试服务、构建注入与历史实验。主索引含 491 个文件的 10,330 行候选。计时、异常处理和功能接口也会命中，不能按行数认定插桩数量。历史覆盖文件、旧版 Metal、主机脚本另表列出。

## 先找对构建输入

下文路径相对 [实验目录](work/UniXNU-tb520fu/.work/lapis/)。实际编译文件以 [E226 构建脚本](work/UniXNU-tb520fu/.work/lapis/early226/build-local.sh) 的 `--ro-bind` 为准。只改仓库 `package/` 可能不会生效。新建独立目录做裁剪，保留 E226 源文件和回退镜像。

| 层级 | 已验证输入 |
|---|---|
| 常驻引导 | E177 的 `signed2/boot.img`，原厂 vbmeta_b。E226 的 `vendor_boot.img` 承载 80 MiB FAT。[普通启动记录](work/UniXNU-tb520fu/.work/lapis/early229/second-init.log) |
| 内核 | `early214/core/series` 共 32 项，配套 `early214/clang`。E226 内层 UUID 为 `B9A21C71-048C-3679-840B-00B8AC45FF29`，仅用于识别旧基线。 |
| 载荷 | [pack.sh](work/UniXNU-tb520fu/.work/lapis/early226/pack.sh) 在既有 FAT 上更新文件。保留 ADT、vroot、`early181/data192.dbr`、E226 的 `power-wifi.addon` 和与实际 HAL 匹配的 TrustCache。 |
| 启动配置 | [unixnu.toml](work/UniXNU-tb520fu/.work/lapis/early226/unixnu.toml) 使用 `data-persist=2`、`tb710fu-cdc=0`、`log=0`、`platform-sleep=0`。保留现有 192 GiB Data，禁止带入 `data-reset=1`。 |

E227 只试验熄屏小核限频，省电幅度未确定。E228、E229 只用于槽位诊断和一次性维护。发布包不得带入 `lapis_slots`、`lapis_tables`、`lapis_mark_b` 或 GPT 写入代码。普通启动前后 B 槽均为 successful=yes、retry=5，无须重设槽位。

## 按依赖拆除插桩

先拆导出和采样入口，再拆专用缓冲区与统计写入。仅关闭 CDC 仍会留下内核日志复制、异常快照、驱动统计和用户态计数。

| 顺序 | 位置 | 裁剪边界 |
|---|---|---|
| 1 | `early214/core/0054-lapis-freeze.patch` | 从新补丁队列移除整项，恢复 XNU 原有首个故障状态记录。删除配套读回工具对 `_lapis_freeze` 的依赖，检查 `early213/generate.py`。保留紧随其后的 **0055**。 |
| 2 | `early226/probe.cpp`、`early224/backlight.cpp` | 去掉正常按下、抬手、双击坐标、HID 位和 KTZ 成功日志。保留硬件读回、状态更新、超时和失败报告。勿删除 GPIO162 边沿确认、丢抬手补读及唤醒脉冲。 |
| 3 | `perf03/Tb710fuBacklightControl.c` | 移除 `kern.tb710fu_perf_dump` 及仅供它调用的转储函数。保留亮度、双击、键盘和回 bootloader 等功能接口。 |
| 4 | `perf01/BootWatchdogPolicy.c`、`perf03/CdcXnu.c` | `lapis-telemetry` 默认关闭。一起移除 `lapis_live()` 调用、进程扫描及 UDP 诊断发送。保留无 CDC 时的 `gSmmuSettled` 和 `cdc_queue_display_thread("no-cdc")`，否则可能影响 Wi-Fi 和出图。 |
| 5 | `early214/core/0005*`、`0014*`、仓库 `package/Tb710fuUsbCdc/CdcKernelTap.c` | 关闭 USB 并不移除逐字符日志入口。先断开控制台日志复制和 panic 导出调用，再清理无引用的 64 KiB 环形缓冲。保留启动进度输出、0014 的空 panic 头保护和 0007 的启动依赖。 |
| 6 | `early203/prepare.sh`、`early195/lapis_sfr.h` | 无线固件断言仍待定位。排障阶段保留首条故障原因。正式裁剪详细转储时保留 RDDM 恢复、重新关联与错误计数。 |
| 7 | 临时 BootShim、UEFI 和启动菜单 | 单独核查 E102 USB 输出、E206 上轮日志读回、RAM 测试标题及确认提示。保留 FAT 定位、内存保护和 XNU 自动入口。只改 vendor_boot 无法去掉 boot_b 内的 UEFI 输出。 |
| 8 | 上游 XNU 的 lookup、work interval、component、owner、boot progress 补丁 | 去掉路径和事件数组、加载检查点与重复输出。保留组件装载、根卷校验、启动进度所需状态。 |
| 9 | ArmCPU、UFS、RamBlock、KeyStore | 清理诊断模式、等待直方图、日志窗口、根卷探测打印。保留 IPI、超时、Data 回写与认证。 |
| 10 | Adreno740、A750、GOP、IRIS33 | 拆 GPU trace、独立日志数组、围栏计时、视频日志、缩略图抓取。E226 显式允许 `tb710fu-gop-frame=1`，采集还需命令触发。 |
| 11 | Audio HAL、AudioService、ADSP、电源、调频 | 成对去掉 HAL 共享头的七个诊断字读写，保留布局。拆周期统计和转储，保留音频时钟、充放电量与调频决策。 |
| 12 | 蓝牙、相机、传感器、OTG、以太网 | 排查测试命令、原始包、寄存器输出和枚举报告。保留 HID 事件与正式设备控制。 |
| 13 | E177 DXE、DarwinBoot、UniXNU | 处理诊断页、Ramoops、串口、二维码、跨启动记录及色带。确认自动启动独立于诊断路径。 |
| 14 | Metal V2、无线认证组件、Data、主机工具 | 区分插件日志、调试 SSH、采集脚本和运行依赖。发布载荷和用户卷分别处理。 |

E226 已去掉 E225 的周期 IRQ 统计、E218/E219 的送显前短线采样。不要从旧诊断镜像恢复这些覆盖文件。保留必要的设备失败、存储错误和内核 panic 信息。

## 不可误删的功能修复

- **启动与内存**　保留 0015 的 watchdogd 兼容处理、0052 的 kqueue 语义、0053 与 `lapis_8g9.adt`。未实现看门狗后端前，不要把 `wdt=-1`、`disable-watchdogd=1` 当日志开关删除。
- **剪贴板**　0055 和 clang 参数负责 arm64e Block 描述符认证。保留 `early226/check-block.py`，它是主机端构建检查。
- **图形与触控**　保留 `early220/NativeAdrenoUserClient.cpp` 的只读导入映射、IRIS33、`perf01/display.py` 独立黑帧、`perf01/support.cpp` 的 `lapis_display_blank()`、双 KTZ8866 控制。短按只关背光，系统锁屏和整机休眠另行处理。
- **音频与电源**　保留 E180 音频覆盖、ADSP 两份固件、E202 HAL 信任项和 E143 电池适配。更换 HAL 二进制后重新匹配信任项。保留 PERF02 八核调频及 GPU 原厂 OPP。

## 发布候选验收

1. **构建**　在独立目录更新所有路径绑定，执行 `build-local.sh`、`pack.sh`。确认 FAT 内 ADT 与 `lapis_8g9.adt` 一致，Data 模板不变，Block 检查及 7 组启动模拟通过。`vendor.py` 读取 `resume.fat`，须使用本次已验收的 FAT。
2. **产物**　检查解压后的内核和实际打包的 UEFI。确认已裁剪的符号、事件格式串、上一轮内存读回及维护写入口消失。开发机密钥、已保存网络凭据、自动登录资料、SSH 调试服务配置、原始日志和设备备份不随包分发。
3. **临时启动**　仅 USB 1-10 的 HA2437CC，核对 lapis、bootloader fastboot、battery-soc-ok=yes。先用 `fastboot boot` 验证，刷写另行授权。检查 8 核、9558818816 字节内存、Data 续接、Finder/Dock 和实际翻帧。
4. **实机回归**　手打和删除 ls 无短线，菜单粘贴与 Win+V 不卡死，动态背景无绿块。静置 10 分钟后首次触摸、拖动松开、双指滚动正常。短按熄屏、按键和双击均能唤醒，单击不误唤醒。确认扬声器实际出声、Wi-Fi 重连和双向传输，检查空闲日志没有周期刷屏。

**发布前仍需判断**　Wi-Fi 高负载固件复位尚未证明消除。电脑供电下可能净放电。深度休眠、蓝牙配对和麦克风采集未作为 E226 已通过功能验收。
