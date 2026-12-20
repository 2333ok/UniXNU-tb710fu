#!/usr/bin/env bash
# Build the selected XNU core series using the private Linux toolchain.
set -euo pipefail
cd "$(dirname "$0")/../../.."
source .work/linux-tools/env.sh
core=$(realpath "${1:?provide the directory containing the XNU core series}")
test -f "$core/series"
export JOBS="${JOBS:-8}" CROSS_CLANG="$UNIXNU_TOOLCHAIN/llvm/bin/clang"
export XNU_SOURCE_PREFIX="$(cat .work/resolved-work.txt)/tree"
export XNU_TOOLCHAIN_BIN="$UNIXNU_TOOLCHAIN/CommandLineTools/usr/bin $UNIXNU_TOOLCHAIN/XcodeDefault.xctoolchain/usr/bin"
export UNIXNU_KERNELCACHE="$PWD/.work/UniXNU/out/ipsw/26C5035r/kernelcache.decompressed"
python3 tools/linux/tb520fu/test-kernel-abi.py
mounts=()
for n in xcrun plutil codesign csh tcsh arch; do
    mounts+=(--ro-bind "$D/root/usr/bin/$n" "/usr/bin/$n")
done
run_kernel_stage() {
    bwrap --ro-bind / / --bind "$PWD" "$PWD" --overlay-src /usr/bin --tmp-overlay /usr/bin \
        --ro-bind "$core" "$PWD/patches/xnu/core" --dev /dev --proc /proc --tmpfs /tmp \
        "${mounts[@]}" -- nice -n 10 python3 tools/ci_kernel.py "$1"
}
run_kernel_stage native
work=$(cat .work/resolved-work.txt)
if grep -E 'different arm64e ABI|incompatible arm64e ABI' "$work"/logs/kernel*.log; then
    exit 1
fi
run_kernel_stage prelink
