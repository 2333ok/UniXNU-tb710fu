"""Assemble reviewed source inputs, invoke official firmware build, verify the actual FD."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import uuid

from ci_kernel import ROOT, LOCK, PROFILE, command, status_snapshot
from uefi_fv import inspect

REQUIRED = [
    'UniXNUPkg/Application/UniXNU/UniXNU.inf',
    'UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf',
    'UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.inf',
    'DarwinBootPkg/Driver/DarwinBoot.inf',
    'MdeModulePkg/Universal/Disk/DiskIoDxe/DiskIoDxe.inf',
    'MdeModulePkg/Universal/Disk/PartitionDxe/PartitionDxe.inf',
    'FatPkg/EnhancedFatDxe/Fat.inf',
    'MdeModulePkg/Universal/Disk/UnicodeCollation/EnglishDxe/EnglishDxe.inf',
    'SiliciumPkg/Drivers/SimpleFbDxe/SimpleFbDxe.inf',
    'tb520fuPkg/Drivers/Tb520fuKeyInputDxe/Tb520fuKeyInputDxe.inf',
    'tb520fuPkg/Drivers/Tb520fuRamoopsDxe/Tb520fuRamoopsDxe.inf',
    'tb520fuPkg/Drivers/Tb520fuDiagDxe/Tb520fuDiagDxe.inf',
]

# Opt-in UFS publication chain (TB520FU_ENABLE_UFS=1). These are the
# stock Qualcomm prebuilt DXE drivers under Binaries/tb520fu; they are verified in
# the real nested FFS volumes exactly like the source-only modules above.
UFS_REQUIRED = [
    'QcomPkg/Drivers/EnvDxe/EnvDxeEnhanced.inf',
    'QcomPkg/Drivers/SmemDxe/SmemDxe.inf',
    'QcomPkg/Drivers/DALSYSDxe/DALSYSDxe.inf',
    'QcomPkg/Drivers/HWIODxe/HWIODxe.inf',
    'QcomPkg/Drivers/ChipInfoDxe/ChipInfoDxe.inf',
    'QcomPkg/Drivers/PlatformInfoDxe/PlatformInfoDxe.inf',
    'QcomPkg/Drivers/HALIOMMUDxe/HALIOMMUDxe.inf',
    'QcomPkg/Drivers/ULogDxe/ULogDxe.inf',
    'QcomPkg/Drivers/CmdDbDxe/CmdDbDxe.inf',
    'QcomPkg/Drivers/PwrUtilsDxe/PwrUtilsDxe.inf',
    'QcomPkg/Drivers/NpaDxe/NpaDxe.inf',
    'QcomPkg/Drivers/RpmhDxe/RpmhDxe.inf',
    'QcomPkg/Drivers/ClockDxe/ClockDxe.inf',
    'QcomPkg/Drivers/ShmBridgeDxe/ShmBridgeDxeLA.inf',
    'QcomPkg/Drivers/TzDxe/ScmDxeCompat.inf',
    'QcomPkg/Drivers/UFSDxe/UFSDxe.inf',
]

# Opt-in USB Host (XHCI) + Hardware RNG peripheral chain (TB520FU_ENABLE_USB=1,
# requires TB520FU_ENABLE_UFS=1).
USB_REQUIRED = [
    'QcomPkg/Drivers/TLMMDxe/TLMMDxe.inf',
    'QcomPkg/Drivers/SPMIDxe/SPMIDxe.inf',
    'QcomPkg/Drivers/PmicDxe/PmicDxeLa.inf',
    'QcomPkg/Drivers/UsbPwrCtrlDxe/UsbPwrCtrlDxe.inf',
    'QcomPkg/Drivers/XhciPciEmulationDxe/XhciPciEmulationDxe.inf',
    'QcomPkg/Drivers/XhciDxe/XhciDxe.inf',
    'QcomPkg/Drivers/UsbConfigDxe/UsbConfigDxe.inf',
    'QcomPkg/Drivers/RNGDxe/RngDxe.inf',
]


PIL_DRIVER = 'QcomPkg/Drivers/PILDxe/PILDxe.inf'
PIL_CFG_GUID = '21e9bdd9-6c3f-4f10-84a5-bbec322741f1'
# Exact native configuration with no AUTO load section.
PIL_CFG_SHA256 = '544ed64385deca9050e50f81a6bbfc29e392db9abc099a688ae958585c58543e'

GLINK_REQUIRED = [
    f'QcomPkg/Drivers/{driver}/{driver}.inf'
    for driver in ('IPCCDxe', 'GLinkDxe', 'PmicGlinkDxe')
]


def _extract_stock_uefi_modules(stock_img: Path) -> dict[str, dict[str, bytes]]:
    """Extract PE32 and DXE_DEPEX payloads keyed by lowercase FFS FILE_GUID from a stock Qualcomm ELF uefi.img."""
    raw = stock_img.read_bytes()
    if raw[:4] != b'\x7fELF':
        raise SystemExit('Stock UEFI image is not an ELF container: ' + str(stock_img))
    e_phoff = struct.unpack_from('<Q', raw, 32)[0]
    e_phentsize, e_phnum = struct.unpack_from('<HH', raw, 54)
    fd = None
    for i in range(e_phnum):
        _, _, p_offset, _, _, p_filesz, _, _ = struct.unpack_from('<IIQQQQQQ', raw, e_phoff + i * e_phentsize)
        seg = raw[p_offset:p_offset + p_filesz]
        if b'_FVH' in seg[:0x100]:
            fd = seg
            break
    if fd is None:
        raise SystemExit('Could not locate _FVH segment in stock UEFI image: ' + str(stock_img))
    found: dict[str, dict[str, bytes]] = {}

    def walk_fv(fv: bytes) -> None:
        idx = fv.find(b'_FVH')
        if idx < 0x28:
            return
        base = idx - 0x28
        fv_len = struct.unpack_from('<Q', fv, base + 0x20)[0]
        hdr_len = struct.unpack_from('<H', fv, base + 0x30)[0]
        pos = base + hdr_len
        end = min(len(fv), base + fv_len)
        while pos + 24 <= end:
            pos = (pos + 7) & ~7
            if pos + 24 > end:
                break
            gbytes = fv[pos:pos + 16]
            ftype = fv[pos + 18]
            fattr = fv[pos + 19]
            if gbytes == b'\xff' * 16 and ftype == 0xff:
                break
            fsz = fv[pos + 20] | (fv[pos + 21] << 8) | (fv[pos + 22] << 16)
            hsz = 24
            if (fattr & 0x01) or fsz == 0xffffff:
                if pos + 32 > end:
                    break
                fsz = struct.unpack_from('<Q', fv, pos + 24)[0]
                hsz = 32
            if fsz < hsz or pos + fsz > end:
                break
            if ftype != 0xf0:
                guid_str = str(uuid.UUID(bytes_le=gbytes)).lower()
                body = fv[pos + hsz:pos + fsz]
                spos = 0
                entry: dict[str, bytes] = {}
                while spos + 4 <= len(body):
                    ssz = body[spos] | (body[spos + 1] << 8) | (body[spos + 2] << 16)
                    stype = body[spos + 3]
                    shdr = 4
                    if ssz == 0xffffff:
                        ssz = struct.unpack_from('<I', body, spos + 4)[0]
                        shdr = 8
                    if ssz < shdr or spos + ssz > len(body):
                        break
                    sbody = body[spos + shdr:spos + ssz]
                    if stype == 0x10:
                        entry['pe32'] = sbody
                    elif stype == 0x19 and guid_str == PIL_CFG_GUID:
                        entry['raw'] = sbody
                    elif stype == 0x13:
                        entry['depex'] = sbody
                    elif stype == 0x02 and len(sbody) >= 20:
                        data_off = struct.unpack_from('<H', sbody, 16)[0]
                        inner = sbody[data_off - shdr:]
                        if inner[:2] == b'\x1f\x8b':
                            walk_fv(gzip.decompress(inner))
                    elif stype == 0x17:
                        walk_fv(sbody)
                    spos = (spos + ssz + 3) & ~3
                if entry:
                    found[guid_str] = entry
            pos += fsz

    walk_fv(fd)
    return found


def _overlay_stock_tb520fu_modules(board_view: Path, stock_img: Path, required: list[str]) -> str:
    """Replace staged giulia PE32/DEPEX files with native TB520FU binaries from stock uefi_b.img."""
    stock_mods = _extract_stock_uefi_modules(stock_img)
    if PIL_DRIVER in required:
        cfg = stock_mods.get(PIL_CFG_GUID, {}).get('raw', b'')
        if hashlib.sha256(cfg).hexdigest() != PIL_CFG_SHA256:
            raise SystemExit('Unexpected or missing native TB520FU uefipil.cfg')
        (board_view / 'RawFiles').mkdir(exist_ok=True)
        (board_view / 'RawFiles/uefipil.cfg').write_bytes(cfg)
    # Verified SM8650/TB520FU patches:
    # - ClockDxe     @ 0xa810 : skip power-domain teardown (prevents black screen on live display)
    # - UFSDxe       @ 0xa468 : issue START_STOP_UNIT(Active) before WLUN 0xD0 ready check
    # - SPMI         @ 0x154c : return EFI_SUCCESS from ReadModifyWriteLongByte (prevents SPMI write lockup)
    # - PmicDxe      @ 0x1b8b8: return EFI_SUCCESS from SPMI WriteLong wrapper (prevents rail teardown/black screen)
    # - PmicDxe      @ 0x11d14: skip offline charging post-init, which requires I2C
    # - UsbConfigDxe @ 0x561c : skip ACPI DSDT USB0 table patch when no ACPI DSDT is loaded
    patches = {
        '4db5dea6-5302-4d1a-8a82-677a683b0d29': [(0xa810, bytes.fromhex('96ffff97'), bytes.fromhex('e0031f2a'))],
        '0d35cd8e-97ea-4f9a-96af-0f0d89f76567': [(0xa468, bytes.fromhex('4505009480fdff35'), bytes.fromhex('210080528f050094'))],
        '2a7b4bef-80cd-49e1-b473-374ba4d673fc': [(0x154c, bytes.fromhex('400500b4fd7bbaa9'), bytes.fromhex('e0031f2ac0035fd6'))],
        '5776232e-082d-4b75-9a0e-fe1d13f7a5d9': [
            (0x1b8b8, bytes.fromhex('fd7bbfa9fd030091'), bytes.fromhex('e0031f2ac0035fd6')),
            (0x11d14, bytes.fromhex('fd7bbea9f30b00f9'), bytes.fromhex('e0031f2ac0035fd6')),
        ],
        'cd823a4d-7dec-4531-ae5d-4134fa4127b8': [(0x561c, bytes.fromhex('a8010034'), bytes.fromhex('0d000014'))],
    }
    replaced = 0
    for rel in required:
        inf = board_view / rel
        text = inf.read_text(encoding='utf-8')
        gm = re.search(r'^\s*FILE_GUID\s*=\s*([0-9A-Fa-f-]{36})', text, re.M)
        if not gm:
            raise SystemExit('Missing FILE_GUID in ' + str(inf))
        guid = gm.group(1).lower()
        mod = stock_mods.get(guid)
        if not mod or 'pe32' not in mod:
            raise SystemExit(f'Stock TB520FU image missing module {rel} ({guid})')
        pe32 = bytearray(mod['pe32'])
        if guid in patches:
            for off, orig, repl in patches[guid]:
                if bytes(pe32[off:off + len(orig)]) != orig:
                    raise SystemExit(f'Unexpected instruction bytes at 0x{off:x} in stock {rel}')
                pe32[off:off + len(repl)] = repl
        pe_m = re.search(r'^\s*PE32\|([^|]+)\|', text, re.M)
        if not pe_m:
            raise SystemExit('Missing PE32 entry in ' + str(inf))
        (inf.parent / pe_m.group(1).strip()).write_bytes(bytes(pe32))
        dep_m = re.search(r'^\s*DXE_DEPEX\|([^|]+)\|', text, re.M)
        if dep_m and 'depex' in mod:
            (inf.parent / dep_m.group(1).strip()).write_bytes(mod['depex'])
        replaced += 1
    return f'stock-tb520fu:{stock_img.name} ({replaced} modules)'


def _git_head(path: Path) -> str:
    return subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()


def audit_darwinboot(darwinboot: Path, expected: str, stage: str) -> None:
    actual = _git_head(darwinboot)
    if actual != expected:
        raise SystemExit(f'DarwinBoot revision differs from upstream.lock.json ({stage}): '
                         f'{actual} != {expected}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['build', 'collect'])
    parser.add_argument('--ufs', action='store_true',
                        help='build with the opt-in UFS publication chain (TB520FU_ENABLE_UFS=1)')
    parser.add_argument('--usb', action='store_true',
                        help='build with the opt-in USB Host (XHCI) + RNG chain (implies --ufs)')
    parser.add_argument('--manual-menu', action='store_true',
                        help='wait for a menu selection without auto-booting an EFI entry')
    parser.add_argument('--pil-proxy', action='store_true',
                        help='register native PIL resource proxies (implies --pil)')
    parser.add_argument('--pil', action='store_true',
                        help='register the native PIL driver with pinned configuration (implies --glink)')
    parser.add_argument('--glink', action='store_true',
                        help='include native IPCC and GLINK protocols without loading ADSP (implies --usb)')
    parser.add_argument('--lzma', action='store_true',
                        help='apply the DarwinBoot LZMA kernel patch and build that loader variant')
    parser.add_argument('--stock-uefi', type=Path, default=None,
                        help='optional local TB520FU stock uefi_a/uefi_b ELF image to source native DXEs from')
    parser.add_argument('--lapis-early', action='store_true',
                        help='read-only FAT inside ABL initrd, no UFS, manual LZMA boot')
    parser.add_argument('--lapis-shim-fat', action='store_true',
                        help='consume EARLY-03 FAT copied by the paired BootShim')
    parser.add_argument('--lapis-bands', action='store_true', help='EARLY-04 handoff diagnostics')
    parser.add_argument('--lapis-retention', action='store_true', help='EARLY-05 previous boot RAM comparison')
    parser.add_argument('--lapis-stages', action='store_true', help='EARLY-06 KVA and arm_init retention')
    parser.add_argument('--lapis-frame', action='store_true', help='EARLY-07 arm_init frame retention')
    parser.add_argument('--lapis-kc', action='store_true', help='EARLY-08 KC retention')
    parser.add_argument('--lapis-compact', action='store_true', help='EARLY-09 KC first, three lines')
    parser.add_argument('--lapis-fixups', action='store_true', help='EARLY-10 KC relocation counts')
    parser.add_argument('--lapis-marker', action='store_true', help='EARLY-11 paired kernel and reader')
    parser.add_argument('--lapis-cpu', action='store_true', help='EARLY-12 stage 13 diagnostics')
    parser.add_argument('--lapis-split', action='store_true', help='EARLY-13 timer and CPU returns')
    parser.add_argument('--lapis-cluster', action='store_true', help='EARLY-14 AMP CPU types')
    parser.add_argument('--lapis-kdebug', action='store_true', help='EARLY-15 retained startup labels')
    parser.add_argument('--lapis-vmtrace', action='store_true', help='EARLY-16 VM startup labels')
    parser.add_argument('--lapis-pages', action='store_true', help='EARLY-17 VM page counters')
    parser.add_argument('--lapis-trace', action='store_true', help='EARLY-23 policy and tracing return checkpoints')
    parser.add_argument('--lapis-commpage', action='store_true', help='EARLY-22 commpage return checkpoints')
    parser.add_argument('--lapis-screen', action='store_true', help='EARLY-21 IRQ and screen return checkpoints')
    parser.add_argument('--lapis-bootstrap', action='store_true', help='EARLY-20 kernel bootstrap checkpoints')
    parser.add_argument('--lapis-vmpages', action='store_true', help='EARLY-19 VM checkpoints')
    parser.add_argument('--lapis-memlimit', action='store_true', help='EARLY-18 2 GiB comparison')
    args = parser.parse_args()
    if args.lapis_trace:
        args.lapis_commpage = True
    if args.lapis_commpage:
        args.lapis_screen = True
    if args.lapis_screen:
        args.lapis_bootstrap = True
    if args.lapis_bootstrap:
        args.lapis_vmpages = True
    if args.lapis_vmpages:
        args.lapis_memlimit = True
    if args.lapis_memlimit:
        args.lapis_pages = True
    if args.lapis_pages:
        args.lapis_vmtrace = True
    if args.lapis_vmtrace:
        args.lapis_kdebug = True
    if args.lapis_kdebug:
        args.lapis_cluster = True
    if args.lapis_cluster:
        args.lapis_split = True
    if args.lapis_split:
        args.lapis_cpu = True
    if args.lapis_cpu:
        args.lapis_marker = True
    if args.lapis_marker:
        args.lapis_fixups = True
    if args.lapis_fixups:
        args.lapis_compact = True
    if args.lapis_compact:
        args.lapis_kc = True
    if args.lapis_kc:
        args.lapis_frame = True
    if args.lapis_frame:
        args.lapis_stages = True
    if args.lapis_stages:
        args.lapis_retention = True
    if args.lapis_retention:
        args.lapis_bands = True
    if args.lapis_bands:
        args.lapis_shim_fat = True
    if args.lapis_shim_fat:
        args.lapis_early = True
    if args.lapis_early:
        args.lzma = args.manual_menu = True
    if args.pil_proxy:
        args.pil = True
    if args.pil:
        args.glink = True
    if args.glink:
        args.usb = True
    if args.usb:
        args.ufs = True
    if args.lapis_early and args.ufs:
        raise SystemExit('lapis-early excludes the UFS chain')
    usb_required = USB_REQUIRED + (GLINK_REQUIRED if args.glink else [])
    if args.pil:
        if args.pil_proxy:
            usb_required.append('QcomPkg/Drivers/PILProxyDxe/PILProxyDxe.inf')
        usb_required.append(PIL_DRIVER)
    source, uefi = ROOT / '.work/UniXNU', ROOT / '.work/uefi-sheng'
    output = ROOT / '.work/firmware-artifacts'
    output.mkdir(parents=True, exist_ok=True)
    work = source / 'out/tb710fu' / PROFILE / 'tb710fu_macos'
    if args.mode == 'collect':
        if (work / 'logs').is_dir():
            shutil.copytree(work / 'logs', output / 'logs', dirs_exist_ok=True)
        for item in (ROOT / 'upstream.lock.json', ROOT / 'unixnu.lock'):
            if item.is_file():
                shutil.copy2(item, output / item.name)
        return
    for path, expected in ((source, LOCK['unixnu']['commit']), (uefi, LOCK['uefi']['commit'])):
        actual = subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()
        if actual != expected:
            raise SystemExit('Unexpected source revision: ' + str(path))
    key_test = ROOT / 'firmware/overlay/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuKeyInputDxe/Test/tb520fu_keys_host.c'
    key_binary = output / 'tb520fu-keys-host'
    command(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pedantic', '-fsanitize=address,undefined',
             '-fno-omit-frame-pointer', key_test, '-o', key_binary], ROOT, output / 'input-test-build.log')
    command([key_binary], ROOT, output / 'input-test.log')
    log_test = ROOT / 'firmware/overlay/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuRamoopsDxe/Test/ramoops_host.c'
    log_binary = output / 'ramoops-host'
    command(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pedantic', '-fsanitize=address,undefined',
             '-fno-omit-frame-pointer', log_test, '-o', log_binary], ROOT, output / 'ramoops-test-build.log')
    command([log_binary], ROOT, output / 'ramoops-test.log')
    gpt_test = ROOT / 'firmware/overlay/Platforms/Lenovo/tb520fuPkg/Drivers/Tb520fuDiagDxe/Test/gpt_diag_host.c'
    gpt_binary = output / 'tb520fu-gpt-host'
    command(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pedantic', '-fsanitize=address,undefined',
             '-fno-omit-frame-pointer', gpt_test, '-o', gpt_binary], ROOT, output / 'gpt-test-build.log')
    command([gpt_binary], ROOT, output / 'gpt-test.log')
    # Patches are routed by target tree and applied in two phases. The 0001
    # SimpleFb patch targets the uefi-sheng checkout and can go on immediately.
    # The 0002 DarwinBoot patch targets UniXNU's drivers/DarwinBoot gitlink, which
    # only becomes a populated checkout after 'defconfig' runs feeds.fetch. It is
    # therefore applied in the second phase, after defconfig, and only when the
    # LZMA kernel variant is requested.
    simplefb_patches = []
    darwinboot_patches = []
    framework_patches = []
    for patch in sorted((ROOT / 'firmware/patches').glob('*.patch')):
        name = patch.name
        if name in ('0037-unixnu-lapis-trace-volume.patch','0038-darwinboot-lapis-trace.patch') and not args.lapis_trace:
            continue
        if name in ('0035-unixnu-lapis-commpage-volume.patch','0036-darwinboot-lapis-commpage.patch') and not args.lapis_commpage:
            continue
        if name in ('0033-unixnu-lapis-screen-volume.patch','0034-darwinboot-lapis-screen.patch') and not args.lapis_screen:
            continue
        if name in ('0031-unixnu-lapis-bootstrap-volume.patch','0032-darwinboot-lapis-bootstrap-reader.patch') and not args.lapis_bootstrap:
            continue
        if name in ('0029-unixnu-lapis-vm-volume.patch','0030-darwinboot-lapis-vm-reader.patch') and not args.lapis_vmpages:
            continue
        if name in ('0027-unixnu-lapis-memlimit.patch','0028-darwinboot-lapis-memlimit.patch') and not args.lapis_memlimit:
            continue
        if name == '0026-darwinboot-lapis-pages.patch' and not args.lapis_pages:
            continue
        if name == '0025-darwinboot-lapis-vmtrace.patch' and not args.lapis_vmtrace:
            continue
        if name == '0024-darwinboot-lapis-kdebug.patch' and not args.lapis_kdebug:
            continue
        if name.startswith(('0022-unixnu-lapis-cluster-', '0023-darwinboot-lapis-cluster')) and not args.lapis_cluster:
            continue
        if name.startswith(('0020-unixnu-lapis-split-', '0021-darwinboot-lapis-split')) and not args.lapis_split:
            continue
        if name.startswith('0019-') and not args.lapis_cpu:
            continue
        if name in ('0017-unixnu-lapis-stage-volume.patch', '0018-darwinboot-lapis-stage-reader.patch') and not args.lapis_marker:
            continue
        if name == '0016-darwinboot-lapis-fixups.patch' and not args.lapis_fixups:
            continue
        if name == '0015-darwinboot-lapis-compact.patch' and not args.lapis_compact:
            continue
        if name == '0014-darwinboot-lapis-kc.patch' and not args.lapis_kc:
            continue
        if name == '0013-darwinboot-lapis-frame.patch' and not args.lapis_frame:
            continue
        if name == '0012-darwinboot-lapis-stages.patch' and not args.lapis_stages:
            continue
        if name == '0011-darwinboot-lapis-retention.patch' and not args.lapis_retention:
            continue
        if name == '0010-darwinboot-lapis-bands.patch' and not args.lapis_bands:
            continue
        if name == '0009-unixnu-lapis-shim-fat.patch' and not args.lapis_shim_fat:
            continue
        if name in ('0007-unixnu-lapis-initrd.patch', '0008-unixnu-lapis-report.patch') and not args.lapis_early:
            continue
        if name == '0005-unixnu-skip-second-menu.patch' and args.manual_menu:
            continue
        if name == '0006-unixnu-manual-menu.patch' and not args.manual_menu:
            continue
        if 'simplefb' in name:
            simplefb_patches.append(patch)
        elif 'unixnu-' in name:
            framework_patches.append(patch)
        elif 'darwinboot' in name:
            darwinboot_patches.append(patch)
        else:
            raise SystemExit('Unrouted firmware patch: ' + name)
    for patch in framework_patches:
        command(['git', '-C', source, 'apply', '--check', patch], ROOT)
        command(['git', '-C', source, 'apply', patch], ROOT)
    for patch in simplefb_patches:
        command(['git', '-C', uefi, 'apply', '--check', patch], ROOT)
        command(['git', '-C', uefi, 'apply', patch], ROOT)
    shutil.copytree(ROOT / 'firmware/overlay', uefi, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    if args.ufs:
        # Flip the reviewed opt-in gate in the deployed copy only. The repository
        # default stays 0, so the source-only baseline is unchanged. The preflight
        # accepts exactly this one file difference when UNIXNU_ENABLE_UFS=1.
        dsc = uefi / 'Platforms/Lenovo/tb520fuPkg/tb520fu.dsc'
        text = dsc.read_text(encoding='utf-8')
        replaced, count = re.subn(r'^(\s*TB520FU_ENABLE_UFS\s*=\s*)0(\s*)$', r'\g<1>1\2', text, flags=re.M)
        if count != 1:
            raise SystemExit('Could not enable TB520FU_ENABLE_UFS exactly once in the deployed DSC')
        dsc.write_text(replaced, encoding='utf-8')
        os.environ['UNIXNU_ENABLE_UFS'] = '1'
    if args.usb:
        dsc = uefi / 'Platforms/Lenovo/tb520fuPkg/tb520fu.dsc'
        text = dsc.read_text(encoding='utf-8')
        replaced, count = re.subn(r'^(\s*TB520FU_ENABLE_USB\s*=\s*)0(\s*)$', r'\g<1>1\2', text, flags=re.M)
        if count != 1:
            raise SystemExit('Could not enable TB520FU_ENABLE_USB exactly once in the deployed DSC')
        os.environ['UNIXNU_ENABLE_USB'] = '1'
        for gate, enabled in (('GLINK', args.glink), ('PIL', args.pil), ('PIL_PROXY', args.pil_proxy)):
            if enabled:
                replaced, count = re.subn(rf'^(\s*TB520FU_ENABLE_{gate}\s*=\s*)0(\s*)$',
                                          r'\g<1>1\2', replaced, flags=re.M)
                if count != 1:
                    raise SystemExit(f'Expected exactly one {gate} gate in deployed DSC')
        dsc.write_text(replaced, encoding='utf-8')
    driver = [sys.executable, str(source / 'unixnu')]
    common = ['-D', str(ROOT), '--os', PROFILE]
    command(driver + ['defconfig', 'tb710fu_macos_defconfig'] + common, source, output / 'defconfig.log')
    # defconfig only writes .config; it does not initialize submodules. DarwinBoot
    # is a gitlink under UniXNU (drivers/DarwinBoot), so initialize exactly that
    # submodule and check it out at the lockfile revision for every firmware
    # variant, not only the LZMA one. The LZMA patches below are applied only
    # for --lzma.
    # Force the explicit init to check out the gitlink even if a previous run
    # left the update=none pin set below.
    command(['git', '-C', str(source), '-c', 'submodule.drivers/DarwinBoot.update=checkout',
             'submodule', 'update', '--init', '--depth', '1',
             '--', 'drivers/DarwinBoot'], ROOT, output / 'darwinboot-submodule.log')
    darwinboot = source / 'drivers/DarwinBoot'
    if not (darwinboot / '.git').exists():
        raise SystemExit('DarwinBoot submodule still not populated after explicit init')
    # UniXNU@0c1bac3d pins the drivers/DarwinBoot gitlink to 5243c68e, which
    # predates 65b337aa. Check out the lockfile revision here, then pin the
    # submodule in the UniXNU build checkout: feeds.update_submodules() runs
    # `git submodule update --init --recursive` during `build firmware`, and
    # for a clean (non-LZMA) checkout that would otherwise silently restore
    # the old 5243c68e gitlink. With update=none DarwinBoot stays at the
    # locked revision for every variant.
    bootloader_commit = LOCK['darwin_boot']['commit']
    actual = _git_head(darwinboot)
    if actual != bootloader_commit:
        command(['git', '-C', str(darwinboot), 'fetch', '--depth', '1', 'origin', bootloader_commit],
                ROOT, output / 'darwinboot-submodule.log')
        command(['git', '-C', str(darwinboot), 'checkout', '--detach', bootloader_commit],
                ROOT, output / 'darwinboot-submodule.log')
    audit_darwinboot(darwinboot, bootloader_commit, 'after checkout')
    command(['git', '-C', str(source), 'config', '--local',
             'submodule.drivers/DarwinBoot.update', 'none'], ROOT, output / 'darwinboot-submodule.log')
    if args.lzma:
        for patch in darwinboot_patches:
            command(['git', '-C', str(darwinboot), 'apply', '--check', patch], ROOT)
            command(['git', '-C', str(darwinboot), 'apply', patch], ROOT)
        os.environ['UNIXNU_ENABLE_LZMA'] = '1'
        # The LZMA decoder is a NULL library; NULL| paths are only valid in a DSC
        # component override block, not in an INF [LibraryClasses] section. Add the
        # override to the deployed board DSC so DarwinBoot links it.
        dsc = uefi / 'Platforms/Lenovo/tb520fuPkg/tb520fu.dsc'
        dtext = dsc.read_text(encoding='utf-8')
        flat = '  DarwinBootPkg/Driver/DarwinBoot.inf\n'
        block = ('  DarwinBootPkg/Driver/DarwinBoot.inf {\n'
                 '    <LibraryClasses>\n'
                 '      NULL|MdeModulePkg/Library/LzmaCustomDecompressLib/LzmaCustomDecompressLib.inf\n'
                 '      ExtractGuidedSectionLib|MdePkg/Library/DxeExtractGuidedSectionLib/DxeExtractGuidedSectionLib.inf\n'
                 '  }\n')
        if block in dtext:
            pass
        elif flat in dtext:
            dtext = dtext.replace(flat, block, 1)
            dsc.write_text(dtext, encoding='utf-8')
        else:
            raise SystemExit('DarwinBoot DSC component not found in a form the LZMA override can replace')
    status_snapshot(driver, common, source, output / 'status.json')
    if args.ufs:
        # Device-Binaries publishes the SM8650 module set as Binaries/giulia; this
        # board has no upstream tree of its own. Clone the exact gitlink commit that
        # the pinned UEFI checkout records, then present it under the board's own
        # name so the deployed DSC/FDF and check-board.py read Binaries/tb710fu.
        # Nothing here is committed: the clone and the copy live in the build
        # checkout only.
        gitlink = subprocess.check_output(
            ['git', '-C', str(uefi), 'ls-tree', 'HEAD', 'Binaries'], text=True).split()
        if len(gitlink) < 3:
            raise SystemExit('Cannot resolve the Binaries gitlink in the pinned UEFI checkout')
        pinned = gitlink[2]
        binaries = uefi / 'Binaries'
        if binaries.is_dir():
            shutil.rmtree(binaries)
        command(['git', 'clone', '--no-checkout',
                 'https://github.com/Project-Silicium/Device-Binaries.git', str(binaries)],
                ROOT, output / 'uefi-binaries-clone.log')
        command(['git', '-C', str(binaries), 'fetch', '--depth', '1', 'origin', pinned],
                ROOT, output / 'uefi-binaries-clone.log')
        command(['git', '-C', str(binaries), 'checkout', '--detach', pinned],
                ROOT, output / 'uefi-binaries-clone.log')
        published = binaries / 'giulia'
        if not published.is_dir():
            listing = sorted(p.name for p in binaries.iterdir())
            raise SystemExit('Binaries/giulia missing at ' + pinned + '; found: ' + repr(listing))
        board_view = binaries / 'tb520fu'
        if board_view.is_dir():
            shutil.rmtree(board_view)
        shutil.copytree(published, board_view)
        stock_uefi = args.stock_uefi
        if stock_uefi is None:
            candidate = ROOT.parent.parent / 'device-dump/boot-chain/uefi_b.img'
            if candidate.is_file():
                stock_uefi = candidate
        if args.glink and stock_uefi is None:
            raise SystemExit('--glink requires the native TB520FU UEFI image')
        ufs_binary_source = 'giulia-fallback'
        vendor_required = list(UFS_REQUIRED) + (usb_required if args.usb else [])
        if stock_uefi is not None:
            ufs_binary_source = _overlay_stock_tb520fu_modules(board_view, stock_uefi, vendor_required)
        for name in vendor_required:
            if not (board_view / name).is_file():
                raise SystemExit('Peripheral chain INF missing from the published set: ' + name)
    else:
        # board.toml lists {uefi}/Binaries/tb710fu in [firmware.packages], but only
        # the --ufs build materialises it. EDK2 errors with 'One Path in
        # PACKAGES_PATH doesn't exist' for a missing directory, so create an empty
        # one for the non-UFS variants (baseline and --lzma). It contributes no
        # modules because the gate in tb710fu.dsc is off.
        board_view = uefi / 'Binaries/tb520fu'
        board_view.mkdir(parents=True, exist_ok=True)
    audit_darwinboot(darwinboot, bootloader_commit, 'pre-build')
    command(driver + ['build', 'firmware', '--uefi', str(uefi), '--target', 'DEBUG', '-j', '3'] + common, source, output / 'build-firmware.log')
    audit_darwinboot(darwinboot, bootloader_commit, 'post-build')
    fd = uefi / 'Build/tb520fuPkg/DEBUG_CLANGPDB/FV/SILICIUM_UEFI.fd'
    data = fd.read_bytes()
    if len(data) != 0x300000:
        raise SystemExit('FD size does not match the reviewed 3 MiB layout')
    sys.path.insert(0, str(source / 'scripts'))
    from unixnu.cli import parser as cli_parser
    from unixnu.config import Context
    from unixnu import feeds
    ctx = Context(cli_parser().parse_args(['status'] + common))
    feeds.resolve(ctx)
    edk2 = ctx.modules[('refer', 'edk2')].path
    fields = {'uefi': str(uefi), 'tree': str(ctx.tree), 'edk2': str(edk2)}
    packages = [Path(item.format(**fields)) for item in ctx.board['firmware']['packages']]
    parsed = inspect(data)
    if args.lapis_early and '0d35cd8e-97ea-4f9a-96af-0f0d89f76567' in parsed['file_guids']:
        raise SystemExit('Unexpected UFSDxe in RAM-only build')
    if '8bd3b475-401a-4b0b-9315-edee61a1eae5' in parsed['file_guids']:
        raise SystemExit('VcsDxe excluded after NPA-03 white screen')
    if (PIL_CFG_GUID in parsed['file_guids']) != args.pil:
        raise SystemExit('PIL configuration in FD does not match --pil')
    modules = []
    for name in REQUIRED:
        inf = next((root / name for root in packages if (root / name).is_file()), None)
        if inf is None:
            raise SystemExit('Required INF source not found: ' + name)
        match = re.search(r'^\s*FILE_GUID\s*=\s*([0-9A-Fa-f-]{36})', inf.read_text(), re.M)
        if not match or match.group(1).lower() not in parsed['file_guids']:
            raise SystemExit('Required module not found in actual nested FFS volumes: ' + name)
        modules.append({'inf': name, 'file_guid': match.group(1).lower()})
    ufs_modules = []
    usb_modules = []
    if args.ufs:
        # The vendor set lives under the Binaries/tb520fu package root, which is not
        # in the board's [firmware.packages] list; resolve it against the UEFI checkout.
        for name in UFS_REQUIRED:
            inf = uefi / 'Binaries/tb520fu' / name
            if not inf.is_file():
                raise SystemExit('UFS chain INF missing from the pinned UEFI checkout: ' + name)
            match = re.search(r'^\s*FILE_GUID\s*=\s*([0-9A-Fa-f-]{36})', inf.read_text(), re.M)
            if not match or match.group(1).lower() not in parsed['file_guids']:
                raise SystemExit('UFS chain module not found in actual nested FFS volumes: ' + name)
            ufs_modules.append({'inf': 'Binaries/tb520fu/' + name, 'file_guid': match.group(1).lower()})
        if args.usb:
            for name in usb_required:
                inf = uefi / 'Binaries/tb520fu' / name
                if not inf.is_file():
                    raise SystemExit('USB chain INF missing from the pinned UEFI checkout: ' + name)
                match = re.search(r'^\s*FILE_GUID\s*=\s*([0-9A-Fa-f-]{36})', inf.read_text(), re.M)
                if not match or match.group(1).lower() not in parsed['file_guids']:
                    raise SystemExit('USB chain module not found in actual nested FFS volumes: ' + name)
                usb_modules.append({'inf': 'Binaries/tb520fu/' + name, 'file_guid': match.group(1).lower()})
        for name in modules + ufs_modules + usb_modules:
            if name['inf'].endswith(('DisplayDxe.inf', 'VcsDxe.inf')):
                raise SystemExit('Excluded vendor module present in the UFS/USB volume: ' + name['inf'])
    overlay = [{'path': str(path.relative_to(ROOT / 'firmware/overlay')), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
               for path in sorted((ROOT / 'firmware/overlay').rglob('*')) if path.is_file() and '__pycache__' not in path.parts]
    # 0039-unixnu-ramdisk-shim-fat.patch is routed unconditionally into
    # framework_patches: every variant must carry the BootShim 0xB9000000 FAT
    # probe, or the temporary fastboot boot image cannot publish payload.fat.
    ramdisk_src = source / 'package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.c'
    if not ramdisk_src.is_file():
        raise SystemExit('UniXNURamDiskDxe source missing after build')
    ramdisk_text = ramdisk_src.read_text()
    if ('TB520FU-EARLY01!' not in ramdisk_text) or ('0x7B2560CBU' not in ramdisk_text):
        raise SystemExit('UniXNURamDiskDxe BootShim 0xB9000000 FAT patch (0039) missing from built source')
    # Also verify the patched DarwinBoot made it into the FD. Its FILE_GUID is
    # 1B64AF87-8415-4B57-9B16-680D70913B9F; the LZMA variant must show the new
    # DARWINBOOT strings, which we check against the built module's source.
    lzma_verified = False
    if args.lzma:
        db_src = source / 'drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c'
        # The linker brought the patched object into the built FD (the build step
        # succeeded only after resolving LzmaCustomDecompressLib), so verify the
        # source still carries the patch and the module GUID is in the volume.
        lzma_verified = ('LzmaUefiDecompress' in db_src.read_text()
                         and '1b64af87-8415-4b57-9b16-680d70913b9f' in parsed['file_guids'])
        if not lzma_verified:
            raise SystemExit('LZMA DarwinBoot patch did not reach the built firmware volume')
    report = {'stage': 'firmware-built', 'target': 'AARCH64 DEBUG CLANGPDB',
              'device_source_commit': os.environ.get('GITHUB_SHA') or subprocess.check_output(
                  ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'uefi_source_commit': LOCK['uefi']['commit'], 'framework_commit': LOCK['unixnu']['commit'],
              'fd_base': '0xA7100000', 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
              'required_modules': modules, 'volumes': parsed['volumes'], 'overlay': overlay,
              'vendor_binary_inputs': bool(args.ufs), 'uefi_secure_boot': 'development-disabled',
              'abl_changed': False, 'hardware_boot_verified': False,
              'ufs_chain': {'enabled': bool(args.ufs), 'source': ufs_binary_source if args.ufs else None, 'modules': ufs_modules},
              'manual_menu': args.manual_menu, 'lapis_early': args.lapis_early,
              'lapis_shim_fat': args.lapis_shim_fat,
              'usb_chain': {'enabled': bool(args.usb), 'glink': args.glink, 'pil': args.pil,
                            'pil_proxy': args.pil_proxy, 'modules': usb_modules},
              'lzma_kernel': {'enabled': bool(args.lzma), 'darwinboot_patched': lzma_verified}}
    report['input'] = {'driver': REQUIRED[9], 'host_model_test': 'PASS',
                       'physical_keys_verified': False, 'pmic_configuration_writes': False}
    report['ramoops_viewer'] = {'driver': REQUIRED[10], 'host_decoder_test': 'PASS',
                               'physical_base': '0xa2000000', 'bytes': 0x40000,
                               'ecc_layouts': [0, 16], 'ecc_repair': False,
                               'raw_zone_writes': False, 'hardware_verified': False,
                               'framework_tools_patch': True}
    handoff = {'enabled': args.lapis_bands, 'retention': args.lapis_retention, 'stages': args.lapis_stages, 'frame': args.lapis_frame, 'kc': args.lapis_kc, 'compact': args.lapis_compact, 'fixups': args.lapis_fixups, 'marker': args.lapis_marker, 'cpu': args.lapis_cpu, 'split': args.lapis_split, 'cluster': args.lapis_cluster, 'kdebug': args.lapis_kdebug, 'vmtrace': args.lapis_vmtrace, 'pages': args.lapis_pages, 'memlimit': args.lapis_memlimit, 'vmpages': args.lapis_vmpages, 'bootstrap': args.lapis_bootstrap, 'screen': args.lapis_screen, 'commpage': args.lapis_commpage, 'trace': args.lapis_trace, 'hardware_verified': False}
    if args.lzma:
        entry_source = source / 'drivers/DarwinBoot/DarwinBootPkg/Driver/Entry.S'
        entry_text = entry_source.read_text()
        if entry_text.count('TB_HANDOFF_COLOR') != (6 if args.lapis_bands else 5):
            raise SystemExit('DarwinBoot post-green stage patch missing from built source')
        handoff.update({'entry_source_sha256': hashlib.sha256(entry_source.read_bytes()).hexdigest(),
                        'bands': {'green': 'DarwinEnter started',
                                  'orange': 'data-cache maintenance finished',
                                  'yellow': 'instruction-cache maintenance finished',
                                  'cyan': 'MMU disable and ISB completed',
                                  'white': 'TLB maintenance finished; next instruction branches to kernel'},
                        'boot_args_and_entry_registers_preserved': True})
    if args.lapis_bands:
        handoff['bands'].update(blue='ExitBootServices call', purple='ExitBootServices success', red='ExitBootServices error')
    elif args.lzma:
        handoff['bands'] = {}
    report['handoff_stages'] = handoff
    (output / 'firmware-result.json').write_text(json.dumps(report, indent=2) + '\n')
    shutil.copy2(fd, output / 'SILICIUM_UEFI.fd')
    command(['git', '-C', str(uefi), 'submodule', 'status', '--recursive'], ROOT, output / 'uefi-submodules.log')
    for pattern in ('*.map', '*.txt', 'Guid.xref'):
        for path in fd.parent.glob(pattern):
            shutil.copy2(path, output / path.name)
    print(json.dumps({key: report[key] for key in ('stage', 'bytes', 'sha256', 'hardware_boot_verified')}, indent=2))
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a') as stream:
            chain = f'\nUFS chain enabled: {len(ufs_modules)} stock Qualcomm modules verified.' if args.ufs else ''
            stream.write(f'### TB520FU UEFI\n\nFD SHA-256: `{report["sha256"]}`\n\n{len(REQUIRED)} required modules verified in nested FFS volumes.{chain}\n\nHardware boot is not yet qualified.\n')


if __name__ == '__main__':
    main()
