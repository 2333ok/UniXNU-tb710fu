# TB520FU Status

> Authoritative compact status for the Lenovo YOGA Pad Pro AI 元启 (`TB520FU`, `lapis`, `SM8650-AB`).
> Hard limit: <= 80 lines (enforced by `.githooks/pre-commit`). Active branch: `tb520fu`.

## Baseline (updated 2026-12-27)

- **Branch / HEAD**: `tb520fu` @ `1a63611` (public: `github.com/2333ok/UniXNU-tb710fu`), forked from `nfe613920-cmyk/UniXNU-tb710fu`; upstream `limingerf/UniXNU-tb710fu` and `UniXNU/UniXNU@0c1bac3d`.
- **OS profile**: macOS 27.3 (`26C5035r`, arm64e, 4 KiB XNU), clean-room UniXNU boot from internal UFS APFS.
- **Current image**: `v19-full` (boot header v4, 74,059,776 B, `KERNEL~1MAC` sha256 `22bdf5f5…ce0cac`, boot-args 986 B); diagnostic siblings `v19-debug` (+`debug=0x14e`, 998 B) and `v19-noiris` (+`tb710fu-iris33=0`, 1015 B). All three pass `tools/tb520fu/pack_image.py --verify-only`.
- **Hardware**: Snapdragon 8 Gen 3 8-core, 12 GiB LPDDR5X, 256 GiB UFS 4.0, 2944×1840 @120 Hz, NT36532 touch, dual KTZ8866 backlight, 6 speakers (`aw882xx`) + dual mic, WCN7850 Wi-Fi 7 / BT, Adreno 750, USB 3.1 + `PS5169`.

## Hardware-verified on `v19`

- **Boot & storage**: persistent APFS desktop, no `watchdogd` panic; `darwinboot-memory-size 0x200000000` + outside ranges -> **8.90 GiB usable RAM**.
- **Display / input / backlight**: 120 Hz scanout (`2944 px @2x`), NT36532 multi-touch, dual KTZ8866 brightness slider.
- **GPU**: Adreno 750 `NativeAdrenoMetal V2` (`driver_rev 7b8620c`), cold boot stable.
- **Wi-Fi 7 + Bluetooth (WCN7850)**: 5 GHz 2401 Mbps; BLE mouse paired and working.
- **Audio**: 6-channel `aw882xx` speakers + dual microphones (`audio-capture=1`).
- **USB 3.1 5 Gbps OTG host**: `PS5169` redriver, unpowered VIA Labs `VL822` dock (keyboard/mouse receivers, USB disk) all enumerated (`ArmDTPlatform` PR #4 power tree, `b6acc92`).
- **USB-C audio**: CX31993 DAC recognized and playing (`f575cc2`, `1a63611`: `AppleUSBAudio` + `IOAudioFamily` prelinked).

## Prelinked, pending on-device test

- USB card reader (`AppleUSBCardReader`), USB Ethernet (`cdc.ncm`, `cdc.ecm`, `ethernet.asix`, `realtek8153patcher`), `Billboard`; all present in the v19 prelink (91 kexts).

## Open issues

- **P0**: reboot when high-load video (Bilibili app) plays with USB audio attached or during Iris33 init. Bisect in progress with `v19-debug` / `v19-noiris`; suspects are `AppleUSBAudio` isochronous stream handling in `Tb710fuOtg`, Iris33 (`vpu33_4v.mbn`) reset under 9 GiB, and the OpenGL-on-Metal path in `NativeAdrenoMetal`.
- **P1**: stock ColorOS 17 boot chain is broken (bootloader loop after any macOS reboot); read-only diagnosis first, restore only with explicit approval.
- **P2**: sync upstream `limingerf` fixes (Iris33 PR #18, EPSS/CPUFreq PR #20, NativeMetal lock-free getter); unlock the remaining ~760 MiB RAM (`8.90 -> ~9.63 GiB`) by updating `DarwinBoot` past its 8 GiB window check; `platform-sleep` deep sleep; sensors, camera (`tb710fu-cam=0`), DP Alt Mode, persistent dual boot.

## Invariants and docs

- `board.toml` is frozen while the native kernel is not rebuilt (`tools/ci_kernel.py:65` cache identity). Runtime experiments go through `UNIXNU~1TOM` only.
- Boot-args: UTF-8 **< 1020 B**, never `data-reset=1`, keep `tb710fu-cam=0`. Packing: `payload.fat == 83,886,080 B`, `FAT1 == FAT2`, LZMA1/BootShim lengths agree, CRC32 `0x7B2560CB`, 4 KiB alignment, independent read-back. See [`docs/tb520fu/BOOT_ARGS_AND_PACKING.md`](docs/tb520fu/BOOT_ARGS_AND_PACKING.md).
- Tools: `tools/tb520fu/pack_image.py` (pack / verify-only), `tools/tb520fu/monitor_ci.py` (CI queue watchdog + artifact download), `tools/tb520fu/test_tb520fu_tools.py`.
- History: [`docs/tb520fu/`](docs/tb520fu/) — `BUILD.md`, `CHANGELOG.md`, `KNOWN_ISSUES.md`, `RELEASE_HANDOFF.md`, `REMOVED_INSTRUMENTATION.md`.
