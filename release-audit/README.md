# TB520FU 发布裁剪 · 插桩全表

常驻版由 **E177 boot_b 和 E226 vendor_boot_b** 组成。两个镜像独立裁剪，Data 上的调试服务另行处理。[精简交接](../HANDOFF_CLEAN.md) · [实验原始记录](../HANDOFF.md) · [按模块跳到源文件](FILES.md)

## 如何定位

| 索引 | 覆盖内容 |
|---|---|
| [sites.tsv](sites.tsv) | 491 个文件、10,330 行。按模块、类别、证据筛选，再看具体文件、行号和标识符。包含生成器、上游补丁和本地构建目录。 |
| [symbols.tsv](symbols.tsv) | 从 E226 解压内核提取的 1,202 个项目相关符号及同名引用。先查导出入口，再沿引用找到写入者。 |
| [options.tsv](options.tsv) | 183 项启动参数及候选解析点。59 项由 E226 显式传入。“未指定”需要读默认值。 |
| [firmware.tsv](firmware.tsv) | E177 的 EFI 模块，260 条诊断、错误、界面和串口相关文字。 |
| [addon.tsv](addon.tsv) | 实际附件中 Metal 和无线认证组件的日志、调试及关联标识符。 |
| [history.tsv](history.tsv) | 1,122 个实验覆盖文件、47,946 行。用于寻找旧读回程序、试验补丁和回灌风险。 |
| [metal-reference.tsv](metal-reference.tsv) | 旧版 AdrenoMetal 源码单列，1,403 行。 |
| [tools.tsv](tools.tsv) | 实验目录顶层 4,554 个脚本和工具路径，按名称归并查找同一工具的不同版本。 |

路径相对 [UniXNU-tb520fu](../work/UniXNU-tb520fu/)。下文的 early、perf 目录均在 [.work/lapis](../work/UniXNU-tb520fu/.work/lapis/) 下。构建覆盖关系见 [build-local.sh](../work/UniXNU-tb520fu/.work/lapis/early226/build-local.sh)，实际封装见 [pack.sh](../work/UniXNU-tb520fu/.work/lapis/early226/pack.sh)。

## 1　固件、启动菜单和上轮读回

| 位置 | 诊断内容 | 功能边界 |
|---|---|---|
| E177 DEBUG_CLANGPDB 的 FD、BootShim、板级 DSC/FDF/INF | DEBUG、ASSERT、串口、启动阶段和错误文字，SimpleTextInOutSerial 双向控制台 | 分开处理输出和键盘输入。保留异常出口、按键选择、启动失败返回。 |
| Tb520fuDiagDxe、Tb520fuRamoopsDxe | 诊断页、磁盘和 GPT 枚举、崩溃区读取、文件与二维码导出 | 从固件模块清单和菜单入口同时移除。SlotSwitch、KeyInput 和 FastbootPlatform 单独保留其功能。 |
| UniXNU.efi、UniXNUDxe、UniXNURamDiskDxe | UniXNULog、RAM 测试文案、initrd 地址、FAT 挂载及校验状态 | 保留 Main.c 的自动进入逻辑、ABL 输入保护、内存盘定位、文件系统装载和失败回退。 |
| DarwinBoot.efi、early157/DarwinBoot 内 DarwinBoot.c L40–133、446、1386–1649、1773 起及 Entry.S | E102 的 LapisLine、InitEvents、LoadTrace、UsbLog、Band，旧 RAM 标记、msgbuf、事件数组、USB 发送与失败等待、屏幕色带 | 删除生产记录和消费记录两端以及诊断专用等待。保留传递 ADT、内核、显存参数及跳转。 |
| 临时引导与 diagnostics/early-report | 早期汇编标记、Compact 报告、二维码、上次启动读回、E206/E213 导出 | 与常驻 E177 分开处理。临时镜像日志中的 E206 不能归到常驻固件。 |

## 2　XNU 核心和启动补丁

