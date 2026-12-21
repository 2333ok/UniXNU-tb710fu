# TB520FU UniXNU 正式发布版交接说明（RELEASE01）

- **版本代号**：`RELEASE01`
- **构建日期**：2026-12-21
- **开发基线**：E227（在 E226 常驻版基础上包含双背光关闭时小核 `d0` 1459.2 MHz 限频策略）
- **目标设备**：Lenovo Yoga Tab Plus / YOGA Pad Pro（`TB520FU`，代号 `lapis`，Qualcomm SM8650，12 GB + 256 GB）
- **操作系统**：macOS 27.3（`26C5035r`，Darwin 25.5.0）
- **独立项目根目录**：`/home/dkl/data/tb520fu-unixnu-release/`
- **独立项目工作区**：`/home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/`
- **发布产物目录**：`/home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/lapis/release01/`

## 1. 独立副本架构与依赖隔离

本发布项目完全独立于原开发项目 `/home/dkl/data/tb520fu-unixnu/`，原项目保持只读未作任何改动。

- **已整合进正式目录的有效源码（不再依赖 `earlyXXX` 历史目录）**：
  - E227 全部 30+ 项 `--ro-bind` 有效源码已全部合入本项目的 `package/`、`scripts/`、`drivers/`、`.work/Adreno740/`、`.work/UniXNU/drivers/DarwinBoot/` 和 `patches/xnu/core/`。
  - `.work/resolved-work.txt`、`.work/UniXNU/out/state.json` 及工作区内 261+ 条内部符号链接全部重写指向本独立副本。
- **只读复用的大型不可变外部依赖**：
  - `.work/UniXNU/out/ipsw`（30 GiB IPSW 解压缓存，只读复用）
  - `.work/linux-tools`（6.7 GiB Linux 交叉编译工具链，只读复用；`clang-arm64e-block` 包装脚本已独立拷贝至 `release01/`）
  - `.work/otg-binaries-cache`（767 MiB，只读复用）
  - `.work/lapis/sim`（70 MiB Unicorn 模拟虚拟环境，只读复用）
  - `device-dump/`（原厂 `boot_b.img`、`vendor_boot_b.img`、`pineapplep-v2.dtb`、`vbmeta_b.img`，只读复用）

## 2. 发布产物清单（`release01/`）

| 产物文件 | 大小 | 说明与校验状态 |
|---|---|---|
| `tb520fu-xnu-release01.img` | 66,535,424 B（63.45 MiB） | 供 `fastboot boot` 使用的临时启动综合镜像；7 组 Unicorn BootShim 模拟全部通过；已实机临时启动验证 |
| `boot.img` | 100,663,296 B（有效载荷 1,437,696 B） | 供持久化刷写 `boot_b` 的分离式镜像（BootShim + `RELEASE_CLANGPDB` `SILICIUM_UEFI.fd` + 原厂 4K 头 + 原厂 AVB prop）；3 组 Unicorn 模拟通过；`avbtool verify_image` 通过 |
| `vendor_boot.img` | 100,663,296 B（有效载荷 89,264,128 B） | 供持久化刷写 `vendor_boot_b` 的分离式镜像（原厂 v4 头/DTB/VRT/bootconfig + 80 MiB `payload.fat` + 原厂 AVB prop）；`avbtool verify_image` 通过 |
| `SILICIUM_UEFI.fd` | 3,145,728 B（`FVMAIN_COMPACT` 实占 1,171,936 B，37%） | `RELEASE_CLANGPDB` + `SHIP_MODE=TRUE` 精简固件；同时兼容持久化 `vendor_boot_b` 冷启动与临时 `fastboot boot` |
| `payload.fat` | 83,886,080 B（80 MiB，CRC32 `0x7b2560cb`） | 含 `kernel.macho`（LZMA 24,623,012 B）、`unixnu.toml`、`lapis_8g9.adt`、`power-wifi.addon`、`tc-audio.bin`、`data192.dbr`；`fsck.fat -n` 通过 |
| `kernel.macho`（未压缩） | 143,392,768 B（`prelinked`，`0xc0000002`） | `SHA-256: 175077fa3ee2219e93e708d3a2be005506c76f8537b10e537985892649f83737`；内层运行 `kern.uuid`: `94C224CD-8083-35FF-9988-D0242EC7974E`；Block ABI（`autda`+`pacda`）校验通过 |

