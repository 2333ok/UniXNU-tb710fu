# 插桩定位 · 按模块查源文件

[裁剪说明](README.md) · [逐行索引](sites.tsv) · [符号与引用](symbols.tsv)

数字为候选行数。每个文件列出各类首个命中行。按文件名在逐行索引中筛选可查看其余行。生成目录取自本机构建快照。

[A750](#m0) · [Adreno](#m1) · [Adsp](#m2) · [AppleKeyStoreHooks](#m3) · [ArmCPU](#m4) · [ArmDT](#m5) · [Audio](#m6) · [Bluetooth](#m7) · [BootShim](#m8) · [BootWatchdogPolicy](#m9) · [Camera](#m10) · [CpuFreq](#m11) · [DarwinBoot](#m12) · [DarwinBoot E102 源码对照](#m13) · [Ethernet](#m14) · [GOP](#m15) · [HAL](#m16) · [HAL 与启动工具](#m17) · [Input](#m18) · [Iris](#m19) · [KeyStore](#m20) · [Macos27Services](#m21) · [Otg](#m22) · [Power](#m23) · [RamBlock](#m24) · [Sensors](#m25) · [Storage](#m26) · [TB520FU](#m27) · [UFS](#m28) · [UniXNU](#m29) · [UsbCdc](#m30) · [WiFi](#m31) · [WiFi shim](#m32) · [WiFi 生成](#m33) · [Wifi](#m34) · [XNU 上游补丁](#m35) · [XNU 补丁队列](#m36) · [上游 GOP](#m37) · [主机工具](#m38) · [固件补丁](#m39) · [早期报告](#m40) · [板级补丁](#m41) · [构建注入](#m42) · [生成结果](#m43)

<a id="m0"></a>

## A750

- [package/Tb710fuA750/QcomRpmh.c](../work/UniXNU-tb520fu/package/Tb710fuA750/QcomRpmh.c)（6） 计数与计时待判 L29
- [package/Tb710fuA750/QcomRpmh.h](../work/UniXNU-tb520fu/package/Tb710fuA750/QcomRpmh.h)（1） 计数与计时待判 L17
- [package/Tb710fuA750/ShengGmu.c](../work/UniXNU-tb520fu/package/Tb710fuA750/ShengGmu.c)（5） 统计与观测 L76
- [package/Tb710fuA750/ShengGmu.h](../work/UniXNU-tb520fu/package/Tb710fuA750/ShengGmu.h)（2） 统计与观测 L31
- [package/Tb710fuA750/ShengGmuVotes.c](../work/UniXNU-tb520fu/package/Tb710fuA750/ShengGmuVotes.c)（6） 计数与计时待判 L14
- [package/Tb710fuA750/Tb710fuA750.h](../work/UniXNU-tb520fu/package/Tb710fuA750/Tb710fuA750.h)（1） 转储与采样 L26
- [package/Tb710fuA750/Tb710fuA750Driver.cpp](../work/UniXNU-tb520fu/package/Tb710fuA750/Tb710fuA750Driver.cpp)（126） 统计与观测 L73、计数与计时待判 L92、开关 L390、输出 L1067、转储与采样 L2155

<a id="m1"></a>

## Adreno

- [.work/Adreno740/NativeAdrenoABI.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoABI.h)（7） 计数与计时待判 L38、探测与异常待判 L55
- [.work/Adreno740/NativeAdrenoAccelerator.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoAccelerator.cpp)（2） 开关 L13
- [.work/Adreno740/NativeAdrenoBoard.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoBoard.cpp)（6） 计数与计时待判 L3
- [.work/Adreno740/NativeAdrenoClient.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoClient.cpp)（3） 计数与计时待判 L75
- [.work/Adreno740/NativeAdrenoCpu.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoCpu.cpp)（20） 统计与观测 L22、计数与计时待判 L28
- [.work/Adreno740/NativeAdrenoGlobalImportIndex.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGlobalImportIndex.h)（15） 计数与计时待判 L23
- [.work/Adreno740/NativeAdrenoGmuConfig.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGmuConfig.cpp)（8） 统计与观测 L5、计数与计时待判 L6、输出 L32
- [.work/Adreno740/NativeAdrenoGmuContext.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGmuContext.cpp)（5） 计数与计时待判 L43、输出 L114、统计与观测 L115
- [.work/Adreno740/NativeAdrenoGmuMemory.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGmuMemory.cpp)（10） 计数与计时待判 L4、统计与观测 L12
- [.work/Adreno740/NativeAdrenoGmuMemory.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGmuMemory.h)（9） 统计与观测 L17、计数与计时待判 L18、输出 L58
- [.work/Adreno740/NativeAdrenoGmuService.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGmuService.cpp)（5） 输出 L53、计数与计时待判 L79
- [.work/Adreno740/NativeAdrenoGmuService.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGmuService.h)（2） 计数与计时待判 L19
- [.work/Adreno740/NativeAdrenoGpuContext.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGpuContext.cpp)（13） 计数与计时待判 L9
- [.work/Adreno740/NativeAdrenoGpuContext.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoGpuContext.h)（7） 计数与计时待判 L30
- [.work/Adreno740/NativeAdrenoIrq.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoIrq.cpp)（5） 统计与观测 L40、计数与计时待判 L54
- [.work/Adreno740/NativeAdrenoKernelTime.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoKernelTime.cpp)（1） 计数与计时待判 L9
- [.work/Adreno740/NativeAdrenoMemory.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoMemory.cpp)（58） 轨迹与检查点 L5、开关 L9、统计与观测 L15、计数与计时待判 L31
- [.work/Adreno740/NativeAdrenoMemory.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoMemory.h)（6） 统计与观测 L41、计数与计时待判 L150
- [.work/Adreno740/NativeAdrenoPhysPageIndex.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPhysPageIndex.h)（2） 计数与计时待判 L99
- [.work/Adreno740/NativeAdrenoPool.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPool.cpp)（28） 开关 L4、计数与计时待判 L34、统计与观测 L67
- [.work/Adreno740/NativeAdrenoPool.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPool.h)（1） 统计与观测 L80
- [.work/Adreno740/NativeAdrenoPreempt.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPreempt.cpp)（12） 统计与观测 L32、计数与计时待判 L93、转储与采样 L113
- [.work/Adreno740/NativeAdrenoPreempt.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPreempt.h)（11） 计数与计时待判 L23、统计与观测 L45、转储与采样 L76
- [.work/Adreno740/NativeAdrenoPublish.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPublish.cpp)（189） 统计与观测 L40、输出 L52、轨迹与检查点 L56、计数与计时待判 L73、探测与异常待判 L80、开关 L269、转储与采样 L363
- [.work/Adreno740/NativeAdrenoPwrup.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPwrup.cpp)（6） 计数与计时待判 L6
- [.work/Adreno740/NativeAdrenoPwrup.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoPwrup.h)（1） 计数与计时待判 L24
- [.work/Adreno740/NativeAdrenoRing.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoRing.cpp)（44） 计数与计时待判 L24、轨迹与检查点 L34、转储与采样 L67、统计与观测 L101
- [.work/Adreno740/NativeAdrenoRing.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoRing.h)（5） 计数与计时待判 L87
- [.work/Adreno740/NativeAdrenoService.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoService.cpp)（62） 统计与观测 L51、计数与计时待判 L190、输出 L223、开关 L310
- [.work/Adreno740/NativeAdrenoSmmuMemory.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoSmmuMemory.cpp)（2） 计数与计时待判 L51、统计与观测 L112
- [.work/Adreno740/NativeAdrenoSmmuService.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoSmmuService.cpp)（5） 输出 L51、计数与计时待判 L76
- [.work/Adreno740/NativeAdrenoSmmuService.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoSmmuService.h)（2） 计数与计时待判 L19
- [.work/Adreno740/NativeAdrenoSubmit.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoSubmit.cpp)（148） 轨迹与检查点 L1、计数与计时待判 L13、开关 L24、统计与观测 L44、转储与采样 L1090、输出 L1116
- [.work/Adreno740/NativeAdrenoSubmit.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoSubmit.h)（18） 统计与观测 L48、计数与计时待判 L105、转储与采样 L122
- [.work/Adreno740/NativeAdrenoSubmitDiagnostic.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoSubmitDiagnostic.h)（2） 统计与观测 L2
- [.work/Adreno740/NativeAdrenoUserClient.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoUserClient.h)（5） 计数与计时待判 L33、转储与采样 L78、统计与观测 L105
- [.work/Adreno740/NativeAdrenoVm.cpp](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoVm.cpp)（109） 轨迹与检查点 L4、统计与观测 L16、开关 L17、计数与计时待判 L192
- [.work/Adreno740/NativeAdrenoVm.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeAdrenoVm.h)（10） 计数与计时待判 L49、统计与观测 L83
- [.work/Adreno740/NativeGpuLatency.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeGpuLatency.h)（3） 统计与观测 L8
- [.work/Adreno740/NativeGpuPerfCounters.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeGpuPerfCounters.h)（5） 计数与计时待判 L17、统计与观测 L21
- [.work/Adreno740/NativeGpuTrace.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeGpuTrace.h)（23） 轨迹与检查点 L2
- [.work/Adreno740/NativeGpuTrace.inc](../work/UniXNU-tb520fu/.work/Adreno740/NativeGpuTrace.inc)（36） 统计与观测 L3、轨迹与检查点 L9、开关 L16、计数与计时待判 L29
- [.work/Adreno740/NativeGpuTraceStore.h](../work/UniXNU-tb520fu/.work/Adreno740/NativeGpuTraceStore.h)（10） 轨迹与检查点 L2、计数与计时待判 L15
- [.work/lapis/early220/NativeAdrenoUserClient.cpp](../work/UniXNU-tb520fu/.work/lapis/early220/NativeAdrenoUserClient.cpp)（71） 轨迹与检查点 L1、开关 L12、统计与观测 L30、计数与计时待判 L158、探测与异常待判 L230、转储与采样 L478

<a id="m2"></a>

## Adsp

- [.work/lapis/early148/Tb710fuAdspFirmware.c](../work/UniXNU-tb520fu/.work/lapis/early148/Tb710fuAdspFirmware.c)（7） 计数与计时待判 L40、输出 L240
- [package/Tb710fuAdsp/QcomGlink.c](../work/UniXNU-tb520fu/package/Tb710fuAdsp/QcomGlink.c)（7） 计数与计时待判 L104
- [package/Tb710fuAdsp/QcomGlink.h](../work/UniXNU-tb520fu/package/Tb710fuAdsp/QcomGlink.h)（2） 计数与计时待判 L59
- [package/Tb710fuAdsp/QcomQrtr.c](../work/UniXNU-tb520fu/package/Tb710fuAdsp/QcomQrtr.c)（15） 计数与计时待判 L57
- [package/Tb710fuAdsp/QcomQrtr.h](../work/UniXNU-tb520fu/package/Tb710fuAdsp/QcomQrtr.h)（2） 计数与计时待判 L39
- [package/Tb710fuAdsp/Tb710fuAdsp.cpp](../work/UniXNU-tb520fu/package/Tb710fuAdsp/Tb710fuAdsp.cpp)（60） 统计与观测 L59、计数与计时待判 L107、开关 L627、转储与采样 L813、输出 L814、探测与异常待判 L861
- [package/Tb710fuAdsp/Tb710fuQrtrAls.c](../work/UniXNU-tb520fu/package/Tb710fuAdsp/Tb710fuQrtrAls.c)（23） 计数与计时待判 L65、输出 L309、控制接口 L603、统计与观测 L620

<a id="m3"></a>

## AppleKeyStoreHooks

- [package/AppleKeyStoreHooks.cpp](../work/UniXNU-tb520fu/package/AppleKeyStoreHooks.cpp)（6） 计数与计时待判 L13、开关 L25

<a id="m4"></a>

## ArmCPU

- [tree/refer/Tb710fuArmCpu/ArmCpu.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/Tb710fuArmCpu/ArmCpu.cpp)（98） 计数与计时待判 L46、统计与观测 L63、探测与异常待判 L248、开关 L478
- [tree/refer/Tb710fuArmCpu/ArmCpuPsciIdle.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/Tb710fuArmCpu/ArmCpuPsciIdle.h)（5） 计数与计时待判 L37
- [tree/refer/Tb710fuArmCpu/ArmCpuSleep.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/Tb710fuArmCpu/ArmCpuSleep.h)（3） 计数与计时待判 L28、统计与观测 L39
- [tree/refer/Tb710fuArmCpu/tests/armcpu_psci_idle_host.c](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/Tb710fuArmCpu/tests/armcpu_psci_idle_host.c)（3） 输出 L10、计数与计时待判 L146
- [tree/refer/Tb710fuArmCpu/tests/armcpu_sleep_host.c](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/Tb710fuArmCpu/tests/armcpu_sleep_host.c)（3） 输出 L10、统计与观测 L151

<a id="m5"></a>

## ArmDT

- [.work/UniXNU/drivers/ArmDTPlatform/ArmDTPlatform.cpp](../work/UniXNU-tb520fu/.work/UniXNU/drivers/ArmDTPlatform/ArmDTPlatform.cpp)（22） 计数与计时待判 L25、输出 L227、开关 L235、探测与异常待判 L301

<a id="m6"></a>

## Audio

- [.work/lapis/early180/Tb710fuAudio.cpp](../work/UniXNU-tb520fu/.work/lapis/early180/Tb710fuAudio.cpp)（185） 统计与观测 L54、计数与计时待判 L92、输出 L128、探测与异常待判 L458、开关 L878、转储与采样 L1248
- [.work/lapis/early180/Tb710fuAudioService.cpp](../work/UniXNU-tb520fu/.work/lapis/early180/Tb710fuAudioService.cpp)（33） 计数与计时待判 L38、输出 L60、探测与异常待判 L207、开关 L442
- [.work/lapis/early180/Tb710fuAudioService.h](../work/UniXNU-tb520fu/.work/lapis/early180/Tb710fuAudioService.h)（15） 统计与观测 L47、计数与计时待判 L67
- [package/Tb710fuAudio/Tb710fuAcf.c](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuAcf.c)（8） 计数与计时待判 L55
- [package/Tb710fuAudio/Tb710fuAcf.h](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuAcf.h)（5） 计数与计时待判 L69
- [package/Tb710fuAudio/Tb710fuAudioAbi.h](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuAudioAbi.h)（3） 探测与异常待判 L60、计数与计时待判 L122
- [package/Tb710fuAudio/Tb710fuAudioEngine.c](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuAudioEngine.c)（15） 探测与异常待判 L13、计数与计时待判 L234
- [package/Tb710fuAudio/Tb710fuAudioEngine.h](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuAudioEngine.h)（3） 探测与异常待判 L57、计数与计时待判 L105
- [package/Tb710fuAudio/Tb710fuAw88461.c](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuAw88461.c)（6） 计数与计时待判 L10、探测与异常待判 L24
- [package/Tb710fuAudio/Tb710fuAw88461.h](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuAw88461.h)（4） 计数与计时待判 L61、探测与异常待判 L71
- [package/Tb710fuAudio/Tb710fuGeniI2c.c](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuGeniI2c.c)（4） 统计与观测 L31
- [package/Tb710fuAudio/Tb710fuGeniI2c.h](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuGeniI2c.h)（1） 统计与观测 L140
- [package/Tb710fuAudio/Tb710fuMicHw.c](../work/UniXNU-tb520fu/package/Tb710fuAudio/Tb710fuMicHw.c)（1） 探测与异常待判 L116

<a id="m7"></a>

## Bluetooth

- [package/Tb710fuBluetooth/Tb710fuBluetooth.cpp](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetooth.cpp)（98） 统计与观测 L72、计数与计时待判 L81、输出 L144、转储与采样 L314、探测与异常待判 L432、开关 L624
- [package/Tb710fuBluetooth/Tb710fuBluetoothGeni.c](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothGeni.c)（1） 探测与异常待判 L108
- [package/Tb710fuBluetooth/Tb710fuBluetoothGeni.h](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothGeni.h)（1） 探测与异常待判 L192
- [package/Tb710fuBluetooth/Tb710fuBluetoothHciShim.h](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothHciShim.h)（46） 计数与计时待判 L37、输出 L106、统计与观测 L186
- [package/Tb710fuBluetooth/Tb710fuBluetoothPower.c](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothPower.c)（2） 统计与观测 L64
- [package/Tb710fuBluetooth/Tb710fuBluetoothPower.h](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothPower.h)（1） 统计与观测 L62
- [package/Tb710fuBluetooth/Tb710fuBluetoothQca.c](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothQca.c)（3） 计数与计时待判 L55、统计与观测 L208
- [package/Tb710fuBluetooth/Tb710fuBluetoothQca.h](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothQca.h)（4） 统计与观测 L132、计数与计时待判 L139
- [package/Tb710fuBluetooth/Tb710fuBluetoothWcnPmu.cpp](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBluetoothWcnPmu.cpp)（16） 计数与计时待判 L37、输出 L88、统计与观测 L203
- [package/Tb710fuBluetooth/Tb710fuBtTty.c](../work/UniXNU-tb520fu/package/Tb710fuBluetooth/Tb710fuBtTty.c)（18） 计数与计时待判 L74、输出 L189、控制接口 L366

<a id="m8"></a>

## BootShim

- [.work/uefi-sheng/BootShim/BootShimProbe.S](../work/UniXNU-tb520fu/.work/uefi-sheng/BootShim/BootShimProbe.S)（2） 计数与计时待判 L63

<a id="m9"></a>

## BootWatchdogPolicy

- [.work/lapis/perf01/BootWatchdogPolicy.c](../work/UniXNU-tb520fu/.work/lapis/perf01/BootWatchdogPolicy.c)（205） 开关 L53、输出 L99、计数与计时待判 L340、探测与异常待判 L1176、轨迹与检查点 L1304、转储与采样 L1342、统计与观测 L1347

<a id="m10"></a>

## Camera

- [package/Tb710fuCamera/Tb710fuCamera.cpp](../work/UniXNU-tb520fu/package/Tb710fuCamera/Tb710fuCamera.cpp)（47） 统计与观测 L88、计数与计时待判 L153、输出 L1049、探测与异常待判 L1719、开关 L1829、转储与采样 L2094
- [package/Tb710fuCamera/Tb710fuCamera.h](../work/UniXNU-tb520fu/package/Tb710fuCamera/Tb710fuCamera.h)（4） 计数与计时待判 L15、转储与采样 L35
- [package/Tb710fuCamera/Tb710fuCameraControl.c](../work/UniXNU-tb520fu/package/Tb710fuCamera/Tb710fuCameraControl.c)（8） 转储与采样 L15、控制接口 L18
- [package/Tb710fuCamera/Tb710fuVirtualUvc.cpp](../work/UniXNU-tb520fu/package/Tb710fuCamera/Tb710fuVirtualUvc.cpp)（122） 计数与计时待判 L37、探测与异常待判 L59、统计与观测 L204、输出 L872、转储与采样 L1012

<a id="m11"></a>

## CpuFreq

- [.work/lapis/perf02/Tb710fuCpuFreq.cpp](../work/UniXNU-tb520fu/.work/lapis/perf02/Tb710fuCpuFreq.cpp)（45） 计数与计时待判 L96、统计与观测 L160、输出 L286、开关 L791、转储与采样 L832

<a id="m12"></a>

## DarwinBoot

- [.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/DarwinBoot.dsc](../work/UniXNU-tb520fu/.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/DarwinBoot.dsc)（4） 统计与观测 L25
- [.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/BootVideo.h](../work/UniXNU-tb520fu/.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/BootVideo.h)（5） 计数与计时待判 L14
- [.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c](../work/UniXNU-tb520fu/.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c)（129） 输出 L40、计数与计时待判 L62、轨迹与检查点 L70、统计与观测 L896
- [.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.inf](../work/UniXNU-tb520fu/.work/UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.inf)（2） 统计与观测 L17

<a id="m13"></a>

## DarwinBoot E102 源码对照

- [.work/lapis/early157/DarwinBoot/DarwinBootPkg/DarwinBoot.dsc](../work/UniXNU-tb520fu/.work/lapis/early157/DarwinBoot/DarwinBootPkg/DarwinBoot.dsc)（4） 统计与观测 L25
- [.work/lapis/early157/DarwinBoot/DarwinBootPkg/Driver/BootVideo.h](../work/UniXNU-tb520fu/.work/lapis/early157/DarwinBoot/DarwinBootPkg/Driver/BootVideo.h)（5） 计数与计时待判 L14
- [.work/lapis/early157/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c](../work/UniXNU-tb520fu/.work/lapis/early157/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c)（128） 输出 L40、计数与计时待判 L62、轨迹与检查点 L70、统计与观测 L871
- [.work/lapis/early157/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.inf](../work/UniXNU-tb520fu/.work/lapis/early157/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.inf)（2） 统计与观测 L17

<a id="m14"></a>

## Ethernet

- [package/Tb710fuEthernet.cpp](../work/UniXNU-tb520fu/package/Tb710fuEthernet.cpp)（27） 输出 L194、探测与异常待判 L397、开关 L400

<a id="m15"></a>

## GOP

- [.work/lapis/early111/GopDisplayStart.cpp](../work/UniXNU-tb520fu/.work/lapis/early111/GopDisplayStart.cpp)（75） 统计与观测 L62、计数与计时待判 L146、输出 L231、探测与异常待判 L243、开关 L476
- [.work/lapis/perf01/support.cpp](../work/UniXNU-tb520fu/.work/lapis/perf01/support.cpp)（275） 转储与采样 L87、计数与计时待判 L121、开关 L176、探测与异常待判 L308、输出 L354、统计与观测 L445、轨迹与检查点 L2411
- [package/GopDisplayTiming.h](../work/UniXNU-tb520fu/package/GopDisplayTiming.h)（9） 计数与计时待判 L33

<a id="m16"></a>

## HAL

- [hal/Tb710fuAudioPlugIn.c](../work/UniXNU-tb520fu/hal/Tb710fuAudioPlugIn.c)（42） 轨迹与检查点 L148、计数与计时待判 L162、统计与观测 L329

<a id="m17"></a>

## HAL 与启动工具

- [.work/lapis/early174/build-hal.py](../work/UniXNU-tb520fu/.work/lapis/early174/build-hal.py)（2） 统计与观测 L329

<a id="m18"></a>

## Input

- [.work/lapis/early180/hid.c](../work/UniXNU-tb520fu/.work/lapis/early180/hid.c)（6） 计数与计时待判 L411
- [.work/lapis/early180/pogo.h](../work/UniXNU-tb520fu/.work/lapis/early180/pogo.h)（9） 计数与计时待判 L187、输出 L359
- [.work/lapis/early224/backlight.cpp](../work/UniXNU-tb520fu/.work/lapis/early224/backlight.cpp)（33） 输出 L38、计数与计时待判 L51、探测与异常待判 L377、开关 L1011、转储与采样 L1238
- [.work/lapis/early226/probe.cpp](../work/UniXNU-tb520fu/.work/lapis/early226/probe.cpp)（260） 统计与观测 L41、输出 L87、计数与计时待判 L107、探测与异常待判 L1183、转储与采样 L1501、开关 L1970
- [.work/lapis/perf03/Tb710fuBacklightControl.c](../work/UniXNU-tb520fu/.work/lapis/perf03/Tb710fuBacklightControl.c)（24） 控制接口 L19、转储与采样 L245
- [package/Tb710fuInput/BrightnessPanel.m](../work/UniXNU-tb520fu/package/Tb710fuInput/BrightnessPanel.m)（2） 控制接口 L43
- [package/Tb710fuInput/GeniI2c.c](../work/UniXNU-tb520fu/package/Tb710fuInput/GeniI2c.c)（4） 计数与计时待判 L103
- [package/Tb710fuInput/GeniI2c.h](../work/UniXNU-tb520fu/package/Tb710fuInput/GeniI2c.h)（1） 计数与计时待判 L91
- [package/Tb710fuInput/Tb710fuGeni.c](../work/UniXNU-tb520fu/package/Tb710fuInput/Tb710fuGeni.c)（3） 探测与异常待判 L143、转储与采样 L389
- [package/Tb710fuInput/Tb710fuGeni.h](../work/UniXNU-tb520fu/package/Tb710fuInput/Tb710fuGeni.h)（1） 探测与异常待判 L186
- [package/Tb710fuInput/Tb710fuInput.h](../work/UniXNU-tb520fu/package/Tb710fuInput/Tb710fuInput.h)（2） 转储与采样 L38
- [package/Tb710fuInput/Tb710fuInputConfig.c](../work/UniXNU-tb520fu/package/Tb710fuInput/Tb710fuInputConfig.c)（2） 探测与异常待判 L38
- [package/Tb710fuInput/Tb710fuInputConfig.h](../work/UniXNU-tb520fu/package/Tb710fuInput/Tb710fuInputConfig.h)（1） 探测与异常待判 L60
- [package/Tb710fuInput/Tb710fuNvt.c](../work/UniXNU-tb520fu/package/Tb710fuInput/Tb710fuNvt.c)（51） 计数与计时待判 L316、统计与观测 L395、轨迹与检查点 L590
- [package/Tb710fuInput/Tb710fuNvt.h](../work/UniXNU-tb520fu/package/Tb710fuInput/Tb710fuNvt.h)（5） 计数与计时待判 L124、轨迹与检查点 L130、统计与观测 L186
- [package/Tb710fuInput/host/Tb710fuInputHostTests.c](../work/UniXNU-tb520fu/package/Tb710fuInput/host/Tb710fuInputHostTests.c)（36） 计数与计时待判 L31、输出 L50、探测与异常待判 L790、统计与观测 L1105

<a id="m19"></a>

## Iris

- [.work/lapis/early148/Tb710fuIrisVfsFirmware.c](../work/UniXNU-tb520fu/.work/lapis/early148/Tb710fuIrisVfsFirmware.c)（5） 转储与采样 L65、控制接口 L74
- [package/Tb710fuIris/PadIrisHfi.h](../work/UniXNU-tb520fu/package/Tb710fuIris/PadIrisHfi.h)（3） 计数与计时待判 L8
- [package/Tb710fuIris/Tb710fuIrisHfi.cpp](../work/UniXNU-tb520fu/package/Tb710fuIris/Tb710fuIrisHfi.cpp)（10） 计数与计时待判 L8
- [package/Tb710fuIris/Tb710fuIrisHfi.h](../work/UniXNU-tb520fu/package/Tb710fuIris/Tb710fuIrisHfi.h)（5） 计数与计时待判 L9
- [package/Tb710fuIris/Tb710fuIrisPower.cpp](../work/UniXNU-tb520fu/package/Tb710fuIris/Tb710fuIrisPower.cpp)（22） 计数与计时待判 L23、输出 L80
- [package/Tb710fuIris/Tb710fuIrisVideo.cpp](../work/UniXNU-tb520fu/package/Tb710fuIris/Tb710fuIrisVideo.cpp)（65） 统计与观测 L39、计数与计时待判 L49、输出 L531、开关 L720、转储与采样 L837
- [package/Tb710fuIris/linux-iris/iris_hfi_gen1_defines.h](../work/UniXNU-tb520fu/package/Tb710fuIris/linux-iris/iris_hfi_gen1_defines.h)（5） 计数与计时待判 L377、统计与观测 L584
- [package/Tb710fuIris/linux-iris/iris_hfi_gen2_defines.h](../work/UniXNU-tb520fu/package/Tb710fuIris/linux-iris/iris_hfi_gen2_defines.h)（2） 统计与观测 L246
- [package/Tb710fuIris/linux-iris/iris_vpu_buffer.c](../work/UniXNU-tb520fu/package/Tb710fuIris/linux-iris/iris_vpu_buffer.c)（48） 计数与计时待判 L233、统计与观测 L1509
- [package/Tb710fuIris/linux-iris/iris_vpu_buffer.h](../work/UniXNU-tb520fu/package/Tb710fuIris/linux-iris/iris_vpu_buffer.h)（1） 计数与计时待判 L291
- [package/Tb710fuIris/qcom-iris/include/QcomIrisBuffers.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/include/QcomIrisBuffers.h)（5） 计数与计时待判 L25
- [package/Tb710fuIris/qcom-iris/include/QcomIrisCore.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/include/QcomIrisCore.h)（2） 统计与观测 L50
- [package/Tb710fuIris/qcom-iris/include/QcomIrisSession.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/include/QcomIrisSession.h)（7） 计数与计时待判 L20、统计与观测 L119
- [package/Tb710fuIris/qcom-iris/include/QcomIrisSystem.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/include/QcomIrisSystem.h)（1） 统计与观测 L17
- [package/Tb710fuIris/qcom-iris/kernel/IrisMedia.cpp](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/kernel/IrisMedia.cpp)（33） 统计与观测 L22、计数与计时待判 L81
- [package/Tb710fuIris/qcom-iris/kernel/IrisMedia.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/kernel/IrisMedia.h)（1） 计数与计时待判 L30
- [package/Tb710fuIris/qcom-iris/kernel/VtEncoderOptions.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/kernel/VtEncoderOptions.h)（4） 计数与计时待判 L57
- [package/Tb710fuIris/qcom-iris/kernel/VtHost.cpp](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/kernel/VtHost.cpp)（155） 计数与计时待判 L64、轨迹与检查点 L71、输出 L88、开关 L724
- [package/Tb710fuIris/qcom-iris/kernel/VtParavirt.cpp](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/kernel/VtParavirt.cpp)（33） 计数与计时待判 L47、统计与观测 L82、控制接口 L383、开关 L385
- [package/Tb710fuIris/qcom-iris/kernel/VtWire.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/kernel/VtWire.h)（21） 计数与计时待判 L28、轨迹与检查点 L116
- [package/Tb710fuIris/qcom-iris/shim/iris_instance.h](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/shim/iris_instance.h)（3） 计数与计时待判 L47
- [package/Tb710fuIris/qcom-iris/src/IrisBuffers.c](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/src/IrisBuffers.c)（6） 计数与计时待判 L194
- [package/Tb710fuIris/qcom-iris/src/IrisCore.c](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/src/IrisCore.c)（7） 输出 L11、统计与观测 L91、计数与计时待判 L230
- [package/Tb710fuIris/qcom-iris/src/IrisHfi.c](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/src/IrisHfi.c)（1） 统计与观测 L40
- [package/Tb710fuIris/qcom-iris/src/IrisSession.c](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/src/IrisSession.c)（24） 计数与计时待判 L48
- [package/Tb710fuIris/qcom-iris/src/IrisSystem.c](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/src/IrisSystem.c)（4） 统计与观测 L32
- [package/Tb710fuIris/qcom-iris/src/IrisVpu.c](../work/UniXNU-tb520fu/package/Tb710fuIris/qcom-iris/src/IrisVpu.c)（4） 统计与观测 L38

<a id="m20"></a>

## KeyStore

- [.work/UniXNU/drivers/AppleKeyStoreState/NativeKeyStoreEvents.cpp](../work/UniXNU-tb520fu/.work/UniXNU/drivers/AppleKeyStoreState/NativeKeyStoreEvents.cpp)（24） 计数与计时待判 L33
- [.work/UniXNU/drivers/AppleKeyStoreState/test_closed_boundary.py](../work/UniXNU-tb520fu/.work/UniXNU/drivers/AppleKeyStoreState/test_closed_boundary.py)（43） 探测与异常待判 L96
- [package/Tb710fuKeyStore.cpp](../work/UniXNU-tb520fu/package/Tb710fuKeyStore.cpp)（177） 计数与计时待判 L53、输出 L1799

<a id="m21"></a>

## Macos27Services

- [.work/lapis/early180/Macos27Services.cpp](../work/UniXNU-tb520fu/.work/lapis/early180/Macos27Services.cpp)（42） 探测与异常待判 L26、计数与计时待判 L105、输出 L156、开关 L391、转储与采样 L508

<a id="m22"></a>

## Otg

- [package/Tb710fuOtg/Tb710fuDp.h](../work/UniXNU-tb520fu/package/Tb710fuOtg/Tb710fuDp.h)（23） 计数与计时待判 L14、输出 L557、控制接口 L741
- [package/Tb710fuOtg/Tb710fuDpPhy.h](../work/UniXNU-tb520fu/package/Tb710fuOtg/Tb710fuDpPhy.h)（9） 计数与计时待判 L11、输出 L221
- [package/Tb710fuOtg/Tb710fuDpScanout.h](../work/UniXNU-tb520fu/package/Tb710fuOtg/Tb710fuDpScanout.h)（14） 计数与计时待判 L20、输出 L245
- [package/Tb710fuOtg/Tb710fuOtg.cpp](../work/UniXNU-tb520fu/package/Tb710fuOtg/Tb710fuOtg.cpp)（156） 计数与计时待判 L53、输出 L149、开关 L328、控制接口 L339、统计与观测 L366、转储与采样 L1033、轨迹与检查点 L1125
- [package/Tb710fuOtg/Tb710fuOtgAbi.h](../work/UniXNU-tb520fu/package/Tb710fuOtg/Tb710fuOtgAbi.h)（2） 计数与计时待判 L8
- [package/Tb710fuOtg/Tb710fuUsb3Phy.h](../work/UniXNU-tb520fu/package/Tb710fuOtg/Tb710fuUsb3Phy.h)（6） 输出 L136

<a id="m23"></a>

## Power

- [.work/lapis/early143/Tb710fuBattmgr.c](../work/UniXNU-tb520fu/.work/lapis/early143/Tb710fuBattmgr.c)（1） 转储与采样 L217
- [package/Tb710fuPower/Tb710fuBattery.cpp](../work/UniXNU-tb520fu/package/Tb710fuPower/Tb710fuBattery.cpp)（60） 统计与观测 L53、转储与采样 L65、输出 L84、计数与计时待判 L110、开关 L444
- [package/Tb710fuPower/Tb710fuBattmgr.h](../work/UniXNU-tb520fu/package/Tb710fuPower/Tb710fuBattmgr.h)（2） 转储与采样 L92
- [package/Tb710fuPower/Tb710fuPowerLink.h](../work/UniXNU-tb520fu/package/Tb710fuPower/Tb710fuPowerLink.h)（1） 计数与计时待判 L32
- [package/Tb710fuPower/Tb710fuSmc.cpp](../work/UniXNU-tb520fu/package/Tb710fuPower/Tb710fuSmc.cpp)（6） 计数与计时待判 L27、输出 L153、转储与采样 L158

<a id="m24"></a>

## RamBlock

- [.work/UniXNU/drivers/RamBlock/NativeRamBlock.cpp](../work/UniXNU-tb520fu/.work/UniXNU/drivers/RamBlock/NativeRamBlock.cpp)（70） 计数与计时待判 L34、开关 L113、输出 L228
- [.work/UniXNU/drivers/RamBlock/PersistOverlay.h](../work/UniXNU-tb520fu/.work/UniXNU/drivers/RamBlock/PersistOverlay.h)（3） 计数与计时待判 L30

<a id="m25"></a>

## Sensors

- [package/Tb710fuSensors/SensorsRpc.c](../work/UniXNU-tb520fu/package/Tb710fuSensors/SensorsRpc.c)（43） 计数与计时待判 L26、轨迹与检查点 L85
- [package/Tb710fuSensors/SensorsRpc.h](../work/UniXNU-tb520fu/package/Tb710fuSensors/SensorsRpc.h)（2） 轨迹与检查点 L113、计数与计时待判 L191
- [package/Tb710fuSensors/SensorsSsc.c](../work/UniXNU-tb520fu/package/Tb710fuSensors/SensorsSsc.c)（14） 计数与计时待判 L403
- [package/Tb710fuSensors/SensorsSsc.h](../work/UniXNU-tb520fu/package/Tb710fuSensors/SensorsSsc.h)（8） 统计与观测 L33、计数与计时待判 L143
- [package/Tb710fuSensors/SmmuStream.h](../work/UniXNU-tb520fu/package/Tb710fuSensors/SmmuStream.h)（2） 计数与计时待判 L25
- [package/Tb710fuSensors/Tb710fuSensors.cpp](../work/UniXNU-tb520fu/package/Tb710fuSensors/Tb710fuSensors.cpp)（13） 计数与计时待判 L174、轨迹与检查点 L338、输出 L342、开关 L819、转储与采样 L902
- [package/Tb710fuSensors/Tb710fuSensors.h](../work/UniXNU-tb520fu/package/Tb710fuSensors/Tb710fuSensors.h)（1） 转储与采样 L29
- [package/Tb710fuSensors/Tb710fuSensorsControl.c](../work/UniXNU-tb520fu/package/Tb710fuSensors/Tb710fuSensorsControl.c)（13） 控制接口 L15、转储与采样 L24

<a id="m26"></a>

## Storage

- [package/SourceRootBinding.cpp](../work/UniXNU-tb520fu/package/SourceRootBinding.cpp)（15） 计数与计时待判 L27
- [package/SourceRootPolicies.cpp](../work/UniXNU-tb520fu/package/SourceRootPolicies.cpp)（6） 计数与计时待判 L25
- [package/SourceStorage.cpp](../work/UniXNU-tb520fu/package/SourceStorage.cpp)（14） 输出 L41、探测与异常待判 L48、开关 L57
- [package/Tb710fuSourceStorage/RootPolicyBundle.h](../work/UniXNU-tb520fu/package/Tb710fuSourceStorage/RootPolicyBundle.h)（5） 计数与计时待判 L15
- [package/Tb710fuSourceStorage/Tb710fuDpuTables.inc](../work/UniXNU-tb520fu/package/Tb710fuSourceStorage/Tb710fuDpuTables.inc)（1） 计数与计时待判 L78

<a id="m27"></a>

## TB520FU

- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Application/Tb520fuSlotSwitch/SlotSwitch.c](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Application/Tb520fuSlotSwitch/SlotSwitch.c)（8） 输出 L135、计数与计时待判 L150
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Application/Tb520fuSlotSwitch/Tb520fuSlotSwitch.inf](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Application/Tb520fuSlotSwitch/Tb520fuSlotSwitch.inf)（1） 统计与观测 L34
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuDiagDxe/Tb520fuDiagDxe.c](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuDiagDxe/Tb520fuDiagDxe.c)（158） 统计与观测 L47、输出 L98、计数与计时待判 L146、崩溃与留存 L212
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuDiagDxe/Tb520fuDiagDxe.inf](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuDiagDxe/Tb520fuDiagDxe.inf)（6） 统计与观测 L3、崩溃与留存 L13
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuDiagDxe/Tb520fuDiagFont.h](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuDiagDxe/Tb520fuDiagFont.h)（5） 统计与观测 L11
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuFastbootPlatformDxe/Tb520fuFastbootPlatform.c](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuFastbootPlatformDxe/Tb520fuFastbootPlatform.c)（22） 转储与采样 L34、输出 L104
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuFastbootPlatformDxe/Tb520fuFastbootPlatformDxe.inf](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuFastbootPlatformDxe/Tb520fuFastbootPlatformDxe.inf)（1） 统计与观测 L19
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuKeyInputDxe/Tb520fuKeyInputDxe.c](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuKeyInputDxe/Tb520fuKeyInputDxe.c)（18） 计数与计时待判 L61、输出 L160
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuKeyInputDxe/Tb520fuKeyInputDxe.inf](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuKeyInputDxe/Tb520fuKeyInputDxe.inf)（1） 统计与观测 L22
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuRamoopsDxe/Tb520fuRamoopsDxe.c](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuRamoopsDxe/Tb520fuRamoopsDxe.c)（30） 转储与采样 L46、计数与计时待判 L227、输出 L319、崩溃与留存 L487
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuRamoopsDxe/Tb520fuRamoopsDxe.inf](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuRamoopsDxe/Tb520fuRamoopsDxe.inf)（5） 崩溃与留存 L3、统计与观测 L21
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Include/APRIORI.inc](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Include/APRIORI.inc)（2） 崩溃与留存 L43、统计与观测 L44
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Include/DXE.inc](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Include/DXE.inc)（2） 崩溃与留存 L45、统计与观测 L46
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Include/Tb520fuGpt.h](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Include/Tb520fuGpt.h)（9） 计数与计时待判 L90
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Library/ConfigurationMapLib/ConfigurationMapLib.c](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Library/ConfigurationMapLib/ConfigurationMapLib.c)（2） 计数与计时待判 L54
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Library/MemoryMapLib/MemoryMapLib.c](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Library/MemoryMapLib/MemoryMapLib.c)（2） 计数与计时待判 L79
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/LogUsb.fdf](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/LogUsb.fdf)（2） 崩溃与留存 L83、统计与观测 L84
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Tools/check-board.py](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/Tools/check-board.py)（10） 崩溃与留存 L49、统计与观测 L101、转储与采样 L111
- [.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/tb520fu.dsc](../work/UniXNU-tb520fu/.work/uefi-sheng/Platforms/Lenovo/tb520fuPkg/tb520fu.dsc)（3） 计数与计时待判 L59、崩溃与留存 L128、统计与观测 L129