- **首故障快照**　early214/core/0054-lapis-freeze.patch 的 `lapis_freeze[9][64]`、寄存器写入、缓存清理和 early213/generate.py 读回成对拆除。保留首故障原子判定和 0055 Block ABI 修复。
- **字符与崩溃输出**　0005 将字符复制到 CDC。0014 含 panic 排空、持久化、轮询与重启动作。移除导出依赖时保留正常 panic 处理、空 panic 头保护和故障复位。0002 的可选 exit trace 保护、0007 的设备启动、0015 的 watchdogd 处理有独立用途。
- **文件路径和工作间隔**　上游 `.work/UniXNU/patches/xnu-12377/` 中 native-lookup-trace、native-work-interval-trace 包含 `native_lookup_log[160][112]`、`native_wi_log[4][100]`、计数、note 与 stats。去除调试路径留存和创建事件记录，保留原始权限判断与实例操作。
- **组件与根卷**　offline-component-load-probes、offline-owner-root-crypto-probe 的 APFS、IOGPU、MobileGraphics、client、owner cache/root/accepted 检查点可逐项拆。保留真实加载、认证与返回值。KeyStore、AppleKeyStoreHooks、ArmDT 的调用参数和状态打印一并处理。
- **启动进度**　zzz-boot-progress 涉及 BSD、挂载、exec、init 和 watchdog。分离重复日志、阶段标记与系统进度显示。native-dt-panic-region 的内存描述和 native-quiet-managed-page-report 的降噪逻辑需按用途保留。
- **CPU 与时钟**　ArmCpu.cpp L661 起的 armcpu-diagnostics、diag 对应电源诊断与计时统计，默认值为 0。移除专用计数，保留 GIC、SGI、IPI、计时器频率、idle 延迟和调度。0052、0053、0055 分别支撑 kqueue、跨区内存、剪贴板。

## 3　控制台、远程命令与遥测

| 写入或触发点 | 要拆的链路 | 需要留下的动作 |
|---|---|---|
| package/Tb710fuUsbCdc/CdcKernelTap.c、CDC ring | putc、追加、覆盖、读取、commit、consume、丢包统计及 64 KiB 缓冲 | 正常控制台、panic 基础信息 |
| perf03/CdcXnu.c L973 起 | 命令分派、日志读回、panic loop、各类 report、截图、线程和文件查询 | L2119 附近无 CDC 分支的 gSmmuSettled 与异步拉起显示 |
| perf01/BootWatchdogPolicy.c L1176–1204 | probe_path 开 Preboot 文件、输出 attach 结果 | `printf` 实参中的 `lapis_attach()` 有副作用。保留所需的网络初始化。 |
| 同文件 L1342、1486、1556、1627、1749、1902 及 early180/Macos27Services.cpp L508 | dump_procs、shell_ls/cat/tail/stat/threads、IORegistry 转储 | 保留正常服务启动、线程与文件操作实现 |
| 同文件 L2055 起 | lapis_live 轮询、2048 个进程槽扫描、DPU/SMMU、USB、UFS、Data 报告和 UDP 52222 | lapis-telemetry 默认关闭。拆掉专用调用与 socket，区分 NCM 自身的数据路径。 |
| perf03/Tb710fuBacklightControl.c L249 附近 | kern.tb710fu_perf_dump 主动采样、打印 CPU/GPU/显示 | 亮度、双击、键盘、传感器及 reboot_bootloader 是功能接口 |

## 4　GPU、显示、视频和用户态合成

