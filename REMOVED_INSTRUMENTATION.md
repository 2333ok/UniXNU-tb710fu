# 已移除的开发调试插桩清单（RELEASE01）

本文记录 `RELEASE01` 相对 E177（UEFI）与 E227（内核/驱动）基线实际移除的全部纯调试插桩、诊断代码、缓冲区、定时统计和调试接口，以及对应源码位置。

## 1. XNU 内核补丁队列

| 补丁 / 文件 | 移除内容 | 保留内容 |
|---|---|---|
| `patches/xnu/core/0054-lapis-freeze.patch` | 整项从 `series` 移除并删除文件（移除 `lapis_freeze[9][64]` 4.5 KiB 异常快照数组与 `dc cvac` 刷写） | 保留 XNU 原有首故障原子判定及紧随其后的 `0055-lapis-block-abi.patch` |
| `patches/xnu/core/0005-tb710fu-cdc-kernel-log-tap.patch` | 整项从 `series` 移除并删除文件（断开 `_cnputc`、`_cnputs`、`console_write`、`serial_putc` 逐字符 CDC 日志复制） | 保留正常控制台与 `boot_progress` 条件编译接口（`CONFIG_XNU_BOOT_PROGRESS=n`） |
| `patches/xnu/core/0014-tb710fu-panic-cdc-persist.patch` | 移除 `out_shmem.c` 与 `osfmk/kern/debug.c` 中 4 处 `tb710fu_cdc_panic_drain` / `tb710fu_cdc_panic_loop` 导出和等待循环 | 保留 `SavePanicInfo()` 与 `PE_update_panicheader_nestedpanic()` 的空 `panic_info` 保护 |
| `.work/UniXNU/patches/xnu-12377/native-lookup-trace.patch` | 从 `arm64e/patches/xnu/series` 移除（删除 `native_lookup_log[160][112]` 18 KiB 路径日志数组） | 保留原生 VFS 路径解析 |
| `.work/UniXNU/patches/xnu-12377/native-work-interval-trace.patch` | 从 `arm64e/patches/xnu/series` 移除（删除 `native_wi_log[4][100]` 与每次 `work_interval_ctl` 的日志写入） | 保留 work interval 创建与权限检查 |
| `.work/UniXNU/profiles/os/macos-27.3-26C5035r/patches/xnu-12377/xnuconfig-work-interval-counters.patch` | 从 `macos-27.3` `series` 移除（删除 `kern.work_interval_stats` sysctl 及 `native_wi_stats[16][3]` 计数） | 保留 work interval 功能 |
| `.work/UniXNU/profiles/os/macos-27.3-26C5035r/patches/xnu-12377/macos-exec-log.patch` | 从 `macos-27.3` `series` 移除（消除每次进程 `exec`/`exit` 调用 `PE_parse_boot_argn("exec-log")`） | 保留正常进程启动与退出 |
| `.work/UniXNU/patches/xnu-12377/offline-component-load-probes.patch` | 从 `arm64e/patches/xnu/series` 移除（删除 `native_apfs/iogpu/mobile_graphics_load_probe` 与 `client_probe` 检查点） | 保留 `0006` / `0010` 正式存储与服务启动挂钩 |
| `.work/UniXNU/patches/xnu-12377/offline-owner-root-binding-audit.patch` | 移除 `native_owner_root_checkpoint`、`native_owner_root_accepted_checkpoint` 等纯检查点函数与冗余全局变量 | 保留 `owner_authorized` 根卷认证与 `openat_dprotected_np` 必需的 `native_owner_root_accepted` / `mount_device` |

## 2. UEFI、BootShim、DarwinBoot 与 UniXNU.efi