<a id="m28"></a>

## UFS

- [tree/refer/ShengUfsPort/CompletionWait.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/CompletionWait.h)（2） 计数与计时待判 L18
- [tree/refer/ShengUfsPort/NativeUfs.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/NativeUfs.cpp)（404） 统计与观测 L50、轨迹与检查点 L60、探测与异常待判 L66、转储与采样 L87、计数与计时待判 L309、开关 L1135、输出 L2751
- [tree/refer/ShengUfsPort/RootCommands.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/RootCommands.h)（42） 计数与计时待判 L50、统计与观测 L113
- [tree/refer/ShengUfsPort/RootDiagnostics.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/RootDiagnostics.h)（5） 统计与观测 L4、计数与计时待判 L7
- [tree/refer/ShengUfsPort/RootLayout.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/RootLayout.h)（13） 计数与计时待判 L16、统计与观测 L63
- [tree/refer/ShengUfsPort/RootQueue.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/RootQueue.h)（3） 计数与计时待判 L10、统计与观测 L57
- [tree/refer/ShengUfsPort/RootTransportLayout.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/RootTransportLayout.h)（2） 计数与计时待判 L21
- [tree/refer/ShengUfsPort/SmmuTakeover.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/SmmuTakeover.h)（2） 计数与计时待判 L85
- [tree/refer/ShengUfsPort/VerifiedTableCache.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/VerifiedTableCache.h)（4） 统计与观测 L32、计数与计时待判 L158
- [tree/refer/ShengUfsPort/tests/CompletionWait.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/CompletionWait.cpp)（16） 探测与异常待判 L25
- [tree/refer/ShengUfsPort/tests/RootCommands.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/RootCommands.cpp)（68） 计数与计时待判 L14、探测与异常待判 L30、统计与观测 L126
- [tree/refer/ShengUfsPort/tests/RootCommandsArm64.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/RootCommandsArm64.cpp)（13） 统计与观测 L21、计数与计时待判 L25
- [tree/refer/ShengUfsPort/tests/RootCommandsBridge.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/RootCommandsBridge.cpp)（10） 统计与观测 L17、计数与计时待判 L20、探测与异常待判 L43、转储与采样 L82
- [tree/refer/ShengUfsPort/tests/RootDiagnostics.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/RootDiagnostics.cpp)（23） 统计与观测 L11、探测与异常待判 L32
- [tree/refer/ShengUfsPort/tests/RootLayout.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/RootLayout.cpp)（10） 统计与观测 L14、探测与异常待判 L24、输出 L121
- [tree/refer/ShengUfsPort/tests/RootPublication.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/RootPublication.cpp)（23） 探测与异常待判 L24
- [tree/refer/ShengUfsPort/tests/RootWindowRead.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/RootWindowRead.cpp)（25） 探测与异常待判 L34
- [tree/refer/ShengUfsPort/tests/SmmuTakeover.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/SmmuTakeover.cpp)（38） 探测与异常待判 L14
- [tree/refer/ShengUfsPort/tests/TransferPoll.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/TransferPoll.cpp)（12） 探测与异常待判 L15
- [tree/refer/ShengUfsPort/tests/VerifiedTableCache.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/VerifiedTableCache.cpp)（31） 探测与异常待判 L40、计数与计时待判 L74、输出 L184
- [tree/refer/ShengUfsPort/tests/check_arm64_root_commands.py](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/check_arm64_root_commands.py)（8） 探测与异常待判 L19、转储与采样 L88、统计与观测 L104
- [tree/refer/ShengUfsPort/tests/check_legacy_descriptors.py](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/check_legacy_descriptors.py)（3） 探测与异常待判 L48、转储与采样 L91
- [tree/refer/ShengUfsPort/tests/check_qemu_root_commands.py](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/check_qemu_root_commands.py)（48） 转储与采样 L45、探测与异常待判 L62、统计与观测 L209
- [tree/refer/ShengUfsPort/tests/check_root_path_host.py](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/check_root_path_host.py)（4） 统计与观测 L17
- [tree/refer/ShengUfsPort/tests/root_path_fixture.py](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/refer/ShengUfsPort/tests/root_path_fixture.py)（5） 探测与异常待判 L85

