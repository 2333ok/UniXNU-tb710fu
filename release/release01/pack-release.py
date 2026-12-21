#!/usr/bin/env python3
"""Pack RELEASE01 payload.fat, temporary fastboot boot image, and persistent boot.img / vendor_boot.img.

Zero dependency on historical earlyXXX experiment directories.
"""
from pathlib import Path
import gzip
import hashlib
import json
import lzma
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / ".work"
UEFI = WORK / "uefi-sheng"
BACKUP = ROOT.parents[1] / "device-dump/boot-chain"
RESOLVED = Path((WORK / "resolved-work.txt").read_text().strip())

sys.path.insert(0, str(ROOT / "tools/verify/tb520fu"))
sys.path.insert(0, str(WORK / "UniXNU/scripts"))
from unixnu.bootimg import compile_shim, verify

FD_BASE = 0xA7100000
FD_SIZE = 0x300000
FAT_SIZE = 80 << 20
PAGE = 4096

BOOT_PROPS = [
    ("com.android.build.boot.os_version", "17"),
    ("com.android.build.boot.fingerprint",
     "Lenovo/custom_TB520FU/TB520FU:17/CP2A.260605.016/eng.wndudd:userdebug/test-keys"),
    ("com.android.build.boot.security_patch", "2026-08-05"),
]
BOOT_ROLLBACK_INDEX = "1793491200"
VBOOT_FP_PROP = "com.android.build.vendor_boot.fingerprint"
VBOOT_FP_VAL = "Lenovo/custom_TB520FU/TB520FU:17/CP2A.260605.016/eng.wndudd:userdebug/test-keys"


def align(n: int, p: int = PAGE) -> int:
    return (n + p - 1) & ~(p - 1)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def build_vendor_boot(stock_vb: bytes, fat: bytes) -> bytes:
    assert stock_vb[:8] == b"VNDRBOOT", "stock vendor_boot magic mismatch"
    hdr_ver, page_size, _k_addr, _r_addr, old_rd_sz = struct.unpack_from("<5I", stock_vb, 8)
    assert hdr_ver == 4 and page_size == PAGE
    _hdr_size, dtb_size, _dtb_addr = struct.unpack_from("<IIQ", stock_vb, 2096)
    vrt_sz, vrt_num, vrt_esz, bc_sz = struct.unpack_from("<4I", stock_vb, 2112)
    assert vrt_num == 1 and vrt_esz == 108 and vrt_sz == 108

    old_off_rd = PAGE
    old_off_dtb = old_off_rd + align(old_rd_sz)
    old_off_vrt = old_off_dtb + align(dtb_size)
    old_off_bc = old_off_vrt + align(vrt_sz)

    hdr = bytearray(stock_vb[:PAGE])
    dtb = stock_vb[old_off_dtb:old_off_dtb + dtb_size]
    vrt = bytearray(stock_vb[old_off_vrt:old_off_vrt + vrt_sz])
    bc = stock_vb[old_off_bc:old_off_bc + bc_sz]

    struct.pack_into("<I", hdr, 24, len(fat))
    struct.pack_into("<I", vrt, 0, len(fat))
    struct.pack_into("<I", vrt, 4, 0)

    out = bytearray()
    out += hdr
    out += fat
    out += bytes(align(len(fat)) - len(fat))
    out += dtb
    out += bytes(align(len(dtb)) - len(dtb))
    out += vrt
    out += bytes(align(len(vrt)) - len(vrt))
    out += bc
    out += bytes(align(len(bc)) - len(bc))
    assert len(out) <= 0x6000000, f"vendor_boot too large: {len(out)}"
    return bytes(out)


