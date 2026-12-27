# TB520FU · Native macOS 27.3 on Lenovo YOGA Pad Pro AI 元启

Clean-room [UniXNU](https://github.com/UniXNU/UniXNU) device port bringing native **macOS 27.3 (`26C5035r`, arm64e)** to the **Lenovo YOGA Pad Pro AI 元启 (`TB520FU`, `lapis`, Qualcomm Snapdragon 8 Gen 3 / `SM8650-AB` 8-core)** — booting from internal UFS APFS into a **120 Hz desktop with Adreno 750 NativeMetal**, **Wi-Fi 7 and Bluetooth**, **6-speaker audio with dual microphones**, and **5 Gbps USB 3.1 OTG host with dock and USB-C DAC support**.

> **Authoritative compact status**: see [`STATUS.md`](STATUS.md).
> **Branch policy**: `tb520fu` is the active hardware bring-up branch and the reference for everything below.

## Project Lineage

| Layer | Repository |
| --- | --- |
| This port | `2333ok/UniXNU-tb710fu` branch `tb520fu` |
| Direct parent | [`nfe613920-cmyk/UniXNU-tb710fu`](https://github.com/nfe613920-cmyk/UniXNU-tb710fu) (`tb520fu` branch: `lapis` UEFI overlay, `release01` packaging) |
| Board lineage | [`limingerf/UniXNU-tb710fu`](https://github.com/limingerf/UniXNU-tb710fu) (TB710FU clean-room port) |
| Framework | [`UniXNU/UniXNU`](https://github.com/UniXNU/UniXNU) `0c1bac3d`, pinned in `upstream.lock.json` (XnuPrelink, DarwinBoot, ArmDTPlatform, NativeMetal) |

## Hardware Target

| Component | Lenovo TB520FU (`lapis`) Specification |
| --- | --- |
| **SoC** | Qualcomm Snapdragon 8 Gen 3 (`SM8650-AB`, 8-core: 1× Cortex-X4 + 5× Cortex-A720 + 2× Cortex-A520) |
| **Memory / Storage** | 12 GiB LPDDR5X, 256 GiB UFS 4.0 (persistent APFS System + Data volumes) |
| **Display** | 2944 × 1840 LCD at 120 Hz (`tb710fu-gop=1`, `vsync=120`, `dpu-scanout=2`) |
| **Touch / Backlight** | Novatek NT36532 multi-touch (`tb710fu-touch=3`), dual KTZ8866 backlight (`tb710fu-backlight=2`) |
| **GPU** | Qualcomm Adreno 750 with `NativeAdrenoMetal V2` (`driver_rev 7b8620c`, zero Vulkan / zero Turnip) |
| **Audio** | 6 speakers on `aw882xx` 6-channel amplifiers + dual microphones (`audio=4`, `audio-capture=1`) |
| **Wireless** | Qualcomm WCN7850: Wi-Fi 7 (`wifi=4`) and Bluetooth (`bt=4`) |
| **USB** | USB 3.1 5 Gbps OTG host through `PS5169` redriver (`Tb710fuOtg`), UCSI role switch, `AppleUSBAudio` for USB-C DACs |
| **OS Profile** | `macos-27.3-26C5035r` (arm64e, 4 KiB XNU, 8.90 GiB usable RAM) |

## Hardware Adaptation Status

Status is split strictly by verification stage. **Hardware Verified** means
flash-and-boot tested on TB520FU hardware running the `v19` baseline.

### Hardware Verified (on device)

| Subsystem | Verified Details |
| --- | --- |
| **macOS 27.3 desktop** | Persistent APFS Data volume, stable daily desktop, no `watchdogd` panic; 8.90 GiB usable memory (`9,114 MiB`) |
| **Display, touch, backlight** | 120 Hz scanout at 2944 px, NT36532 multi-touch, dual KTZ8866 brightness slider |
| **Adreno 750 GPU** | `NativeAdrenoMetal V2` (`7b8620c`) with cold-boot stability |
| **Wi-Fi 7 + Bluetooth** | WCN7850 5 GHz at 2401 Mbps; BLE mouse paired and working |
| **Audio** | 6-channel `aw882xx` speakers and dual-mic capture |
| **USB 3.1 5 Gbps OTG host** | `PS5169` redriver; unpowered VIA Labs `VL822` multi-port dock (USB 3.1 5 Gbps + USB 2.0 hubs) with keyboard/mouse receivers and USB disks; `ArmDTPlatform` power-tree handoff (`b6acc92`) |
| **USB-C digital DAC** | CX31993 recognized and playing after prelinking `AppleUSBAudio` + `IOAudioFamily` (`f575cc2`, `1a63611`) |

### Prelinked, Pending On-Device Test

| Subsystem | Details |
| --- | --- |
| **USB card reader** | `AppleUSBCardReader` present in the v19 prelink (91 kexts) |
| **USB wired Ethernet** | `cdc.ncm`, `cdc.ecm`, `ethernet.asix`, `realtek8153patcher`, `Billboard` present in the v19 prelink |

### Known Issues / Not Yet Enabled

| Item | State |
| --- | --- |
| **Reboot under high-load video playback** (e.g. Bilibili app) with USB audio attached or during Iris33 init | Under triage; `v19-debug` and `v19-noiris` diagnostic images packed and verified for the bisect |
| **Deep sleep** | `platform-sleep=0`; standby path disabled until validated |
| **Remaining ~760 MiB RAM** | `RAM_High` already extended to `0x8C0000000 + 0x22F800000`; needs a `DarwinBoot` update to lift its 8 GiB window check (`8.90 → ~9.63 GiB`) |
| **Sensors, camera (`tb710fu-cam=0`), DP Alt Mode, persistent dual boot** | Planned after stability work |

## Repository Layout

| Path | Responsibility |
| --- | --- |
| [`STATUS.md`](STATUS.md) | Authoritative compact status (≤ 80 lines) |
| `board.toml`, `configs/`, `hardware.toml`, `soc/` | Pinned TB520FU board profile and canonical boot-args. `board.toml` is part of the native XNU cache identity (`tools/ci_kernel.py:65`) and must stay frozen unless the kernel is rebuilt |
| [`docs/tb520fu/`](docs/tb520fu/) | TB520FU-specific documents: [`BOOT_ARGS_AND_PACKING.md`](docs/tb520fu/BOOT_ARGS_AND_PACKING.md), [`BUILD.md`](docs/tb520fu/BUILD.md), [`CHANGELOG.md`](docs/tb520fu/CHANGELOG.md), [`KNOWN_ISSUES.md`](docs/tb520fu/KNOWN_ISSUES.md), [`RELEASE_HANDOFF.md`](docs/tb520fu/RELEASE_HANDOFF.md), [`REMOVED_INSTRUMENTATION.md`](docs/tb520fu/REMOVED_INSTRUMENTATION.md) |
| [`docs/`](docs/) | Subsystem references: `HARDWARE.md`, `BOOT_ARGS.md`, `MEMORY_MAP_8GB.md`, `GPU_REFERENCE_A750.md`, `VIDEO_IRIS.md`, `WIFI_WCN7850.md`, `BLUETOOTH_WCN7850.md`, `AUDIO_AW88461_ADSP.md`, `INPUT_TOUCH_KEYS.md`, `PLATFORM_BACKLIGHT_RTC.md`, `POWER_BATTERY.md`, `USB_CDC_PORT.md`, `UEFI_PORT.md`, `FLASH_UFS.md`, `SOURCE_STORAGE_ABI.md` |
| [`tools/tb520fu/`](tools/tb520fu/) | `pack_image.py` (boot image packer and read-only verifier), `monitor_ci.py` (GitHub Actions queue watchdog and artifact download), `test_tb520fu_tools.py` (offline unit tests) |
| `package/`, `patches/`, `scripts/`, `firmware/`, `uefi/` | Kernel drivers, scoped XNU patches, build scripts, UEFI overlay |
| `tools/verify/`, `tools/ci_*.py` | L0 gates and cloud build drivers |

## Tools

```sh
# Read-only verification of any TB520FU boot image (writes nothing)
python tools/tb520fu/pack_image.py --verify-only --src <path-to-img>

# Pack a new kernel and/or runtime boot-args, with mandatory read-back verification
python tools/tb520fu/pack_image.py --src <base.img> --dst <out.img> \
    --kernel-zip <tb710fu-prelink.zip> --append-arg debug=0x14e

# Show the CI monitor configuration without touching the network
python tools/tb520fu/monitor_ci.py --dry-run --input stage=prelink

python -m unittest discover -s tools/tb520fu -p "test_*.py" -v
```

Hard packing invariants (`payload.fat == 83,886,080 B`, `FAT1 == FAT2`,
LZMA1/BootShim length agreement, GF(2) CRC32 compensation to `0x7B2560CB`,
4 KiB alignment, independent read-back) and the runtime boot-arg rules
(`< 1020 B`, never `data-reset=1`, keep `tb710fu-cam=0`) are documented in
[`docs/tb520fu/BOOT_ARGS_AND_PACKING.md`](docs/tb520fu/BOOT_ARGS_AND_PACKING.md).

## Cloud Build Workflows (GitHub Actions)

All macOS arm64e builds run on GitHub `macos-26` runners without committing
Apple binaries, IPSW members, credentials, or signing keys.

1. **`macos-kernel.yml`** — `stage: prelink` builds the native arm64e XNU kernel and strictly prelinks it (default); `native` is a compile/link-only check.
2. **`macos-prelink.yml`** — Retries strict prelinking from an existing `native` artifact.
3. **`macos-gpu-addon.yml`** — Builds the `NativeMetal` bundle and trustcache.
4. **`macos-userdata.yml`** — Builds the APFS `data.dbr` seed image.
5. **`uefi-firmware.yml`** — Builds the 3 MiB TB520FU UEFI FD image.

## Credits

- **[UniXNU](https://github.com/UniXNU/UniXNU)** — Darwin/XNU arm64e framework, `GopFramebuffer`, `AppleKeyStoreState`, `SoftwareAES`, `NativeMetal`.
- **[limingerf/UniXNU-tb710fu](https://github.com/limingerf/UniXNU-tb710fu)** and **[unixnu-tb710uefi](https://github.com/limingerf/unixnu-tb710uefi)** — clean-room TB710FU port and UEFI reference.
- **[nfe613920-cmyk/UniXNU-tb710fu](https://github.com/nfe613920-cmyk/UniXNU-tb710fu)** — TB520FU `lapis` overlay baseline.
- **[breezeczz/UniXNU-caihong](https://github.com/breezeczz/UniXNU-caihong)** — SM8650 WCN7850 and Bluetooth reference.
