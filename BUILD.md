# RELEASE01 本地 Linux 重新构建指南

本指南说明如何在当前 Linux 主机上，从独立目录 `/home/dkl/data/tb520fu-unixnu-release/` 重新构建 `RELEASE01` 的 UEFI 固件、XNU 内核、驱动及全部打包镜像（无需 GitHub Actions，不依赖原开发项目的可写目录，不依赖任何 `earlyXXX` 实验目录）。

## 环境前提

- 主机工具：`clang`、`llvm-nm`、`llvm-objcopy`、`llvm-objdump`、`lld-link`、`bwrap`、`mtools`（`mcopy`/`mtype`/`mdir`）、`dosfstools`（`fsck.fat`）、`avbtool`、`python3`、`fastboot`
- 只读依赖（已通过符号链接接入本独立目录）：
  - `.work/linux-tools`（Darwin arm64e 交叉编译工具链）
  - `.work/UniXNU/out/ipsw/26C5035r/kernelcache.decompressed`
  - `.work/lapis/sim`（Unicorn BootShim 模拟 Python 环境）
  - `device-dump/boot-chain/`（原厂 `boot_b.img`、`vendor_boot_b.img`、`pineapplep-v2.dtb`）

## 步骤 1：重新编译 UEFI 固件（`RELEASE_CLANGPDB`）

```bash
cd /home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/lapis/release01
./build-uefi.sh
```

输出：
- `SILICIUM_UEFI.fd`（3.0 MiB，`FVMAIN_COMPACT` 实占 ~1.12 MiB，`SHIP_MODE=TRUE`）

## 步骤 2：重新编译 XNU 内核与全部驱动

如需完全从零重编（不复用任何 `.o`/`.a`）：

```bash
WORK="$(cat /home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/resolved-work.txt)"
rm -rf "$WORK/tree/build" "$WORK/kernel/kernel.macho" "$WORK/xnu-patches.list" "$WORK/xnu-inputs.json"
```

执行编译与 `prelink`：

```bash
cd /home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/lapis/release01
JOBS=12 ./build-kernel.sh
```

输出：
- `$WORK/kernel/kernel.macho`（~143.4 MiB，`arm64e` `prelinked`）

## 步骤 3：打包全部镜像并执行主机端校验

```bash
cd /home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/lapis/release01
python3 pack-release.py
```

该脚本自动执行：
1. `check-block.py`：反汇编 `__Block_copy` 校验 arm64e Block 描述符 `autda` + `pacda`。
2. LZMA 压缩 `kernel.macho` -> `kernel.lzma`。
3. 生成 80 MiB `payload.fat`，逐字节比对 `kernel.macho`、`unixnu.toml`、`lapis_8g9.adt`、`power-wifi.addon`、`tc-audio.bin`、`data192.dbr`，校验含 `data-persist=2` 且无 `data-reset`，修正 FAT CRC32 为 `0x7b2560cb` 并执行 `fsck.fat -n`。
4. 生成临时启动镜像 `tb520fu-xnu-release01.img`。
5. 生成带原厂头与 AVB hash footer 的持久化镜像 `boot.img` 与 `vendor_boot.img`，并执行 `avbtool verify_image`。
6. 运行 10 组 Unicorn ARM64 BootShim 模拟（7 组临时镜像 + 3 组持久化 `boot.img`）。

## 步骤 4：临时启动测试（不刷写任何分区）

```bash
# 1. 核对目标设备（仅操作 USB 1-10 的 HA2437CC）
fastboot devices -l
fastboot -s HA2437CC getvar product
fastboot -s HA2437CC getvar is-userspace
fastboot -s HA2437CC getvar battery-soc-ok

# 2. 临时启动 RELEASE01
fastboot -s HA2437CC boot /home/dkl/data/tb520fu-unixnu-release/work/UniXNU-tb520fu/.work/lapis/release01/tb520fu-xnu-release01.img
```