def build_persistent_boot(stock_boot: bytes, fd: bytes, tree: bytes, out_path: Path):
    """Build persistent boot.img (preserving stock boot_b 4K header + AVB hash footer)."""
    assert stock_boot[:8] == b"ANDROID!"
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        elf = tmp / "BootShim.elf"
        bin_path = tmp / "BootShim.bin"
        run([
            "clang", "--target=aarch64-linux-gnu", "-c",
            str(UEFI / "BootShim/BootShim.S"), "-o", str(elf),
            "-DREQUIRES_KERNEL_HEADER=1",
            f"-DFD_BASE={hex(FD_BASE)}",
            f"-DFD_SIZE={hex(FD_SIZE)}",
        ])
        run(["llvm-objcopy", "-O", "binary", str(elf), str(bin_path)])
        shim = bin_path.read_bytes()
        assert len(shim) > 64 and shim[56:60] == b"ARM\x64"
        combined = shim + fd
        assert struct.unpack_from("<Q", combined, 16)[0] == len(combined)

        kernel_gz = gzip.compress(combined, mtime=0) + tree
        hdr = bytearray(stock_boot[:PAGE])
        # Android boot v4 header: kernel_size at +8, ramdisk_size at +12, signature_size at +44
        struct.pack_into("<I", hdr, 8, len(kernel_gz))
        struct.pack_into("<I", hdr, 12, 0)
        struct.pack_into("<I", hdr, 44, 0)

        body = bytearray()
        body += hdr
        body += kernel_gz
        body += bytes(align(len(kernel_gz)) - len(kernel_gz))
        out_path.write_bytes(body)

        avb_cmd = [
            "avbtool", "add_hash_footer",
            "--image", str(out_path),
            "--partition_name", "boot",
            "--partition_size", str(len(stock_boot)),
            "--algorithm", "NONE",
            "--rollback_index", BOOT_ROLLBACK_INDEX,
        ]
        for k, v in BOOT_PROPS:
            avb_cmd += ["--prop", f"{k}:{v}"]
        run(avb_cmd)
        run(["avbtool", "verify_image", "--image", str(out_path)])
        assert out_path.stat().st_size == len(stock_boot)
        return len(shim), len(body)


def build_temp_image(fd: bytes, fat: bytes, tree: bytes, out_path: Path):
    """Build temporary fastboot boot image (BootShim with FAT copy to 0xB9000000 + UEFI + FAT)."""
    source = (UEFI / "BootShim/BootShim.S").read_text()
    copy = (ROOT / "tools/verify/tb520fu/shim-fat.S.inc").read_text()
    copy = copy[:copy.index("  ldr   x11, =0xb7025000")] + """  ldr   x11, =0xb2b45000
  cmp   x0, x11
  b.eq  _LapisLayout
  ldr   x11, =0xb7025000
  cmp   x0, x11
  b.ne  _FirmwareOnly
_LapisLayout:
  ldr   x11, =0xa8000000
  cmp   x1, x11
  b.lo  _FirmwareOnly
  ldr   x11, =FD_SIZE
  add   x11, x1, x11
  cmp   x11, x0
  b.hi  _FirmwareOnly
""" + copy[copy.index("  add   x4, x1"):]
    source = source.replace("=FD_SIZE", "=0x300000").replace("_Start:\n", "_Start:\n" + copy)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        (tmp / "BootShim").mkdir()
        (tmp / "BootShim/BootShim.S").write_text(source)
        shim = compile_shim(tmp, FD_BASE, len(fd) + len(fat), True, tmp)
        combined = shim + fd + fat
        (tmp / "kernel").write_bytes(gzip.compress(combined, mtime=0) + tree)
        empty = tmp / "empty"
        empty.write_bytes(b"")
        run([
            sys.executable, str(UEFI / "Resources/Scripts/mkbootimg.py"),
            "--kernel", str(tmp / "kernel"),
            "--ramdisk", str(empty),
            "--header_version", "4",
            "--pagesize", "4096",
            "-o", str(out_path),
        ])
        res = verify(out_path, combined, tree, empty, dict(header_version=4, pagesize=4096))
        assert res["ramdisk_bytes"] == 0
        res.update(
            image_sha256=sha256(out_path.read_bytes()),
            image_bytes=out_path.stat().st_size,
            fd_sha256=sha256(fd),
            fat_sha256=sha256(fat),
            fat_crc32=hex(zlib.crc32(fat)),
            shim_bytes=len(shim),
        )
        return res


