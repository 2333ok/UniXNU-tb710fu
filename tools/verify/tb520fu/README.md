# TB520FU early XNU hardware description

Run after the pinned UniXNU checkout and defconfig are ready. Supply the stock
Android live device-tree archive explicitly. Its SHA-256 is checked before parsing.

```sh
python3 tools/verify/verify_lapis_adt.py --unixnu .work/UniXNU --device . \
  --dump ../../device-dump/devicetree/dt-base.tar.gz --output .work/lapis
```

This exercises the upstream schema 2 generator with a temporary device_tree
setting. The resulting lapis.adt includes a fresh random seed, so compare
the hardware properties and the source hashes across runs. The report checks
the early CPU, PSCI, GIC and DRAM description only. The 6 GiB candidate sits
within the UEFI RAM_High envelope. DarwinBoot still has to allocate the actual
window and exclude occupied pages on hardware.

The 19.2 MHz timer matches /soc/timer. The profile's macos-droidvm-k27-parity
patch scales that value to the 24 MHz virtual timebase requested by the boot
arguments. Preserve both rates.

Do not deploy this candidate as a standalone payload. It omits device-specific
identity seeds, kernel attachments and storage. It does not satisfy or replace
the TB710FU vendor/AVB baseline manifest.

On x86_64 Linux with Clang 23, exercise DarwinBoot's C parser on the same
candidate and two damaged variants. The upstream harness compiles a shared
library, so load the matching UBSan runtime into the host Python process.

```sh
LD_PRELOAD="$(clang -print-resource-dir)/lib/linux/libclang_rt.ubsan_standalone-x86_64.so" \
  python3 tools/verify/tb520fu/test_loader_adt.py
```

This checks the pre-attachment tree only. Repeat payload validation separately
after adding any ramdisk or trust cache.

## EARLY-01 temporary image

From the device repository with clean pinned firmware inputs, the verified
CI run 49883770430 files in .work/lapis/ci-49883770430 and the ADT above:

```sh
python3 tools/verify/tb520fu/build_early.py
python3 tools/verify/tb520fu/test_initrd.py
```

EARLY-01 packaging uses its archived SILICIUM_UEFI.fd and firmware-result.json.
Do not overwrite the archive when reproducing the test. Current
`tools/ci_firmware.py build --lapis-early` includes the EARLY-02 diagnostics.
For EARLY-02 keep the original FAT bytes and use the new firmware:

```sh
d="$PWD/.work/lapis/early02"
mkdir -p "$d"
cp .work/firmware-artifacts/{SILICIUM_UEFI.fd,firmware-result.json} "$d/"
.work/UniXNU/unixnu bootimg -D "$PWD" --os macos-27.3-26C5035r \
  --uefi "$PWD/.work/uefi-sheng" --fd "$d/SILICIUM_UEFI.fd" \
  --dtb "$(realpath ../../device-dump/boot-chain/pineapplep-v2.dtb)" \
  --ramdisk "$PWD/.work/lapis/early01/payload.fat" -o "$d/tb520fu-xnu-early02.img"
```

The firmware step applies patches once. The current build workspace already
has them applied. Packaging uses mkfs.fat, mtools and fsck.fat. The initrd
host test uses the local vendor_boot_b dump as a prefix fixture only. No
vendor ramdisk is copied to the output. The config digest intentionally
pins the reviewed argument list. Update it only after reviewing changes.

The protected range [0xB7000000, 0xC0000000) covers the observed ABL FDT
and initrd location plus headroom for the 80 MiB volume. The new DXE heap
starts at 0xC0000000. Actual ABL placement and available memory still need
hardware verification. The RAM disk is read-only. The firmware excludes
UFSDxe. The reference kernel retains linked storage code, gated off by
boot arguments. This is an early kernel test without a root volume.
Use only temporary fastboot boot on the identified tablet. Never flash.
Select TB520FU XNU EARLY-01 (RAM) and confirm with a separate power press.
Tools is the default. Stop on built-in configuration or any other menu.

## EARLY-03

EARLY-02 reported B7226000..B7FFF05C, too short for the volume. With clean
pinned firmware checkouts and the preserved EARLY-01 payload.fat, run

```sh
python3 tools/ci_firmware.py build --lapis-shim-fat
python3 tools/verify/tb520fu/build_shim_fat.py
python3 tools/verify/tb520fu/test_initrd.py
.work/lapis/sim/bin/python tools/verify/tb520fu/test_shim_fat.py
```

The simulation uses Unicorn 2.1.4 and stops at firmware entry. The current
workspace has already applied these patches. The shim only copies the
volume when x0 matches the observed FDT and the input is in RAM_Low1.
The fixed volume destination is within ABL_Inputs, disjoint from the
observed Android initrd. CRC checks integrity, not authenticity. The
Android ramdisk field is empty. Menu label E03 identifies the firmware,
while the unchanged FAT still contains the EARLY-01 XNU entry.

## EARLY-04 handoff diagnostics

On clean pinned checkouts, with the same EARLY-01 FAT as EARLY-03:

```sh
python3 tools/ci_firmware.py build --lapis-bands
python3 tools/verify/tb520fu/build_shim_fat.py --bands
.work/lapis/sim/bin/python tools/verify/tb520fu/test_shim_fat.py --bands
.work/lapis/sim/bin/python tools/verify/tb520fu/test_bands.py
```

The menu still identifies the E03 payload transport. Check for E04 on
the DarwinBoot screen. Bands begin at row 1600 and advance by 16 rows.
Blue precedes ExitBootServices. Purple means it returned successfully,
red means an error on the latest attempt. Green marks DarwinEnter.
Orange follows data cache maintenance, yellow follows instruction cache
maintenance, cyan follows the MMU disable and white precedes the branch.
White alone cannot establish XNU execution. The Unicorn test uses a short
cache range and stops at the branch destination. It checks register and
pixel values only. Actual scanout and execution require device observation.