<a id="m29"></a>

## UniXNU

- [.work/UniXNU/package/UniXNUPkg/Application/UniXNU/UniXNU.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Application/UniXNU/UniXNU.c)（3） 轨迹与检查点 L18
- [.work/UniXNU/package/UniXNUPkg/Driver/AdvancedLogDxe/AdvancedLogDxe.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Driver/AdvancedLogDxe/AdvancedLogDxe.c)（20） 计数与计时待判 L269、输出 L411
- [.work/UniXNU/package/UniXNUPkg/Driver/AdvancedLogDxe/AdvancedLogDxe.inf](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Driver/AdvancedLogDxe/AdvancedLogDxe.inf)（1） 统计与观测 L34
- [.work/UniXNU/package/UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.c)（6） 轨迹与检查点 L35、输出 L161
- [.work/UniXNU/package/UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf)（1） 统计与观测 L34
- [.work/UniXNU/package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.c)（6） 输出 L158
- [.work/UniXNU/package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.inf](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.inf)（1） 统计与观测 L18
- [.work/UniXNU/package/UniXNUPkg/Include/Protocol/UniXNULoader.h](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Include/Protocol/UniXNULoader.h)（1） 计数与计时待判 L51
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Boot.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Boot.c)（22） 输出 L21、计数与计时待判 L56
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Config.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Config.c)（50） 输出 L86、计数与计时待判 L166、探测与异常待判 L1591
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Inject.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Inject.c)（31） 统计与观测 L71、计数与计时待判 L83、输出 L87
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Internal.h](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Internal.h)（14） 输出 L52、计数与计时待判 L130、统计与观测 L393
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Kext.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Kext.c)（12） 输出 L120、计数与计时待判 L124
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Main.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Main.c)（22） 输出 L26、统计与观测 L59、计数与计时待判 L91
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Menu.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Menu.c)（28） 计数与计时待判 L96、输出 L134
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Slice.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Slice.c)（3） 输出 L290、计数与计时待判 L315
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Toml.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Toml.c)（1） 计数与计时待判 L261
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Ui.c](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/Ui.c)（10） 轨迹与检查点 L23、计数与计时待判 L504、输出 L693
- [.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/UniXNULib.inf](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/Library/UniXNULib/UniXNULib.inf)（2） 统计与观测 L38
- [.work/UniXNU/package/UniXNUPkg/UniXNUPkg.dsc](../work/UniXNU-tb520fu/.work/UniXNU/package/UniXNUPkg/UniXNUPkg.dsc)（5） 统计与观测 L36

