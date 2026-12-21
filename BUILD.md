# RELEASE02 本地 Linux 构建

`v0.2-release02` 包含 [P0 第一批移植及实机验证](CHANGELOG.md)，沿用 RELEASE01 的打包文件名。原始 RELEASE01 回退点为 `c98e45fb`。

目标为 TB520FU（lapis），macOS 27.3（26C5035r），arm64e。
构建入口为 `release/release01/build.sh`。每次从当前提交和本机只读依赖建立新的构建树，重新编译 UEFI、XNU 和驱动，完成 prelink、镜像打包和主机校验。

## 运行

在本机发布项目根目录执行以下命令。该目录包含 `work/UniXNU-tb520fu` 和 `device-dump/boot-chain`。

```bash
deps="$PWD"
git clone --branch v0.2-release02 --no-hardlinks "$deps/work/UniXNU-tb520fu" release01-check
cd release01-check
git status --short --branch
JOBS=12 ./release/release01/build.sh "$deps"
```

已有检出可直接执行最后一条命令，参数为发布项目根目录的绝对路径。构建使用 Git HEAD 中的源码，未提交的修改不参与编译。主机需要 Bash、Git、Python 3.11+、bubblewrap（支持临时 overlay）、LLVM/Clang、LLD、Make、CMake、Ninja、unifdef、Perl、mtools、dosfstools 和 avbtool。工作路径使用不含空格的普通目录，避开构建沙箱的临时目录 `/tmp`。

脚本禁用网络，将主机文件系统只读挂载，在 `out/release01-XXXXXXXX/` 下创建独立的可写构建树。内核阶段使用本地 Darwin 工具及 `release/release01/clang-arm64e-block` 选择内核 ABI。UEFI 使用 `RELEASE_CLANGPDB`、`SHIP_MODE=TRUE` 和原版 SMBIOS 构建日期。

## 源码与依赖

以下路径相对于依赖根目录中的 `work/UniXNU-tb520fu/`。定制组件从本地 Git 对象检出指定提交，再应用本仓库的板级文件和补丁。ShengUfs 的发布补丁由 UFS 适配器在导出固定提交后应用，随后依次应用 `patches/ufs/` 的 0013 至 0016。构建使用的版本列在 `upstream.lock.json`、`unixnu.lock`、子模块 gitlink 和下表中。

| 组件 | 基线 | 仓库内的定制 |
|---|---|---|
| uefi-sheng | 66421cb7 | `uefi/tb520fuPkg/`、`firmware/patches/0001-simplefb-*.patch`、`patches/release01/uefi-sec.patch` |
| UniXNU | 0c1bac3d | `patches/release01/unixnu-boot.patch`、`unixnu-xnu.patch`、`unixnu-swapin.patch`、`unixnu-ubsan.patch` 和 `tools/linux/tb520fu/cc-kext.patch`（arm64e 运行库） |
| DarwinBoot | 5243c68e | `patches/release01/DarwinBoot.patch` |
| Adreno740 R16 | fabdf173 | `patches/release01/Adreno740.patch`、`Adreno740-smmu.patch` |
| ArmCpu | 071fc8ef | `patches/release01/ArmCpu.patch` |
| ShengUfs | 8f7ea0f2 | `patches/release01/ShengUfs.patch` |

本地只读输入包括以下内容。

- `external/NativeMetal`、`.work/UniXNU` 及其子模块、`.work/Adreno740`、`.work/uefi-sheng` 的 Git 对象。UniXNU 自带的 Adreno740 子模块与 R16 分别检出。
- `.work/uefi-sheng/` 下的 Common/Mu、Common/Mu_OEM_Sample、Silicium-ACPI、OpenSSL 和 Binaries（含 TB520FU 专用固件）。
- `.work/UniXNU/out/feeds/` 的固定版本依赖及已编译的 Mu BaseTools，`.work/UniXNU/out/ipsw/26C5035r/kernelcache.decompressed`。
- `.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/tree/.cache/` 下的 `linux/{Libc,llvm-project}`、`sources/`（含 Ath12k 依赖和 Apple 头文件清单）及 `xnu-work/EXTERNAL_HEADERS/TrustCache/*.h`。头文件按上游清单校验。
- `.work/linux-tools`、`.work/otg-binaries-cache` 和 `.work/lapis/sim`。
- `.work/lapis/release01/` 下的 `base-payload.fat`、`lapis_8g9.adt`、`power-wifi.addon`、`tc-audio.bin`、`data192.dbr`。信任缓存匹配现有 Data 卷上的 HAL。
- 发布项目根目录 `device-dump/boot-chain/` 下的原厂 `boot_b.img`、`vendor_boot_b.img` 和 `pineapplep-v2.dtb`。

## 输出与校验

启动时打印本次输出目录。`build.log` 记录源码版本、编译及校验结果，`work/board/.work/artifacts/build-result.json` 记录内核阶段和 ABI。预链接内核位于 `work/board/.work/UniXNU/out/tb710fu/macos-27.3-26C5035r/tb710fu_macos/kernel/kernel.macho`。

`images/` 包含 `SILICIUM_UEFI.fd`、`kernel.lzma`、`payload.fat`、`tb520fu-xnu-release01.img`、`boot.img` 和 `vendor_boot.img`。打包阶段核对以下项目。

- Block 描述符认证及重签名指令 `autda` 和 `pacda`。
- LZMA 解压回读、80 MiB FAT 的六项文件内容、`data-persist=2`、无 `data-reset`、CRC32 `0x7b2560cb` 和 `fsck.fat -n`。
- 两张分离镜像的 AVB footer，以及临时启动 7 组、持久化启动 3 组 Unicorn BootShim 模拟。

## 复现范围

内核包含编译时间、构建路径和链接 UUID，FAT 目录项和 AVB footer 也包含每次打包生成的元数据。主机校验覆盖编译与打包。设备启动和外设验收独立进行。