## 3. 去插桩前后实测对比

| 指标 | 基线（E177 UEFI / E227 内核） | RELEASE01 | 变化 |
|---|---|---|---|
| `boot.img` 压缩 UEFI 有效载荷 | 1,593,344 B | 1,437,696 B | **-155,648 B（-9.8%）** |
| UEFI `FVMAIN_COMPACT` 实际占用 | ~1.52 MiB（`DEBUG_CLANGPDB`） | 1,171,936 B（1.12 MiB，`RELEASE_CLANGPDB`） | **约 -420 KiB** |
| UEFI 启动额外调试等待 | 5 s（`E102 auto XNU RAM`）+ 25 s（`E102 USB unavailable`） | **0 s**（直接自动进入 macOS） | **-30 s** |
| `kernel.macho` 未压缩体积 | 143,441,920 B | 143,392,768 B | **-49,152 B** |
| `kernel.lzma` 压缩体积 | 24,640,598 B | 24,623,012 B | **-17,586 B** |
| FAT 空闲空间（80 MiB） | 304,640 B | ~322 KiB | +18 KiB |
| 静态调试缓冲区（已移除） | `CdcKernelTap` 64 KiB + `lapis_q` ~96 KiB + `native_lookup_log` 18 KiB + `LapisText` 8 KiB + `lapis_freeze` 4.5 KiB + `NativeGpuTrace` 65,536 槽（动态 ~8 MiB） | **0 B** | **移除 >190 KiB 静态 + ~8 MiB 跟踪环** |
| 移除的调试周期线程/轮询 | USB DWC3 2000 Hz `MAXPRI_KERNEL` 轮询线程、`lapis_live` UDP 52222 遥测、10 秒 CPU 观察统计窗口 | **0** | 彻底移除 |
| 移除的调试接口/sysctl | `kern.tb710fu_perf_dump`、`kern.tb710fu_cam_test`、`kern.tb710fu_cam_status`、`kern.tb710fu_als_status`、`hw.tb710fu_iris33_status`、`kern.work_interval_stats`、GPU UserClient `0x7102`、全部 23 项 CDC shell 命令 | 实机 `sysctl` 全部返回 `unknown oid` | 彻底移除 |
| 性能提升 | 未在同负载下做量化基准对比，标为**未测量** | 实机 `fastboot boot` 至桌面+无线 SSH 实测 **34 秒** | 不估造性能数据 |

## 4. 持久化部署说明（需用户单独授权后再执行）

当前实机 B 槽仍保留 E177 `boot_b` + E226 `vendor_boot_b` 作为安全回退版本，A 槽与 `vbmeta_b` 完全未动。待实机人工体验验收通过并获得明确授权后，如需持久化更新 B 槽：

```bash
# 仅在确认 HA2437CC / USB 1-10 / product=lapis / is-userspace=no / battery-soc-ok=yes 后执行
fastboot -s HA2437CC flash boot_b /home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/lapis/release01/boot.img
fastboot -s HA2437CC flash vendor_boot_b /home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/lapis/release01/vendor_boot.img
fastboot -s HA2437CC reboot
```

## 5. 关于 CoreAudio HAL 插件与现有 Data 卷

- 源码 `hal/Tb710fuAudioPlugIn.c` 已移除 `traceCall`、`traceRefused` 及 7 个共享头诊断字写入，同时完整保留 `Tb710fuAudioSharedHeader` 结构体布局与 ABI。
- 为不擅自改写设备现有 192 GiB Data 卷中的 `/Library/Audio/Plug-Ins/HAL/Tb710fuAudio.driver`，`RELEASE01` 的 `kernel.macho.trustcache` 仍保留与现有 Data 上 HAL 二进制匹配的 `tc-audio.bin`（实机已验证默认输出 `TB710FU Speakers` 48 kHz、`afplay Glass.aiff` 正常）。
- 若后续需要将去插桩后的新 HAL 插件部署到 Data 卷，需同时替换 `/Library/Audio/Plug-Ins/HAL/Tb710fuAudio.driver` 并更新匹配新二进制 CDHash 的 `tc-audio.bin`。