- **GPU 跟踪**　.work/Adreno740/NativeGpuTrace.inc 的 gpu-trace 缺省关闭。对应 65,536 个槽、元数据、enabled/record/snapshot 与用户客户端 0x7102。连同消费者一起拆除。
- **独立记录**　分别查 `native_adreno_{open,ib,pass,pipe,prio,ring,stall,switch,recover,client}_log`、trace_stage、recover_trace、import_diag、view_diag、metal_diag、方法、缓存、导出、抢占、池、发布和 obs3 统计。这些并非全由 gpu-trace 控制。保留 fence、任务完成、资源归属、卡死恢复和 early220 的只读导入映射。
- **A750 与频率**　去掉负载报告、寄存器和 OPP 状态打印。保留 ZAP 加载、功率限制、GPU 原厂 DVFS。gpu-status-page 先区分真实状态页与观察用途。
- **GOP 抓帧**　perf01/support.cpp L176、728、1805、1867–1965 与 display.py L985 起联合处理。E226 的 tb710fu-gop-frame=1 允许命令请求，armed 后复制源和送显缩略图。tb710fu-gop-sample 是独立采样开关。删除命令、读回、缓存和生成器注入。
- **DPU 统计**　分离 native_legacy 的 c2、e1、pipe、颜色、时序、映射、退休、交换检查与 PM 数据。部分 observed 回调参与实际映射或返回成功。保留黑帧、lapis_display_blank、翻帧、锁存、EDID、同步和背光状态。
- **IRIS33**　log-video、video_last_log、video_stats、iris33_report、SMMU 检查与包打印。保留解码队列、超时、固件和 lapis_read_video。该函数读取固件。
- **Metal V2**　附件实际含 NATIVE_METAL_DIAG_LOG、MESA_LOG、MESA_LOG_LEVEL、MESA_LOG_PREFIX、MESA_LOG_FILE_AUTO、MESA_LOG_FILE。检查插件环境与文件输出。缓存、UBWC 和 CPU 同步开关会改变渲染行为。

## 5　输入、背光、音频与供电

| 模块 | 插桩位置和内容 | 功能边界 |
|---|---|---|
| 触控与按键 | early226/probe.cpp L1253、1610、2197、2275、3079 起。点位、双击坐标、HID 提交、按键位、原始帧、固件重载耗时、input_report、input-verbose、input-frames | 保留实际 HID report、GPIO162 边沿、补读、固件恢复、手掌与笔处理、单击过滤、唤醒脉冲 |
| 磁吸键盘 | early180/hid.c、pogo.h 和 probe.cpp 中的收包统计、触点数及调试输出 | 保留协议校验、多指滚动、鼠标抬手、键码和指示灯 |
| 背光 | early224/backlight.cpp L887 附近、backlight_report。KTZ 寄存器读回打印、状态变化和成功日志 | 保留双芯片写入、读回判断、同步与熄屏控制 |
| HAL | hal/Tb710fuAudioPlugIn.c L148–171 的 traceCall、traceRefused 及属性、StartIO、StopIO 调用点。early180/Tb710fuAudio.cpp L1158–1159 读取七个 reserved 字到 native_tb710fu_audio_hal | 同步去掉读写和报告，保留共享头大小、字段偏移、属性错误返回。重编 HAL 后更新配套信任项 |
| 音频驱动 | early180/Tb710fuAudio.cpp、Tb710fuAudioService.cpp 的队列、欠载、启动、功放、GPR/TDM 统计和 audio_report | 保留播放与采集环、音频时间戳、预缓冲、淡入与恢复。capture 也用于麦克风 |
| ADSP 与电池 | adsp_report、native_tb710fu_adsp_stats、battery_report、native_battery_stats、Battmgr 快照、消息及电流输出 | 保留 ADSP/DTB、QRTR、充电协商和系统电量更新 |
| 调频 | perf02/Tb710fuCpuFreq.cpp L575、713 起。窗口均值、切档计数、cpufreq_report 和主动 dump | 保留调节器使用的窗口采样、八核域映射、L3 与 DDR 投票 |

## 6　存储、无线及其余外设