def main():
    os.chdir(HERE)
    panic_hold = "panic-hold.patch" in (ROOT / "patches/xnu/core/series").read_text().splitlines()
    kernel_path = RESOLVED / "kernel/kernel.macho"
    assert kernel_path.is_file(), f"missing {kernel_path}"

    # 1. Verify arm64e Block ABI
    block_out = subprocess.check_output([sys.executable, str(HERE / "check-block.py")], text=True)
    (HERE / "block.log").write_text(block_out)
    print("PASS: arm64e Block ABI check (autda + pacda)")

    # 2. Compress kernel.macho with LZMA_ALONE
    raw_kernel = kernel_path.read_bytes()
    comp = lzma.compress(raw_kernel, format=lzma.FORMAT_ALONE, preset=8)
    comp = comp[:5] + len(raw_kernel).to_bytes(8, "little") + comp[13:]
    assert lzma.decompress(comp) == raw_kernel
    (HERE / "kernel.lzma").write_bytes(comp)
    print(f"PASS: kernel.lzma ({len(raw_kernel):,} -> {len(comp):,} bytes)")

    # 3. Build payload.fat from base-payload.fat
    toml_text = (HERE / "unixnu.toml").read_text()
    config = tomllib.loads(toml_text)
    args = next(entry["args"] for entry in config["entry"] if entry["id"] == config["boot"]["default"])
    assert len(args.encode()) < 1020, "DarwinBoot argument budget exceeded"
    for required in ("data-persist=2", "gpu-metal=1", "gpu-addon=1", "gpu-bundle-system=1"):
        key = required.split("=")[0] + "="
        assert [arg for arg in args.split() if arg.startswith(key)] == [required], required
    assert "data-reset" not in toml_text, "FORBIDDEN data-reset in unixnu.toml"
    assert "tb710fu-gop-frame" not in toml_text, "FORBIDDEN tb710fu-gop-frame in unixnu.toml"

    fat_path = HERE / "payload.fat"
    shutil.copyfile(HERE / "base-payload.fat", fat_path)
    run(["mcopy", "-oi", str(fat_path), str(HERE / "kernel.lzma"), "::/EFI/UniXNU/Payloads/kernel.macho"])
    run(["mcopy", "-oi", str(fat_path), str(HERE / "unixnu.toml"), "::/EFI/UniXNU/unixnu.toml"])
    run(["mcopy", "-oi", str(fat_path), str(HERE / "lapis_8g9.adt"), "::/EFI/UniXNU/Payloads/kernel.macho.adt"])
    run(["mcopy", "-oi", str(fat_path), str(HERE / "power-wifi.addon"), "::/EFI/UniXNU/Payloads/kernel.macho.gpuaddon"])
    run(["mcopy", "-oi", str(fat_path), str(HERE / "tc-audio.bin"), "::/EFI/UniXNU/Payloads/kernel.macho.trustcache"])

    # Verify FAT contents byte-for-byte
    for fat_file, ref_file in [
        ("::/EFI/UniXNU/Payloads/kernel.macho", HERE / "kernel.lzma"),
        ("::/EFI/UniXNU/unixnu.toml", HERE / "unixnu.toml"),
        ("::/EFI/UniXNU/Payloads/kernel.macho.adt", HERE / "lapis_8g9.adt"),
        ("::/EFI/UniXNU/Payloads/kernel.macho.gpuaddon", HERE / "power-wifi.addon"),
        ("::/EFI/UniXNU/Payloads/kernel.macho.trustcache", HERE / "tc-audio.bin"),
        ("::/EFI/UniXNU/Payloads/data.dbr", HERE / "data192.dbr"),
    ]:
        got = subprocess.check_output(["mtype", "-i", str(fat_path), fat_file])
        assert got == ref_file.read_bytes(), f"mismatch on {fat_file}"

    run([sys.executable, str(HERE / "fix_crc.py")])
    run(["fsck.fat", "-n", str(fat_path)])
    fat = fat_path.read_bytes()
    assert len(fat) == FAT_SIZE
    print(f"PASS: payload.fat verified (CRC32={hex(zlib.crc32(fat))})")

    # 4. Build temporary fastboot boot image
    fd = (HERE / "SILICIUM_UEFI.fd").read_bytes()
    assert len(fd) == FD_SIZE
    tree = (BACKUP / "pineapplep-v2.dtb").read_bytes()
    temp_img = HERE / ("tb520fu-xnu-panic-hold.img" if panic_hold else "tb520fu-xnu-release01.img")
    res = build_temp_image(fd, fat, tree, temp_img)
    (HERE / "boot.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"PASS: temporary image {temp_img.name} ({res['image_bytes']:,} bytes)")

    if not panic_hold:
        # 5. Build persistent boot.img and vendor_boot.img with AVB hash footers
        stock_boot = (BACKUP / "boot_b.img").read_bytes()
        stock_vb = (BACKUP / "vendor_boot_b.img").read_bytes()
        boot_img = HERE / "boot.img"
        vb_img = HERE / "vendor_boot.img"

        p_shim_len, p_boot_body_len = build_persistent_boot(stock_boot, fd, tree, boot_img)
        vb_body = build_vendor_boot(stock_vb, fat)
        vb_img.write_bytes(vb_body)
        run([
            "avbtool", "add_hash_footer",
            "--image", str(vb_img),
            "--partition_name", "vendor_boot",
            "--partition_size", str(len(stock_vb)),
            "--algorithm", "NONE",
            "--prop", f"{VBOOT_FP_PROP}:{VBOOT_FP_VAL}",
        ])
        run(["avbtool", "verify_image", "--image", str(vb_img)])
        assert vb_img.stat().st_size == len(stock_vb)
        print(f"PASS: persistent boot.img ({p_boot_body_len:,} B payload, AVB verified) & vendor_boot.img ({len(vb_body):,} B payload, AVB verified)")

    # 6. Run 7 Unicorn BootShim simulations on temporary image + 3 on persistent boot.img
    sim_py = str(WORK / "lapis/sim/bin/python")
    sim_code = f"""
import struct, zlib, json
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_PROT_READ, UC_PROT_EXEC
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_X0

here = Path({str(HERE)!r})
fd = (here / "SILICIUM_UEFI.fd").read_bytes()
fat = (here / "payload.fat").read_bytes()
img = (here / {temp_img.name!r}).read_bytes()
data = zlib.decompress(img[4096:], 31)
assert struct.unpack_from("<Q", data, 16)[0] == len(data)

def sim_temp(base, fdt, copy):
    vm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    vm.mem_map(base, (len(data) + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    vm.mem_write(base, data)
    vm.mem_map(0xa7100000, len(fd))
    start = max(fdt, base + ((len(data) + 4095) & ~4095))
    if start < 0xb8000000:
        vm.mem_map(start, 0xb8000000 - start, UC_PROT_READ)
    if copy:
        vm.mem_map(0xb9000000, len(fat))
    vm.reg_write(UC_ARM64_REG_X0, fdt)
    vm.emu_start(base, 0xa7100000, timeout=20000000)
    assert vm.reg_read(UC_ARM64_REG_PC) == 0xa7100000
    assert vm.reg_read(UC_ARM64_REG_X0) == fdt
    assert bytes(vm.mem_read(0xa7100000, len(fd))) == fd
    if copy:
        assert bytes(vm.mem_read(0xb9000000, len(fat))) == fat
    print("TEMP SIM PASS", hex(base), hex(fdt), "FAT copy", copy)

for fdt in (0xb2b45000, 0xb7025000):
    sim_temp(0xa8000000, fdt, True)
    sim_temp(0xa8010000, fdt, True)
    sim_temp(0xb2000000, fdt, False)
sim_temp(0xa8000000, 0xb9000000, False)

"""
    if not panic_hold:
        sim_code += """
# Persistent boot.img simulation
bimg = (here / "boot.img").read_bytes()
ksz = struct.unpack_from("<I", bimg, 8)[0]
inf = zlib.decompressobj(16 + zlib.MAX_WBITS)
pcomb = inf.decompress(bimg[4096:4096 + ksz]) + inf.flush()
for base in (0xa8000000, 0xa8010000, 0xb2000000):
    vm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    vm.mem_map(base, (len(pcomb) + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    vm.mem_write(base, pcomb)
    vm.mem_map(0xa7100000, len(fd))
    vm.reg_write(UC_ARM64_REG_X0, 0xb7025000)
    vm.emu_start(base, 0xa7100000, timeout=10000000)
    assert vm.reg_read(UC_ARM64_REG_PC) == 0xa7100000
    assert vm.reg_read(UC_ARM64_REG_X0) == 0xb7025000
    assert bytes(vm.mem_read(0xa7100000, len(fd))) == fd
    print("PERSISTENT SIM PASS", hex(base))
"""
    run([sim_py, "-c", sim_code])
    print("ALL 7 TEMP BOOTSHIM SIMULATIONS PASSED!" if panic_hold else "ALL 10 BOOTSHIM SIMULATIONS PASSED!")


if __name__ == "__main__":
    main()