| 文件 | 移除内容 | 保留内容 |
|---|---|---|
| `.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/{tb520fu.dsc,Include/APRIORI.inc,Include/DXE.inc,LogUsb.fdf}` | 移除 `Tb520fuDiagDxe`（诊断页、磁盘/GPT 枚举）与 `Tb520fuRamoopsDxe`（Ramoops 读回、QR 二维码日志导出） | 保留 `Tb520fuKeyInputDxe`、`Tb520fuSlotSwitch`、`Tb520fuFastbootPlatformDxe`、`MemoryMapLib`（`0xB0000000..0xCC000000` `ABL_Inputs` 保护） |
| `release01/build-uefi.sh` + `SiliciumPkg/Sec/Sec.c` | 切换为 `-b RELEASE -t CLANGPDB -D SHIP_MODE=TRUE`（启用 `BaseDebugLibNull` / `BaseSerialPortLibNull`），移除 `DEBUG`/`ASSERT` 冗余开发输出 | 保留 `Sec.c` 缓存维护、MMU、LZMA 构造器 |
| `.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c` | 移除全部 E102 代码：`LapisText[8192]`、`LapisLine`、`LapisInitEvents`、`LapisLoadTrace`、`LapisUsbLog`、25 秒 USB 不可用等待循环、上轮 RAM 标记读回、清屏调试文字、E102 颜色说明与 `LapisBand` 色带 | 保留 8 核 ADT/内核/显存/窗口外内存/排除区间计算与 `ExitBootServices` 跳转 |
| `.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/Entry.S` | 移除 `TB_HANDOFF_COLOR` 宏及 5 条绿/橙/黄/青/白 GOP 色带绘制代码 | 保留 D-cache 清理、I-cache 失效、关闭 MMU、TLB 失效及跳转内核 |
| `.work/UniXNU/package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.c` | 移除 `mLapisGuid` / `LAPIS_REPORT` 调试协议与 `DEBUG` 日志 | 保留统一双路径挂载（优先挂载 `0xB9000000` 临时测试 FAT，否则挂载 `vendor_boot_b` 持久化 FAT） |
| `.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/{Main.c,Config.c,Menu.c}` | 移除 `L"TB520FU XNU EARLY-01 (RAM)"` 判断、`E102 auto XNU RAM` 与 5 秒调试延迟、`E03` 诊断标签、`MANUAL-04` 菜单前缀 | 保留正常 UniXNU Logo、自动直接启动 `xnu` 及失败回退菜单 |
| `release01/unixnu.toml` | 标题改为 `"macOS 27.3 (TB520FU)"`，`default = "xnu"`、`timeout = 0`，移除 `confirm` 确认弹窗与 `tb710fu-gop-frame=1` | 保留 `data-persist=2`、`tb710fu-cdc=0`、`log=0`、`platform-sleep=0`、`tb710fu-cpufreq=4`、`gpu-stock-dvfs=1` 等全部功能参数 |

## 3. USB CDC、NCM、远程调试与遥测

| 文件 | 移除内容 | 保留内容 |
|---|---|---|
| `package/Tb710fuUsbCdc/CdcXnu.c` + `scripts/build-tb710fu-cdc-log.py` | 移除 `CdcKernelTap.c`（64 KiB 环形缓冲）、`CdcLogRing.c`、`CdcAcmProtocol.c`、`CdcTransportGuard.c`、`CdcDwc3.c`、2000 Hz `cdc_worker` 线程、全部 23 项 CDC shell 命令分派、`usb_note` 及 panic 导出循环 | 精简 `CdcXnu.c` 至 ~85 行，保留 `tb710fu_cdc_start()`、置位 `gSmmuSettled=1`、一次性异步线程 `cdc_display_thread`（等待 `tb710fu-gop-settle` 后拉起 A750 和 GopDisplay 即退出），保留 `CdcQcomRpmh.h` 供 Wi-Fi/BT 使用 |
| `package/BootWatchdogPolicy.c` | 移除 `lapis_live()`、UDP 52222 遥测 socket、`lapis_attach()` 与 96 KiB `lapis_q[64]` USB NCM 队列、`tb710fu_dump_procs()`、`tb710fu_shell_{ls,cat,tail,stat,threads}`、`probe_path()` 调试打印 | 保留网络接口清理、Wi-Fi 服务修复/去重、蓝牙电源代理与 `disable-watchdogd` 策略写入 |
| `package/Macos27Services.cpp` | 移除 `tb710fu_ioreg_dump()` 及其字符串辅助函数 | 保留全部系统服务初始化与电池/ADSP/音频启动顺序 |

## 4. GPU、显示与视频解码

| 文件 | 移除内容 | 保留内容 |
|---|---|---|
| `.work/Adreno740/{NativeAdrenoPublish.cpp,NativeAdrenoSubmit.cpp,NativeAdrenoUserClient.cpp}` | 移除 `NativeGpuTrace.inc`、65,536 槽 GPU trace 环与 4,096 槽元数据数组、`gpu-trace` 参数、UserClient 调试方法 `0x7102` 及全部 `gpuTraceEvent` / `native_gpu_trace_record` 调用 | 保留 E220 只读非缓存导入映射、Adreno A750 硬件加速、fence 同步与故障恢复 |
| `package/GopDisplaySupport.cpp` + `scripts/build-tb710fu-gop-display.py` | 移除生成器 `sample_patches` 注入、移除生成产物中的 `gpuTraceEvent` 与 `native_gpu_trace_enabled` 分支、移除 `FrameCapture` 缩略图抓取、`tb710fu-gop-frame`、`tb710fu-gop-sample`、`PixelSample` 结构体、`tb710fu_gop_frame_command`、`tb710fu_gop_display_report` 及 `native_gpu_trace_*` 弱桩 | 保留 `lapis_display_blank()`、E160 第 4 槽独立黑帧、120 Hz DPU 零拷贝翻帧、sRGB 编码与帧率通知 |
| `package/Tb710fuA750/Tb710fuA750Driver.cpp` | 移除 `tb710fu_a750_report()` | 保留 ZAP 固件、12 档 OPP、GPU 原厂 DVFS 与温度读取 |
| `package/Tb710fuIris/{Tb710fuIrisVideo.cpp,Tb710fuIrisVfsFirmware.c}` | 移除 `tb710fu_iris33_report()`、`log-video` 参数解析、`hw.tb710fu_iris33_status` 诊断 sysctl | 保留 IRIS33 硬件解码、`lapis_read_video` 固件读取与 `kern.tb710fu_iris33_start` |

