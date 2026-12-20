# Experimental TB520FU arm64e host compiler

These are local build changes for the macOS 27.3 profile. Keep a separate
toolchain prefix. No kernel source or hardware image is modified by these tests.

1. Start from LLVM 58c46bae21181fb4240cf964461bea738d96d50e with the pinned
   UniXNU scripts/linux/llvm-xnu-builtin-type.patch applied. From that checkout,
   apply ptrauth-null.patch with git apply and rebuild install-clang and
   install-clang-resource-headers with the same install prefix.
2. Apply arm64e-wrapper.patch with patch -p1 in the private
   CommandLineTools/usr/bin directory containing UniXNU's clang wrapper.
   The Linux driver defaults to arm64 iOS 17. For explicit arm64e jobs this
   selects the profile's deployment version, LSE and DIT capable architecture,
   and the arm64e flags normally supplied by the wrapper.
3. Set UNIXNU_TOOLCHAIN to the local prefix. Run python3 test-auth.py here.
   Inspect test-null.c with clang -target arm64e-apple-ios17.0 -O1 -S
   to compare PACDA and AUTDA with the three-argument null store.
4. Rebuild from fresh object directories after changing the wrapper. Check the
   bootstrap log even if the driver proceeds to archives on a partial pass.

The fourth qualifier argument is limited to the literal used by XNU. These
smoke tests exercise emitted IR for loads, stores and copies and parser errors.
Other ABI cases and hardware execution remain unverified.

The upstream Linux libcc_kext.a recipe targets plain arm64. Apply cc-kext.patch
to a private copy of scripts/linux/prepare-xnu.py before its libs step for
this profile. Keep any previous arm64 archive elsewhere, as the step skips a
pre-existing file. Verify the new archive with llvm-lipo -archs. The Adreno
and Wi-Fi scripts use brew --prefix llvm to find llvm-objcopy. The workspace
wrapper delegates this specific lookup to llvm-config --prefix.

Before the first native pass, export XNU_SOURCE_PREFIX to the absolute
resolved UniXNU tree directory. The wrapper uses -fmacro-prefix-map to
keep __FILE__ strings independent of the checkout and short enough for
the original kernelcache's fixed __PRELINK_TEXT space. Verify the compiler
record contains the flag. Preserve the layout and regression checks.

## Local E40 prelink

The TB520FU Linux build uses the workspace toolchain in .work/linux-tools.
Apply arm64e-kernel-abi.patch at the LLVM checkout root before rebuilding
Clang. Apply kernel-mode.patch after arm64e-wrapper.patch in the private
CommandLineTools/usr/bin directory. This selects the kernel ABI for kernel
and kext compilation and the two Adreno kernel assembly inputs that omit
-mkernel. Run test-kernel-abi.py with UNIXNU_TOOLCHAIN set to the private
prefix. The expected subtypes are 0xc0000002 for arm64e kernel objects,
0x80000002 for ordinary arm64e objects, and 0 for arm64.

For a toolchain change, move the generated tree/build directory and both
libcc_kext.a and libfirehose_kernel.a out of the fakeroot first. Regenerate
libcc_kext.a with the patched libs recipe above. The build regenerates
libfirehose_kernel.a if absent. Keep the pinned source checkouts, resolved
work path and decompressed 26C5035r input in place.

From the initialized device checkout, run:

    tools/linux/tb520fu/build-local.sh .work/linux-tools/e40/core

The argument is a complete core patch directory including series. It is
mounted read-only over patches/xnu/core for both stages. The native and
prelink stages use the project driver and its existing verification.
The fileset and build reports are in .work/artifacts. Hardware validation
requires a separately paired RAM image and a boot on the target tablet.