<a id="m30"></a>

## UsbCdc

- [.work/lapis/early143/CdcDwc3.c](../work/UniXNU-tb520fu/.work/lapis/early143/CdcDwc3.c)（13） 轨迹与检查点 L956
- [.work/lapis/perf03/CdcXnu.c](../work/UniXNU-tb520fu/.work/lapis/perf03/CdcXnu.c)（256） 转储与采样 L37、统计与观测 L95、探测与异常待判 L171、轨迹与检查点 L195、输出 L207、计数与计时待判 L310、开关 L1843、崩溃与留存 L2279
- [package/Tb710fuUsbCdc/CdcDwc3.h](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcDwc3.h)（2） 轨迹与检查点 L114
- [package/Tb710fuUsbCdc/CdcHardware.h](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcHardware.h)（9） 计数与计时待判 L163、探测与异常待判 L235
- [package/Tb710fuUsbCdc/CdcKernelTap.c](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcKernelTap.c)（20） 计数与计时待判 L9、转储与采样 L11
- [package/Tb710fuUsbCdc/CdcKernelTap.h](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcKernelTap.h)（8） 转储与采样 L7
- [package/Tb710fuUsbCdc/CdcLogRing.c](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcLogRing.c)（16） 转储与采样 L3、计数与计时待判 L15
- [package/Tb710fuUsbCdc/CdcLogRing.h](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcLogRing.h)（10） 转储与采样 L7
- [package/Tb710fuUsbCdc/CdcQcomRpmh.h](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcQcomRpmh.h)（7） 计数与计时待判 L24
- [package/Tb710fuUsbCdc/CdcTransportGuard.c](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcTransportGuard.c)（19） 转储与采样 L11
- [package/Tb710fuUsbCdc/CdcTransportGuard.h](../work/UniXNU-tb520fu/package/Tb710fuUsbCdc/CdcTransportGuard.h)（2） 转储与采样 L43