## 5. 输入、背光、音频、电源、Wi-Fi、存储与外设

| 文件 | 移除内容 | 保留内容 |
|---|---|---|
| `package/Tb710fuInput/Tb710fuBacklightControl.c` | 移除 `kern.tb710fu_perf_dump` sysctl | 保留亮度、自动亮度、翻盖霍尔、手电筒、双击唤醒、手写笔、磁吸键盘与 `kern.tb710fu_reboot_bootloader` |
| `package/Tb710fuInput/Tb710fuInputProbe.cpp` | 移除 `tb710fu_input_type()`、`tb710fu_input_report()`、`tb710fu-input-verbose`/`frames` 解析、指针按下/抬起坐标打印、双击唤醒打印、按键提交与按键按下/抬起调试日志 | 保留 GPIO162 上升沿锁存、50 ms 丢抬手补读、磁吸键盘/触控板手势、短按熄屏、双击唤醒与硬件故障日志 |
| `package/Tb710fuInput/Tb710fuBacklightPm.cpp` | 移除 `tb710fu_backlight_report()`、KTZ 探测/亮度/开关成功日志 | 保留双 KTZ8866 写入、读回确认、`gBlPanelOff` 同步与失败告警 |
| `package/Tb710fuCpuFreq.cpp` | 移除 `tb710fu_cpufreq_report()` 及 10 秒周期统计观察窗口（`gGovWindowNs`、`gGovMeanMHz`、`gGovMeanBusy`、`gGovChanges`、`mhzNs`、`busyNs`） | 保留 8 核 EPSS 调频、L3/DDR BCM 投票、温控限频与 **E227 熄屏小核 1459.2 MHz 限频** |
| `package/Tb710fuAudio/Tb710fuAudio.cpp` + `hal/Tb710fuAudioPlugIn.c` | 移除 `tb710fu_audio_report()`、内核 `native_tb710fu_audio_hal[8]` 读回循环及 HAL 源码 `traceCall`/`traceRefused` 写入 | 保留共享头 ABI 布局、6× AW88461 扬声器、AudioReach 6-ch TDM 与防爆音淡入 |
| `package/Tb710fuAdsp/Tb710fuAdsp.cpp` + `package/Tb710fuPower/Tb710fuBattery.cpp` | 移除 `tb710fu_adsp_report()` 与 `tb710fu_battery_report()` | 保留 ADSP 固件、QRTR、电池/充电状态更新 |
| `package/Tb710fuWifi/{Tb710fuWifiDriver.cpp,Tb710fuWifiApple80211.cpp}` + `drivers/Ath12kWifi/tools/prepare.sh` | 移除 `tb710fu_wifi_cdc_command()`、`log-wifi`、未知 WMI 事件字节转储、`lapis_scan` 扫描统计日志及 `lapis peer mode` 打印 | 保留 `cmd->scan_priority`、`ATH12K_SCAN_ABORTING` 修复、RDDM 恢复与首条 SFR 故障原因 |
| `package/Tb710fuCamera/Tb710fuCameraControl.c` + `package/Tb710fuSensors/Tb710fuSensorsControl.c` | 移除 `kern.tb710fu_cam_test`、`kern.tb710fu_cam_status`、`kern.tb710fu_als_status` 诊断 sysctl | 保留相机/传感器正式功能控制接口 |
| `.work/UniXNU/out/feeds/{ShengUfs-9dc8c54d/NativeUfs.cpp,ArmCpu-55c46b3e/ArmCpu.cpp}` | 关闭 `native-ufs-diagnostics`/`stats-delay`、`armcpu-diagnostics`，移除 `armcpu_stats_row()` | 保留 UFS 根卷/Data 读写与恢复、ArmCPU GIC/IPI/时钟/空闲调度 |
