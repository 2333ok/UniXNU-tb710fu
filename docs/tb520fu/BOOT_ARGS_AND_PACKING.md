# TB520FU Boot-Args and Boot Image Packing

This page records the hard constraints of the TB520FU (`lapis`, `SM8650-AB`)
runtime boot-args and of the boot image that carries them, and shows how to use
the tools under `tools/tb520fu/`. Everything here is enforced by
`tools/tb520fu/pack_image.py`; nothing in this page is advisory.

## 1. Why `board.toml` stays frozen

`board.toml` is the single source of truth for the canonical boot-args and is
also part of the **native XNU build identity**. `tools/ci_kernel.py:65`
(`import_native_run`) fetches `board.toml` and
`configs/tb710fu_macos_defconfig` as they were at the commit of the native
`macos-kernel.yml` run and compares them byte-for-byte with the working tree.
A single changed byte produces:

```text
Native artifact configuration differs: board.toml; rebuild native first
```

which invalidates the native compile cache and forces a full multi-hour
rebuild of XNU on a `macos-26` runner before any prelink can be produced.

Therefore, while the native kernel is **not** being rebuilt:

- Do not edit `board.toml` to try a boot-arg. Change `args` in `UNIXNU~1TOM`
  inside the FAT payload with `pack_image.py --append-arg/--remove-arg`
  instead. This is a runtime-only change and keeps the native artifact valid.
- Edit `board.toml` only together with a deliberate native rebuild, so the
  canonical args and the kernel drift together.

## 2. Runtime `UNIXNU~1TOM` constraints

The loader reads `args = "..."` from `UNIXNU~1TOM` (TOML) on the FAT payload.

| Constraint | Rule | Why |
| --- | --- | --- |
| Length | UTF-8 byte length **< 1020** (strict) | The board loader fixes a 1024-byte buffer; the last bytes hold the terminator and alignment slack |
| `data-reset=1` (or `=2`) | **Never** ship it | `NativeRamBlock.cpp` reads it on *every* boot (`discardRequested()` accepts `1` and `2`) and drops the persisted overlay, so the Data volume silently reverts to the `data.dbr` seed on each restart |
| `tb710fu-cam=0` | **Keep it** | The TB520FU camera path is not qualified; the packer refuses to remove it without `--allow-cam` |
| `platform-sleep=0` | Keep until deep sleep is validated | Prevents the platform standby path from engaging on an untested board |

The v19 baseline uses **986 bytes**, leaving 33 bytes of headroom. Note that
`board.toml` carries `vm_compression_limit=1572864` and `kern.maxvnodes=65536`,
which do **not** fit in the runtime budget and are therefore absent on the
device; adding them requires either dropping other args or a loader change.

### Diagnostic combinations (already packed and verified)

| Image | Added args | Length | Purpose |
| --- | --- | --- | --- |
| `v19-full` | none | 986 B | Daily baseline |
| `v19-debug` | `debug=0x14e` | 998 B | Verbose kernel log over the CDC console for crash triage |
| `v19-noiris` | `debug=0x14e tb710fu-iris33=0` | 1015 B | Bisects video playback reboots by disabling the Iris33 hardware decoder |

## 3. Boot image packing invariants

Every image produced for the device must satisfy all six invariants. The
packer asserts each one, and after writing `--dst` it re-reads the file from
disk and runs the complete verification again.

| # | Invariant | Check |
| --- | --- | --- |
| 1 | `payload.fat` is exactly `83,886,080` bytes (80 MiB) | `decompressed == 320 B shim + 3,145,728 B UEFI FD + FAT` |
| 2 | `FAT1 == FAT2` | both FAT copies are byte-identical after every write |
| 3 | LZMA1 kernel and BootShim lengths agree | `KERNEL~1MAC` is raw LZMA1 whose 8-byte uncompressed length equals the bytes produced; the BootShim record at offset 16 of the decompressed payload equals the full decompressed length |
| 4 | GF(2) CRC32 compensation | `zlib.crc32(payload.fat) == 0x7B2560CB`, reached by solving a 32×32 GF(2) system for a 4-byte word written into the first free cluster |
| 5 | 4 KiB alignment | Android boot image v4 (or v2) header, kernel blob padded to a 4096-byte boundary, trailing signature preserved, total size a multiple of 4096 |
| 6 | Independent read-back | `verify_image()` runs again on the bytes re-read from `--dst`; any failure exits non-zero |

Additional structural checks performed on the 3 MiB UEFI FD: `_FVH` at
offset 40, exactly one SEC memory-map table at `0xBC20`, a valid FFS header
checksum at `0xF000`, an erased (`0xFF`) tail, an LZMA GUID section whose DXE
core decompresses to three `RSRV0` tables, and `RAM_High` equal to
`0x8C0000000 + 0x22F800000` in all four tables.

## 4. Tool usage

Replace `<path-to-img>` with the image path; the tools never write to `--src`.

### Read-only verification

```sh
python tools/tb520fu/pack_image.py --verify-only --src <path-to-img>
```

Prints the boot header version, the decompressed layout, the payload CRC,
`KERNEL~1MAC` size and SHA-256, and the boot-args with their byte length. Add
`--check-marker <string>` or `--check-sha256-hex <hex>` (both repeatable) to
require a marker or an embedded firmware hash inside the decompressed
`kernel.macho`.

### Pack a new image

```sh
# New prelinked kernel from a GitHub Actions artifact, plus one diagnostic arg
python tools/tb520fu/pack_image.py --src <base.img> --dst <out.img> \
    --kernel-zip <tb710fu-prelink-*.zip> --append-arg debug=0x14e

# Same, with a raw kernel.macho and firmware hash assertions
python tools/tb520fu/pack_image.py --src <base.img> --dst <out.img> \
    --kernel <kernel.macho> --check-sha256-hex <64-hex-digest>

# Runtime-only boot-arg change, kernel untouched
python tools/tb520fu/pack_image.py --src <base.img> --dst <out.img> \
    --append-arg tb710fu-iris33=0 --remove-arg debug=0x14e
```

Safety rails: `--src` and `--dst` may not resolve to the same path;
`data-reset=1`/`=2` are rejected; removing `tb710fu-cam=0` requires
`--allow-cam`; boot-args must stay below 1020 bytes; `--skip-uefi-check` exists
only for images whose FD is not the TB520FU layout.

### Watch a cloud build and fetch the artifact

```sh
# Print the resolved configuration and API URLs; no network, no credentials
python tools/tb520fu/monitor_ci.py --dry-run --input stage=prelink

# Dispatch macos-kernel.yml on tb520fu, cancel and re-dispatch when queued
# longer than 60 s, then download and test the prelink artifact
python tools/tb520fu/monitor_ci.py --input stage=prelink \
    --expected-sha <commit> --out-dir <download-dir> --log-file <monitor.log>

# Attach to an existing run instead of dispatching
python tools/tb520fu/monitor_ci.py --run-id <run-id> --out-dir <download-dir>
```

The monitor reads the token from `GH_TOKEN`/`GITHUB_TOKEN`, then from
`--gcm`, then from `git-credential-manager` on `PATH`, then from
`git credential fill`. The token is redacted from every log line.

### Tests

```sh
python -m unittest discover -s tools/tb520fu -p "test_*.py" -v
```