<a id="m31"></a>

## WiFi

- [.work/lapis/early195/nw_mainline.c](../work/UniXNU-tb520fu/.work/lapis/early195/nw_mainline.c)（36） 计数与计时待判 L14、转储与采样 L48、统计与观测 L73、输出 L75
- [.work/lapis/early195/nw_netdev.c](../work/UniXNU-tb520fu/.work/lapis/early195/nw_netdev.c)（9） 统计与观测 L26、输出 L254、计数与计时待判 L333
- [.work/lapis/early197/src/drivers/Ath12kWifi/src/nw_cfg80211_control.c](../work/UniXNU-tb520fu/.work/lapis/early197/src/drivers/Ath12kWifi/src/nw_cfg80211_control.c)（29） 统计与观测 L13、转储与采样 L19、输出 L114
- [drivers/Ath12kWifi/include/nw_abi.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/include/nw_abi.h)（7） 统计与观测 L35、计数与计时待判 L41
- [drivers/Ath12kWifi/include/nw_control_endpoint.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/include/nw_control_endpoint.h)（2） 统计与观测 L20
- [drivers/Ath12kWifi/src/nw_cfg80211_control.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_cfg80211_control.h)（2） 统计与观测 L6
- [drivers/Ath12kWifi/src/nw_control.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_control.c)（2） 统计与观测 L17
- [drivers/Ath12kWifi/src/nw_debug.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_debug.c)（7） 输出 L9、统计与观测 L14
- [drivers/Ath12kWifi/src/nw_mac80211.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_mac80211.c)（7） 输出 L31、探测与异常待判 L162
- [drivers/Ath12kWifi/src/nw_mac80211.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_mac80211.h)（1） 输出 L15
- [drivers/Ath12kWifi/src/nw_mainline.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_mainline.h)（1） 输出 L13
- [drivers/Ath12kWifi/src/nw_mhi.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_mhi.c)（2） 崩溃与留存 L30、输出 L85
- [drivers/Ath12kWifi/src/nw_net.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_net.c)（17） 统计与观测 L18、计数与计时待判 L90
- [drivers/Ath12kWifi/src/nw_pci.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_pci.c)（1） 输出 L61
- [drivers/Ath12kWifi/src/nw_qrtr.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_qrtr.c)（3） 输出 L124
- [drivers/Ath12kWifi/src/nw_qrtr_mhi.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_qrtr_mhi.c)（5） 输出 L16、计数与计时待判 L27
- [drivers/Ath12kWifi/src/nw_sta.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_sta.c)（58） 统计与观测 L72、计数与计时待判 L74、输出 L97
- [drivers/Ath12kWifi/src/nw_wifi.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/src/nw_wifi.c)（50） 统计与观测 L22、输出 L46、计数与计时待判 L65、转储与采样 L198
- [drivers/Ath12kWifi/userspace/driver_sheng.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/userspace/driver_sheng.c)（1） 探测与异常待判 L116
- [drivers/Ath12kWifi/userspace/nw_supplicant_frontend.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/userspace/nw_supplicant_frontend.c)（3） 计数与计时待判 L48

<a id="m32"></a>

## WiFi shim

- [drivers/Ath12kWifi/shim/crypto/common.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/crypto/common.h)（1） 转储与采样 L18
- [drivers/Ath12kWifi/shim/include/linux/debugfs.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/include/linux/debugfs.h)（6） 统计与观测 L3
- [drivers/Ath12kWifi/shim/include/linux/u64_stats_sync.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/include/linux/u64_stats_sync.h)（11） 统计与观测 L4
- [drivers/Ath12kWifi/shim/include/lx.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/include/lx.h)（7） 输出 L125、计数与计时待判 L227、轨迹与检查点 L428
- [drivers/Ath12kWifi/shim/include/lx_net.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/include/lx_net.h)（1） 轨迹与检查点 L39
- [drivers/Ath12kWifi/shim/include/lx_os.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/include/lx_os.h)（17） 计数与计时待判 L12、输出 L99、转储与采样 L139
- [drivers/Ath12kWifi/shim/include/lx_pci.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/include/lx_pci.h)（2） 探测与异常待判 L182、转储与采样 L260
- [drivers/Ath12kWifi/shim/include/lx_skb.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/include/lx_skb.h)（7） 计数与计时待判 L59、统计与观测 L65、输出 L101
- [drivers/Ath12kWifi/shim/mhi/trace.h](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/mhi/trace.h)（17） 轨迹与检查点 L2
- [drivers/Ath12kWifi/shim/src/lx_rt.c](../work/UniXNU-tb520fu/drivers/Ath12kWifi/shim/src/lx_rt.c)（16） 轨迹与检查点 L24、计数与计时待判 L39、输出 L183、转储与采样 L185、探测与异常待判 L447

<a id="m33"></a>

## WiFi 生成

- [.work/lapis/early195/lapis_sfr.h](../work/UniXNU-tb520fu/.work/lapis/early195/lapis_sfr.h)（5） 崩溃与留存 L2
- [.work/lapis/early203/prepare.sh](../work/UniXNU-tb520fu/.work/lapis/early203/prepare.sh)（41） 轨迹与检查点 L12、探测与异常待判 L23、转储与采样 L137、统计与观测 L141、输出 L176、崩溃与留存 L233
- [drivers/Ath12kWifi/tools/apply-ath12k-patches.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/apply-ath12k-patches.py)（1） 转储与采样 L38
- [drivers/Ath12kWifi/tools/apply-os-patches.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/apply-os-patches.py)（1） 转储与采样 L26
- [drivers/Ath12kWifi/tools/ath12k-missing.sh](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/ath12k-missing.sh)（1） 轨迹与检查点 L6
- [drivers/Ath12kWifi/tools/build-ath12k.sh](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/build-ath12k.sh)（1） 轨迹与检查点 L6
- [drivers/Ath12kWifi/tools/build-supplicant.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/build-supplicant.py)（1） 转储与采样 L45
- [drivers/Ath12kWifi/tools/check-ath12k.sh](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/check-ath12k.sh)（2） 轨迹与检查点 L9
- [drivers/Ath12kWifi/tools/check-mac80211.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/check-mac80211.py)（2） 转储与采样 L46
- [drivers/Ath12kWifi/tools/check-mainline-link.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/check-mainline-link.py)（6） 探测与异常待判 L18、转储与采样 L47
- [drivers/Ath12kWifi/tools/check-mhi.sh](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/check-mhi.sh)（1） 轨迹与检查点 L7
- [drivers/Ath12kWifi/tools/fetch-sources.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/fetch-sources.py)（1） 转储与采样 L107
- [drivers/Ath12kWifi/tools/patches/ath12k-station-vdev-start-once.patch](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/patches/ath12k-station-vdev-start-once.patch)（1） 输出 L76
- [drivers/Ath12kWifi/tools/prepare-cfg80211-events.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/prepare-cfg80211-events.py)（2） 探测与异常待判 L19、转储与采样 L62
- [drivers/Ath12kWifi/tools/prepare-cfg80211-native.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/prepare-cfg80211-native.py)（2） 转储与采样 L28
- [drivers/Ath12kWifi/tools/prepare-mac80211.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/prepare-mac80211.py)（7） 轨迹与检查点 L20、转储与采样 L35
- [drivers/Ath12kWifi/tools/prepare-supplicant.py](../work/UniXNU-tb520fu/drivers/Ath12kWifi/tools/prepare-supplicant.py)（1） 转储与采样 L77

<a id="m34"></a>

## Wifi

