#!/usr/bin/env bash
# Build clean RELEASE01 UEFI firmware (SILICIUM_UEFI.fd) from independent release workspace.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(realpath "$HERE/../../..")"
WORK="$ROOT/.work"
UEFI="$WORK/uefi-sheng"
UNIXNU="$WORK/UniXNU"
RESOLVED="$(cat "$WORK/resolved-work.txt")"

export WORKSPACE="$UEFI"
export PACKAGES_PATH="$UEFI:$UEFI/Platforms/Lenovo:$UNIXNU/package:$UNIXNU/drivers/DarwinBoot:$UNIXNU/out/feeds/mu_basecore-8f10084c:$UEFI/Common/Mu:$UEFI/Common/Mu_OEM_Sample:$UEFI/Common/Mu/MsGraphicsPkg:$UEFI/Silicon/Qualcomm:$UEFI/Silicon/Silicium:$UEFI/Silicium-ACPI:$UEFI/Silicium-ACPI/Platforms/Lenovo:$UEFI/Silicium-ACPI/Silicon/Qualcomm:$UEFI/Binaries/tb520fu"
export EDK_TOOLS_PATH="$UNIXNU/out/feeds/mu_basecore-8f10084c/BaseTools"
export CONF_PATH="$RESOLVED/edk2-conf"
export CLANG_BIN="$RESOLVED/toolchain/"
export PYTHON_COMMAND=python3
export PATH="$EDK_TOOLS_PATH/BinWrappers/PosixLike:$EDK_TOOLS_PATH/Source/C/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1

TARGET="${UEFI_TARGET:-RELEASE}"
mkdir -p "$UEFI/Build"
cd "$WORKSPACE"
export SOURCE_DATE_EPOCH=$(git -C "$ROOT" log -1 --format=%ct 2>/dev/null || date +%s)

build \
  -p Platforms/Lenovo/tb520fuPkg/tb520fu.dsc \
  -a AARCH64 \
  -b "$TARGET" \
  -t CLANGPDB \
  -n "${JOBS:-8}" \
  -D FD_BASE=0xa7100000 \
  -D FD_SIZE=0x300000 \
  -D FD_BLOCKS=768 \
  -D DEVICE_MODEL=0 \
  -D ENABLE_SECUREBOOT=0 \
  -D MEMORY_PROTECTION=TRUE \
  -D SHIP_MODE=TRUE \
  -D BUILDID_STRING=tb520fu-release01

cp "$UEFI/Build/tb520fuPkg/${TARGET}_CLANGPDB/FV/SILICIUM_UEFI.fd" "$HERE/SILICIUM_UEFI.fd"
ls -lh "$HERE/SILICIUM_UEFI.fd"
sha256sum "$HERE/SILICIUM_UEFI.fd"