- **UFS**　ShengUfsPort/NativeUfs.cpp L1030、1811–1930、2594、2884、2962。分别处理等待统计、slot_stats、stats_text、native-ufs-diagnostics、native-ufs-stats-delay 及专用 log_open/write/sync/panic。E226 显式 log=0、native-ufs-probe=0。实际根盘通路仍开，保留队列完成、超时、错误恢复、flush 和 Data store。
- **RamBlock 和 Storage**　移除头部转储、进度与吞吐打印，保留窗口验证、状态机、写回与同步。early181/data192.dbr 和 data-persist=2 配套使用。
- **Wi‑Fi**　early203/prepare.sh L12–17 的 Linux trace 宏已空实现。另有 L137 的 WMI dump 注入、L231 起的 RDDM 钩子、early195/lapis_sfr.h 的分段读取和 SFR 原因提取。区分空宏、真实数据复制和输出。保留固件复位、重新装载和关联，断言未解决前保留首条故障原因。
- **网络控制与认证**　early195/nw_netdev.c、nw_mainline.c，early197/src 内 nw_cfg80211_control.c、Tb710fuWifiDriver.cpp、Tb710fuWifiApple80211.cpp，以及 shim 的 lx_log、native_wifi_logf、log-wifi、native_tb710fu_wifi_stats。拆扫描表、认证过程、报文与收发速率打印。附件 unixnu-wpa_supplicant 另查 wpa_debug、hexdump 和配置 dump，保留控制消息、握手与 DHCP。
- **蓝牙、USB、以太网**　蓝牙 HCI/TLV/NVM 和 tb710fu-bt-log、BT 统计、OTG/USB 枚举与 DWC3 传输观测、以太网计数和 UVC 报告。E226 的 bt、tb710fu-otg、tb710fu-ucsi 为 0。保留命令应答、设备状态与错误重试。
- **相机与传感器**　cam_test、camera_capture_test、camera_report、sensors_report、原始寄存器、枚举和 IRQ 打印。保留正式采集、方向、距离、光感、自动亮度和 HID 数据。tb710fu-cam=0 不代表控制符号已移除。

## 7　Data、开发机和历史实验

- **Data 服务**　E183 的 `/Library/LaunchDaemons/local.lapis.wlan-ssh.plist` 与 `/private/var/lapis/sshd_wifi_config` 属于无线调试。USB SSH、开发机公钥、网络凭据、自动登录和采集文件与内核分别盘点。认证服务、音频 HAL 和 apfs_boot_util 有启动或运行职责。
- **主机**　boot-capture、read/readback、listen、link、watch、trial、client、small-ssh、wireless-ssh、采样与压测脚本在 [工具索引](tools.tsv)。构建脚本可能写入镜像，普通采集工具留在开发机。保留 ABI、Block、FAT 与启动模拟测试。
- **历史覆盖**　E32–E40 的事件回读、E67 早期标记、E147 绿块读回、E150–E152 围栏时序、E153 离线供电、E206–E213 冻结记录、E218/E219 短线采样和 E225 IRQ 统计按实验目录检索。E228/E229 的槽位查询和 GPT 维护入口不进入发布镜像。历史分类按源码路径划分，实际继承部分以构建绑定及二进制为准。

## 证据与范围

核对对象为本地 E177 signed2/boot.img 内的 FD 与对应 FV 构建目录、E226 vendor_boot.img 内的 80 MiB FAT、解压内核和附件。固件文字来自对应 EFI 构建产物。符号表来自内核，插件标识符来自附件。Data 状态依据交接记录。

逐行索引按源码标识符、补丁新增行、生成模板及格式串定位。同名符号或同文只证明产物有对应名称或文字，无法单凭它确认执行次数、分支可达性或具体调用行。源码候选包括普通错误处理、功能计时以及关联依赖。每行按首个类别归档，存在多个用途时结合标识符阅读。

范围为本项目的适配层、构建覆盖、相关依赖和实验文件。未对闭源固件内部、系统自带全部日志、第三方库内联代码或设备 Data 当前内容作穷尽性证明。主表与历史表存在同源代码，数量不能相加作为独立插桩总数。