- [.work/lapis/early197/src/package/Tb710fuWifi/Tb710fuWifiApple80211.cpp](../work/UniXNU-tb520fu/.work/lapis/early197/src/package/Tb710fuWifi/Tb710fuWifiApple80211.cpp)（114） 输出 L52、计数与计时待判 L111、转储与采样 L295、统计与观测 L944、开关 L1045
- [.work/lapis/early197/src/package/Tb710fuWifi/Tb710fuWifiDriver.cpp](../work/UniXNU-tb520fu/.work/lapis/early197/src/package/Tb710fuWifi/Tb710fuWifiDriver.cpp)（161） 统计与观测 L61、输出 L97、开关 L310、计数与计时待判 L395、探测与异常待判 L1974
- [package/Tb710fuWifi/Tb710fuWifiFirmware.c](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiFirmware.c)（25） 计数与计时待判 L34
- [package/Tb710fuWifi/Tb710fuWifiManifest.c](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiManifest.c)（1） 统计与观测 L74
- [package/Tb710fuWifi/Tb710fuWifiManifest.h](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiManifest.h)（1） 统计与观测 L47
- [package/Tb710fuWifi/Tb710fuWifiMhi.c](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiMhi.c)（1） 崩溃与留存 L105
- [package/Tb710fuWifi/Tb710fuWifiMhi.h](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiMhi.h)（2） 崩溃与留存 L45
- [package/Tb710fuWifi/Tb710fuWifiNet.cpp](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiNet.cpp)（18） 统计与观测 L35、计数与计时待判 L73、输出 L364
- [package/Tb710fuWifi/Tb710fuWifiPcie.cpp](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiPcie.cpp)（7） 输出 L19、统计与观测 L346
- [package/Tb710fuWifi/Tb710fuWifiPcie.h](../work/UniXNU-tb520fu/package/Tb710fuWifi/Tb710fuWifiPcie.h)（1） 统计与观测 L18

<a id="m35"></a>

## XNU 上游补丁

- [.work/UniXNU/patches/xnu-12377/bcm2837-machine-config.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/bcm2837-machine-config.patch)（3） 统计与观测 L123
- [.work/UniXNU/patches/xnu-12377/darwin26-kpi.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/darwin26-kpi.patch)（2） 探测与异常待判 L456、计数与计时待判 L512
- [.work/UniXNU/patches/xnu-12377/darwin26-shared-region.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/darwin26-shared-region.patch)（1） 计数与计时待判 L14
- [.work/UniXNU/patches/xnu-12377/fileset-unmapped-call.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/fileset-unmapped-call.patch)（1） 探测与异常待判 L17
- [.work/UniXNU/patches/xnu-12377/mockfs-test-file.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/mockfs-test-file.patch)（1） 探测与异常待判 L19
- [.work/UniXNU/patches/xnu-12377/native-4k-shared-region-slide.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/native-4k-shared-region-slide.patch)（12） 计数与计时待判 L45、探测与异常待判 L372
- [.work/UniXNU/patches/xnu-12377/native-4k-signature-hash-cache.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/native-4k-signature-hash-cache.patch)（9） 计数与计时待判 L37、探测与异常待判 L243
- [.work/UniXNU/patches/xnu-12377/native-lookup-trace.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/native-lookup-trace.patch)（7） 统计与观测 L13、计数与计时待判 L14
- [.work/UniXNU/patches/xnu-12377/native-modload-lock-order.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/native-modload-lock-order.patch)（1） 输出 L35
- [.work/UniXNU/patches/xnu-12377/native-security-init.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/native-security-init.patch)（4） 探测与异常待判 L48、输出 L78
- [.work/UniXNU/patches/xnu-12377/native-text-fixup.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/native-text-fixup.patch)（13） 计数与计时待判 L34、输出 L120
- [.work/UniXNU/patches/xnu-12377/native-work-interval-trace.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/native-work-interval-trace.patch)（8） 统计与观测 L13、计数与计时待判 L14
- [.work/UniXNU/patches/xnu-12377/null-root-media.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/null-root-media.patch)（1） 探测与异常待判 L13
- [.work/UniXNU/patches/xnu-12377/offline-component-load-probes.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/offline-component-load-probes.patch)（37） 轨迹与检查点 L16、探测与异常待判 L22、开关 L25
- [.work/UniXNU/patches/xnu-12377/offline-legacy-start.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/offline-legacy-start.patch)（2） 探测与异常待判 L15
- [.work/UniXNU/patches/xnu-12377/offline-owner-boot-manifest.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/offline-owner-boot-manifest.patch)（2） 计数与计时待判 L50
- [.work/UniXNU/patches/xnu-12377/offline-owner-root-binding-audit.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/offline-owner-root-binding-audit.patch)（8） 轨迹与检查点 L16
- [.work/UniXNU/patches/xnu-12377/offline-owner-root-crypto-probe.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/offline-owner-root-crypto-probe.patch)（3） 探测与异常待判 L11、开关 L13
- [.work/UniXNU/patches/xnu-12377/offline-owner-systemos-mount.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/offline-owner-systemos-mount.patch)（5） 轨迹与检查点 L35、探测与异常待判 L279
- [.work/UniXNU/patches/xnu-12377/offline-owner-z-air-init.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/offline-owner-z-air-init.patch)（3） 开关 L11、探测与异常待判 L12
- [.work/UniXNU/patches/xnu-12377/source-corecrypto14-bootstrap.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/source-corecrypto14-bootstrap.patch)（8） 探测与异常待判 L63、开关 L108
- [.work/UniXNU/patches/xnu-12377/source-pthread-bootstrap.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/source-pthread-bootstrap.patch)（1） 探测与异常待判 L26
- [.work/UniXNU/patches/xnu-12377/zzy-native-gpu-addon-mount.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/zzy-native-gpu-addon-mount.patch)（1） 开关 L301
- [.work/UniXNU/patches/xnu-12377/zzy-staged-system-apps.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/zzy-staged-system-apps.patch)（6） 轨迹与检查点 L27、开关 L256
- [.work/UniXNU/patches/xnu-12377/zzyb-native-cryptex-os-view.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/zzyb-native-cryptex-os-view.patch)（3） 轨迹与检查点 L97
- [.work/UniXNU/patches/xnu-12377/zzyc-owner-skip-launch-constraints.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/zzyc-owner-skip-launch-constraints.patch)（1） 开关 L26
- [.work/UniXNU/patches/xnu-12377/zzz-boot-progress.patch](../work/UniXNU-tb520fu/.work/UniXNU/patches/xnu-12377/zzz-boot-progress.patch)（63） 轨迹与检查点 L14、探测与异常待判 L100

<a id="m36"></a>

## XNU 补丁队列

- [.work/lapis/early214/core/0002-tb710fu-gate-optional-exit-trace.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0002-tb710fu-gate-optional-exit-trace.patch)（1） 轨迹与检查点 L15
- [.work/lapis/early214/core/0005-tb710fu-cdc-kernel-log-tap.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0005-tb710fu-cdc-kernel-log-tap.patch)（9） 转储与采样 L18、轨迹与检查点 L19
- [.work/lapis/early214/core/0012-tb710fu-lockdown-mode-state-public.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0012-tb710fu-lockdown-mode-state-public.patch)（1） 控制接口 L16
- [.work/lapis/early214/core/0013-tb710fu-macos-desiredvnodes.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0013-tb710fu-macos-desiredvnodes.patch)（1） 开关 L17
- [.work/lapis/early214/core/0014-tb710fu-panic-cdc-persist.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0014-tb710fu-panic-cdc-persist.patch)（15） 输出 L19、崩溃与留存 L37
- [.work/lapis/early214/core/0015-tb710fu-watchdogd-critical-exit.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0015-tb710fu-watchdogd-critical-exit.patch)（2） 开关 L103、输出 L113
- [.work/lapis/early214/core/0017-tb710fu-vmm-present-proc-filter.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0017-tb710fu-vmm-present-proc-filter.patch)（3） 开关 L74、计数与计时待判 L93
- [.work/lapis/early214/core/0019-tb710fu-macos-idle-compressor.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0019-tb710fu-macos-idle-compressor.patch)（17） 计数与计时待判 L112、输出 L223、开关 L261
- [.work/lapis/early214/core/0021-tb710fu-adhoc-library-validation.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0021-tb710fu-adhoc-library-validation.patch)（2） 开关 L26
- [.work/lapis/early214/core/0025-tb710fu-platform-sleep.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0025-tb710fu-platform-sleep.patch)（2） 计数与计时待判 L52
- [.work/lapis/early214/core/0026-tb710fu-necp-allow-local-network.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0026-tb710fu-necp-allow-local-network.patch)（1） 控制接口 L23
- [.work/lapis/early214/core/0052-lapis-kqueue-discover-only.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0052-lapis-kqueue-discover-only.patch)（1） 探测与异常待判 L201
- [.work/lapis/early214/core/0053-lapis-outside-best-cluster.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0053-lapis-outside-best-cluster.patch)（3） 计数与计时待判 L13
- [.work/lapis/early214/core/0054-lapis-freeze.patch](../work/UniXNU-tb520fu/.work/lapis/early214/core/0054-lapis-freeze.patch)（3） 崩溃与留存 L7

<a id="m37"></a>

## 上游 GOP

- [.work/UniXNU/drivers/GopFramebuffer/NativeGOPPresenter.cpp](../work/UniXNU-tb520fu/.work/UniXNU/drivers/GopFramebuffer/NativeGOPPresenter.cpp)（23） 计数与计时待判 L13、统计与观测 L18、开关 L107
- [.work/UniXNU/drivers/GopFramebuffer/NativeGpuTrace.h](../work/UniXNU-tb520fu/.work/UniXNU/drivers/GopFramebuffer/NativeGpuTrace.h)（23） 轨迹与检查点 L2
- [.work/UniXNU/drivers/GopFramebuffer/NativeLegacyDisplay.cpp](../work/UniXNU-tb520fu/.work/UniXNU/drivers/GopFramebuffer/NativeLegacyDisplay.cpp)（148） 轨迹与检查点 L1、统计与观测 L30、计数与计时待判 L94、开关 L115、转储与采样 L189、输出 L875
- [.work/UniXNU/drivers/GopFramebuffer/NativeLegacyRequest.h](../work/UniXNU-tb520fu/.work/UniXNU/drivers/GopFramebuffer/NativeLegacyRequest.h)（13） 计数与计时待判 L33
- [.work/UniXNU/drivers/GopFramebuffer/NativeMobileDisplay.cpp](../work/UniXNU-tb520fu/.work/UniXNU/drivers/GopFramebuffer/NativeMobileDisplay.cpp)（94） 计数与计时待判 L16、探测与异常待判 L24
- [.work/UniXNU/drivers/GopFramebuffer/Test/check-fence-wait.py](../work/UniXNU-tb520fu/.work/UniXNU/drivers/GopFramebuffer/Test/check-fence-wait.py)（34） 轨迹与检查点 L43、探测与异常待判 L72
- [.work/UniXNU/drivers/GopFramebuffer/Test/request-state.c](../work/UniXNU-tb520fu/.work/UniXNU/drivers/GopFramebuffer/Test/request-state.c)（54） 探测与异常待判 L6

<a id="m38"></a>

## 主机工具

- [tools/adt_set_defaults.py](../work/UniXNU-tb520fu/tools/adt_set_defaults.py)（1） 计数与计时待判 L84
- [tools/check_adt_identity.py](../work/UniXNU-tb520fu/tools/check_adt_identity.py)（3） 计数与计时待判 L45
- [tools/ci_cache.py](../work/UniXNU-tb520fu/tools/ci_cache.py)（30） 计数与计时待判 L296、转储与采样 L600、轨迹与检查点 L639、探测与异常待判 L648
- [tools/ci_early_report.py](../work/UniXNU-tb520fu/tools/ci_early_report.py)（4） 统计与观测 L15、转储与采样 L73
- [tools/ci_firmware.py](../work/UniXNU-tb520fu/tools/ci_firmware.py)（37） 转储与采样 L15、崩溃与留存 L29、统计与观测 L30、轨迹与检查点 L246
- [tools/ci_kernel.py](../work/UniXNU-tb520fu/tools/ci_kernel.py)（27） 转储与采样 L34、统计与观测 L246
- [tools/ci_userdata.py](../work/UniXNU-tb520fu/tools/ci_userdata.py)（3） 转储与采样 L189
- [tools/github_admin.py](../work/UniXNU-tb520fu/tools/github_admin.py)（2） 转储与采样 L47
- [tools/linux/tb520fu/early42/package.sh](../work/UniXNU-tb520fu/tools/linux/tb520fu/early42/package.sh)（1） 轨迹与检查点 L12
- [tools/linux/tb520fu/early42/prepare.py](../work/UniXNU-tb520fu/tools/linux/tb520fu/early42/prepare.py)（4） 探测与异常待判 L16、轨迹与检查点 L47
- [tools/linux/tb520fu/early42/return.S](../work/UniXNU-tb520fu/tools/linux/tb520fu/early42/return.S)（4） 计数与计时待判 L11
- [tools/linux/tb520fu/ptrauth-null.patch](../work/UniXNU-tb520fu/tools/linux/tb520fu/ptrauth-null.patch)（3） 统计与观测 L57、探测与异常待判 L76
- [tools/package_source_storage.py](../work/UniXNU-tb520fu/tools/package_source_storage.py)（59） 计数与计时待判 L31、统计与观测 L66、转储与采样 L70、轨迹与检查点 L123、崩溃与留存 L126
- [tools/prepare_userdata_owner_policies.py](../work/UniXNU-tb520fu/tools/prepare_userdata_owner_policies.py)（11） 转储与采样 L313、计数与计时待判 L335
- [tools/repack_handoff_boot.py](../work/UniXNU-tb520fu/tools/repack_handoff_boot.py)（2） 转储与采样 L75
- [tools/repack_payload_adt.sh](../work/UniXNU-tb520fu/tools/repack_payload_adt.sh)（1） 探测与异常待判 L85
- [tools/sign_kernel_probe_pair.py](../work/UniXNU-tb520fu/tools/sign_kernel_probe_pair.py)（4） 统计与观测 L83、转储与采样 L136
- [tools/tb710fu-controls/autorotate.m](../work/UniXNU-tb520fu/tools/tb710fu-controls/autorotate.m)（23） 输出 L48、控制接口 L81、计数与计时待判 L204
- [tools/verify/tb520fu/build_early.py](../work/UniXNU-tb520fu/tools/verify/tb520fu/build_early.py)（1） 转储与采样 L112
- [tools/verify/tb520fu/build_shim_fat.py](../work/UniXNU-tb520fu/tools/verify/tb520fu/build_shim_fat.py)（6） 轨迹与检查点 L31、统计与观测 L35、转储与采样 L85
- [tools/verify/tb520fu/check_fixups.py](../work/UniXNU-tb520fu/tools/verify/tb520fu/check_fixups.py)（5） 探测与异常待判 L7
- [tools/verify/tb520fu/prepare_e11.py](../work/UniXNU-tb520fu/tools/verify/tb520fu/prepare_e11.py)（10） 探测与异常待判 L64、轨迹与检查点 L76、输出 L81、转储与采样 L95
- [tools/verify/verify_adt.py](../work/UniXNU-tb520fu/tools/verify/verify_adt.py)（4） 计数与计时待判 L46、转储与采样 L250
- [tools/verify/verify_baseline.py](../work/UniXNU-tb520fu/tools/verify/verify_baseline.py)（1） 转储与采样 L186
- [tools/verify/verify_kernel_l1.py](../work/UniXNU-tb520fu/tools/verify/verify_kernel_l1.py)（6） 轨迹与检查点 L41、转储与采样 L80
- [tools/verify/verify_kernel_l2.py](../work/UniXNU-tb520fu/tools/verify/verify_kernel_l2.py)（1） 转储与采样 L57
- [tools/verify/verify_lapis_adt.py](../work/UniXNU-tb520fu/tools/verify/verify_lapis_adt.py)（16） 转储与采样 L13
- [tools/verify_cdc_integration.py](../work/UniXNU-tb520fu/tools/verify_cdc_integration.py)（6） 计数与计时待判 L6、转储与采样 L11
- [tools/verify_kernel.py](../work/UniXNU-tb520fu/tools/verify_kernel.py)（3） 转储与采样 L97、统计与观测 L130
- [tools/verify_storage_integration.py](../work/UniXNU-tb520fu/tools/verify_storage_integration.py)（5） 计数与计时待判 L44、轨迹与检查点 L92

<a id="m39"></a>

## 固件补丁

- [firmware/patches/0001-simplefb-validate-region-and-propagate-gop-errors.patch](../work/UniXNU-tb520fu/firmware/patches/0001-simplefb-validate-region-and-propagate-gop-errors.patch)（6） 输出 L29
- [firmware/patches/0002-darwinboot-lzma-kernel.patch](../work/UniXNU-tb520fu/firmware/patches/0002-darwinboot-lzma-kernel.patch)（2） 输出 L192
- [firmware/patches/0003-unixnu-menu-tools.patch](../work/UniXNU-tb520fu/firmware/patches/0003-unixnu-menu-tools.patch)（3） 计数与计时待判 L17、输出 L40
- [firmware/patches/0005-unixnu-skip-second-menu.patch](../work/UniXNU-tb520fu/firmware/patches/0005-unixnu-skip-second-menu.patch)（4） 计数与计时待判 L13、输出 L18
- [firmware/patches/0008-unixnu-lapis-report.patch](../work/UniXNU-tb520fu/firmware/patches/0008-unixnu-lapis-report.patch)（5） 计数与计时待判 L96
- [firmware/patches/0009-unixnu-lapis-shim-fat.patch](../work/UniXNU-tb520fu/firmware/patches/0009-unixnu-lapis-shim-fat.patch)（1） 计数与计时待判 L79
- [firmware/patches/0010-darwinboot-lapis-bands.patch](../work/UniXNU-tb520fu/firmware/patches/0010-darwinboot-lapis-bands.patch)（4） 轨迹与检查点 L74、输出 L96
- [firmware/patches/0011-darwinboot-lapis-retention.patch](../work/UniXNU-tb520fu/firmware/patches/0011-darwinboot-lapis-retention.patch)（4） 输出 L23
- [firmware/patches/0012-darwinboot-lapis-stages.patch](../work/UniXNU-tb520fu/firmware/patches/0012-darwinboot-lapis-stages.patch)（4） 输出 L29
- [firmware/patches/0013-darwinboot-lapis-frame.patch](../work/UniXNU-tb520fu/firmware/patches/0013-darwinboot-lapis-frame.patch)（5） 输出 L21
- [firmware/patches/0014-darwinboot-lapis-kc.patch](../work/UniXNU-tb520fu/firmware/patches/0014-darwinboot-lapis-kc.patch)（6） 输出 L20
- [firmware/patches/0015-darwinboot-lapis-compact.patch](../work/UniXNU-tb520fu/firmware/patches/0015-darwinboot-lapis-compact.patch)（5） 输出 L23
- [firmware/patches/0016-darwinboot-lapis-fixups.patch](../work/UniXNU-tb520fu/firmware/patches/0016-darwinboot-lapis-fixups.patch)（5） 输出 L66
- [firmware/patches/0018-darwinboot-lapis-stage-reader.patch](../work/UniXNU-tb520fu/firmware/patches/0018-darwinboot-lapis-stage-reader.patch)（8） 轨迹与检查点 L128、输出 L133
- [firmware/patches/0019-darwinboot-lapis-cpu.patch](../work/UniXNU-tb520fu/firmware/patches/0019-darwinboot-lapis-cpu.patch)（6） 输出 L8
- [firmware/patches/0021-darwinboot-lapis-split.patch](../work/UniXNU-tb520fu/firmware/patches/0021-darwinboot-lapis-split.patch)（6） 输出 L8
- [firmware/patches/0023-darwinboot-lapis-cluster.patch](../work/UniXNU-tb520fu/firmware/patches/0023-darwinboot-lapis-cluster.patch)（6） 输出 L8
- [firmware/patches/0024-darwinboot-lapis-kdebug.patch](../work/UniXNU-tb520fu/firmware/patches/0024-darwinboot-lapis-kdebug.patch)（6） 输出 L15
- [firmware/patches/0025-darwinboot-lapis-vmtrace.patch](../work/UniXNU-tb520fu/firmware/patches/0025-darwinboot-lapis-vmtrace.patch)（7） 输出 L8
- [firmware/patches/0026-darwinboot-lapis-pages.patch](../work/UniXNU-tb520fu/firmware/patches/0026-darwinboot-lapis-pages.patch)（9） 输出 L8
- [firmware/patches/0028-darwinboot-lapis-memlimit.patch](../work/UniXNU-tb520fu/firmware/patches/0028-darwinboot-lapis-memlimit.patch)（9） 输出 L8
- [firmware/patches/0030-darwinboot-lapis-vm-reader.patch](../work/UniXNU-tb520fu/firmware/patches/0030-darwinboot-lapis-vm-reader.patch)（6） 输出 L141
- [firmware/patches/0032-darwinboot-lapis-bootstrap-reader.patch](../work/UniXNU-tb520fu/firmware/patches/0032-darwinboot-lapis-bootstrap-reader.patch)（10） 输出 L22
- [firmware/patches/0034-darwinboot-lapis-screen.patch](../work/UniXNU-tb520fu/firmware/patches/0034-darwinboot-lapis-screen.patch)（10） 输出 L8
- [firmware/patches/0036-darwinboot-lapis-commpage.patch](../work/UniXNU-tb520fu/firmware/patches/0036-darwinboot-lapis-commpage.patch)（10） 输出 L8
- [firmware/patches/0038-darwinboot-lapis-trace.patch](../work/UniXNU-tb520fu/firmware/patches/0038-darwinboot-lapis-trace.patch)（10） 输出 L8

<a id="m40"></a>

## 早期报告

- [diagnostics/early-report/Compat.h](../work/UniXNU-tb520fu/diagnostics/early-report/Compat.h)（4） 输出 L30、统计与观测 L31、探测与异常待判 L33
- [diagnostics/early-report/Entry.S](../work/UniXNU-tb520fu/diagnostics/early-report/Entry.S)（75） 统计与观测 L6
- [diagnostics/early-report/Report.c](../work/UniXNU-tb520fu/diagnostics/early-report/Report.c)（268） 统计与观测 L9、转储与采样 L64、计数与计时待判 L98、轨迹与检查点 L265
- [diagnostics/early-report/Report.h](../work/UniXNU-tb520fu/diagnostics/early-report/Report.h)（16） 探测与异常待判 L9、计数与计时待判 L11、统计与观测 L19
- [diagnostics/early-report/Test/host_report.py](../work/UniXNU-tb520fu/diagnostics/early-report/Test/host_report.py)（92） 计数与计时待判 L14、探测与异常待判 L15、统计与观测 L19、转储与采样 L35、轨迹与检查点 L69、崩溃与留存 L76

<a id="m41"></a>

## 板级补丁

- [patches/iris33/caihong-vpu33.patch](../work/UniXNU-tb520fu/patches/iris33/caihong-vpu33.patch)（10） 计数与计时待判 L121、统计与观测 L250
- [patches/llvm/llvm-ptrauth-null-values.patch](../work/UniXNU-tb520fu/patches/llvm/llvm-ptrauth-null-values.patch)（4） 探测与异常待判 L44、统计与观测 L60
- [patches/mesa/opd2404-a7xx-ir3-quirks.patch](../work/UniXNU-tb520fu/patches/mesa/opd2404-a7xx-ir3-quirks.patch)（2） 探测与异常待判 L131
- [patches/native-metal/0001-reflect-air-stage-input-attributes.patch](../work/UniXNU-tb520fu/patches/native-metal/0001-reflect-air-stage-input-attributes.patch)（4） 计数与计时待判 L22
- [patches/native-metal/0002-vfd-convert-int-vertex-attr-to-float-stage-in.patch](../work/UniXNU-tb520fu/patches/native-metal/0002-vfd-convert-int-vertex-attr-to-float-stage-in.patch)（1） 计数与计时待判 L38
- [patches/native-metal/0004-universal-high-refresh-rate-displaylink-unlock.patch](../work/UniXNU-tb520fu/patches/native-metal/0004-universal-high-refresh-rate-displaylink-unlock.patch)（10） 计数与计时待判 L77、输出 L388
- [patches/native-metal/0005-a750-route-linear-color-passes-to-sysmem.patch](../work/UniXNU-tb520fu/patches/native-metal/0005-a750-route-linear-color-passes-to-sysmem.patch)（1） 计数与计时待判 L46
- [patches/native-metal/0008-refresh-recycled-video-surfaces.patch](../work/UniXNU-tb520fu/patches/native-metal/0008-refresh-recycled-video-surfaces.patch)（1） 计数与计时待判 L9
- [patches/native-metal/0011-weather-depth-and-arguments.patch](../work/UniXNU-tb520fu/patches/native-metal/0011-weather-depth-and-arguments.patch)（3） 计数与计时待判 L55、统计与观测 L148
- [patches/ufs/0002-transactional-handoff.patch](../work/UniXNU-tb520fu/patches/ufs/0002-transactional-handoff.patch)（78） 转储与采样 L12、计数与计时待判 L47、统计与观测 L49、探测与异常待判 L69、输出 L118、开关 L123
- [patches/ufs/0007-quiescent-counter-spin.patch](../work/UniXNU-tb520fu/patches/ufs/0007-quiescent-counter-spin.patch)（1） 计数与计时待判 L19
- [patches/ufs/0008-runtime-root-partition.patch](../work/UniXNU-tb520fu/patches/ufs/0008-runtime-root-partition.patch)（1） 开关 L24
- [patches/ufs/0011-root-settle-and-stage.patch](../work/UniXNU-tb520fu/patches/ufs/0011-root-settle-and-stage.patch)（1） 开关 L15
- [patches/ufs/0012-tb710fu-dpu-scanout.patch](../work/UniXNU-tb520fu/patches/ufs/0012-tb710fu-dpu-scanout.patch)（2） 计数与计时待判 L84、开关 L140
- [patches/ufs/0013-tb710fu-sm8650-ufs4-irq-zerocopy.patch](../work/UniXNU-tb520fu/patches/ufs/0013-tb710fu-sm8650-ufs4-irq-zerocopy.patch)（4） 计数与计时待判 L41、开关 L96
- [patches/ufs/0014-tb710fu-split-root-data-partition.patch](../work/UniXNU-tb520fu/patches/ufs/0014-tb710fu-split-root-data-partition.patch)（4） 开关 L27、计数与计时待判 L39
- [patches/xnu/gpu-abi/0003-tb710fu-bindfs-rootless-label.patch](../work/UniXNU-tb520fu/patches/xnu/gpu-abi/0003-tb710fu-bindfs-rootless-label.patch)（1） 输出 L33

<a id="m42"></a>

## 构建注入

- [.work/lapis/early114/services.py](../work/UniXNU-tb520fu/.work/lapis/early114/services.py)（12） 统计与观测 L192、计数与计时待判 L243、转储与采样 L379
- [.work/lapis/early197/wifi.py](../work/UniXNU-tb520fu/.work/lapis/early197/wifi.py)（8） 转储与采样 L179、统计与观测 L284、计数与计时待判 L285
- [.work/lapis/perf01/display.py](../work/UniXNU-tb520fu/.work/lapis/perf01/display.py)（344） 轨迹与检查点 L148、统计与观测 L266、输出 L441、计数与计时待判 L457、开关 L488、转储与采样 L985、探测与异常待判 L1263
- [scripts/audit-tb710fu-storage-abi.py](../work/UniXNU-tb520fu/scripts/audit-tb710fu-storage-abi.py)（27） 探测与异常待判 L36、统计与观测 L397、转储与采样 L416
- [scripts/build-tb710fu-a750.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-a750.py)（11） 计数与计时待判 L266、转储与采样 L396
- [scripts/build-tb710fu-adsp.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-adsp.py)（3） 转储与采样 L108
- [scripts/build-tb710fu-armcpu.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-armcpu.py)（9） 开关 L96、计数与计时待判 L115、探测与异常待判 L175、转储与采样 L274
- [scripts/build-tb710fu-audio-hal.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-audio-hal.py)（2） 计数与计时待判 L23、转储与采样 L49
- [scripts/build-tb710fu-audio.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-audio.py)（3） 转储与采样 L163
- [scripts/build-tb710fu-bt.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-bt.py)（4） 转储与采样 L180
- [scripts/build-tb710fu-camera.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-camera.py)（3） 统计与观测 L188、转储与采样 L312、计数与计时待判 L371
- [scripts/build-tb710fu-cdc-log.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-cdc-log.py)（5） 转储与采样 L17
- [scripts/build-tb710fu-input.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-input.py)（6） 探测与异常待判 L55、统计与观测 L194、转储与采样 L221、轨迹与检查点 L467
- [scripts/build-tb710fu-iris.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-iris.py)（1） 转储与采样 L121
- [scripts/build-tb710fu-native-metal-v2.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-native-metal-v2.py)（6） 轨迹与检查点 L545、计数与计时待判 L624、转储与采样 L629
- [scripts/build-tb710fu-otg.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-otg.py)（1） 转储与采样 L76
- [scripts/build-tb710fu-power.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-power.py)（3） 转储与采样 L132
- [scripts/build-tb710fu-sensors.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-sensors.py)（2） 统计与观测 L61、转储与采样 L127
- [scripts/build-tb710fu-source-storage-archive.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-source-storage-archive.py)（2） 转储与采样 L63
- [scripts/build-tb710fu-source-storage.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-source-storage.py)（5） 统计与观测 L7、计数与计时待判 L139、转储与采样 L264、轨迹与检查点 L296
- [scripts/build-tb710fu-ufs-adapter.py](../work/UniXNU-tb520fu/scripts/build-tb710fu-ufs-adapter.py)（3） 转储与采样 L75
- [scripts/check-gop-display-abi.py](../work/UniXNU-tb520fu/scripts/check-gop-display-abi.py)（31） 探测与异常待判 L95、计数与计时待判 L160、转储与采样 L234
- [scripts/check-gop-display-layout.py](../work/UniXNU-tb520fu/scripts/check-gop-display-layout.py)（12） 计数与计时待判 L35、轨迹与检查点 L70、转储与采样 L76
- [scripts/check-tb710fu-addon-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-addon-host.py)（1） 转储与采样 L72
- [scripts/check-tb710fu-audio-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-audio-host.py)（1） 转储与采样 L236
- [scripts/check-tb710fu-bt-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-bt-host.py)（1） 转储与采样 L206
- [scripts/check-tb710fu-input-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-input-host.py)（8） 探测与异常待判 L29、轨迹与检查点 L76、输出 L131、开关 L167、转储与采样 L222
- [scripts/check-tb710fu-memory-map.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-memory-map.py)（5） 崩溃与留存 L62、统计与观测 L64、计数与计时待判 L309
- [scripts/check-tb710fu-mic-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-mic-host.py)（24） 计数与计时待判 L27、探测与异常待判 L30
- [scripts/check-tb710fu-platform-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-platform-host.py)（2） 转储与采样 L185
- [scripts/check-tb710fu-power-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-power-host.py)（1） 转储与采样 L74
- [scripts/check-tb710fu-wcn-pmu.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-wcn-pmu.py)（4） 输出 L44、转储与采样 L265
- [scripts/check-tb710fu-wcn-rails.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-wcn-rails.py)（1） 转储与采样 L95
- [scripts/check-tb710fu-wifi-host.py](../work/UniXNU-tb520fu/scripts/check-tb710fu-wifi-host.py)（1） 转储与采样 L103
- [scripts/check_live_console_capture.py](../work/UniXNU-tb520fu/scripts/check_live_console_capture.py)（3） 崩溃与留存 L57、转储与采样 L108
- [scripts/check_live_log_display.py](../work/UniXNU-tb520fu/scripts/check_live_log_display.py)（3） 轨迹与检查点 L6、转储与采样 L75
- [scripts/check_live_log_protocol.py](../work/UniXNU-tb520fu/scripts/check_live_log_protocol.py)（2） 统计与观测 L70、转储与采样 L113
- [scripts/check_live_log_qr.py](../work/UniXNU-tb520fu/scripts/check_live_log_qr.py)（11） 计数与计时待判 L46、转储与采样 L93、统计与观测 L134
- [scripts/check_live_xnu_adapter.py](../work/UniXNU-tb520fu/scripts/check_live_xnu_adapter.py)（40） 崩溃与留存 L51、轨迹与检查点 L53、统计与观测 L59、转储与采样 L143
- [scripts/check_ramoops_snapshot.py](../work/UniXNU-tb520fu/scripts/check_ramoops_snapshot.py)（14） 崩溃与留存 L2、转储与采样 L89
- [scripts/check_usb_cdc_transport.py](../work/UniXNU-tb520fu/scripts/check_usb_cdc_transport.py)（1） 转储与采样 L25
- [scripts/stage-tb710fu-iris-firmware.py](../work/UniXNU-tb520fu/scripts/stage-tb710fu-iris-firmware.py)（1） 转储与采样 L82

<a id="m43"></a>

## 生成结果

- [tree/build/tb710fu-a750/NativeAdrenoGpuContext.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-a750/NativeAdrenoGpuContext.cpp)（14） 计数与计时待判 L9
- [tree/build/tb710fu-a750/NativeAdrenoPublish.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-a750/NativeAdrenoPublish.cpp)（189） 统计与观测 L39、输出 L51、轨迹与检查点 L55、计数与计时待判 L72、探测与异常待判 L79、开关 L268、转储与采样 L362
- [tree/build/tb710fu-a750/NativeAdrenoSubmit.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-a750/NativeAdrenoSubmit.cpp)（148） 轨迹与检查点 L1、计数与计时待判 L13、开关 L24、统计与观测 L44、转储与采样 L1090、输出 L1116
- [tree/build/tb710fu-camera/OriginalUsbUvcABI.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-camera/OriginalUsbUvcABI.h)（1） 计数与计时待判 L293
- [tree/build/tb710fu-gop-display/NativeLegacyDisplay.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-gop-display/NativeLegacyDisplay.cpp)（331） 轨迹与检查点 L1、开关 L60、计数与计时待判 L70、统计与观测 L207、转储与采样 L237、输出 L596、探测与异常待判 L705
- [tree/build/tb710fu-gop-display/OriginalLegacyFramebufferABI.h](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-gop-display/OriginalLegacyFramebufferABI.h)（3） 统计与观测 L42、计数与计时待判 L243
- [tree/build/tb710fu-macos27-services/NativeAES.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-macos27-services/NativeAES.cpp)（17） 统计与观测 L6、计数与计时待判 L50
- [tree/build/tb710fu-macos27-services/NativeKeyStoreEvents.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-macos27-services/NativeKeyStoreEvents.cpp)（177） 计数与计时待判 L53、输出 L1799
- [tree/build/tb710fu-source-storage/IOBlockStorageDevice.cpp](../work/UniXNU-tb520fu/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/build/tb710fu-source-storage/IOBlockStorageDevice.cpp)（4） 计数与计时待判 L171
