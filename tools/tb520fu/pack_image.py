#!/usr/bin/env python3
"""TB520FU (lapis, SM8650-AB) boot image packer and read-only verifier.

Pure Python 3 standard library. Encapsulates the hard invariants of the TB520FU
boot image (see docs/tb520fu/BOOT_ARGS_AND_PACKING.md):

  1. ``payload.fat`` is exactly 83,886,080 bytes (``FAT_SIZE``)
  2. FAT1 == FAT2 (both FAT copies are byte-identical)
  3. ``KERNEL~1MAC`` is raw LZMA1 whose 8-byte uncompressed length matches the
     bytes actually produced, and the BootShim record at offset 16 of the
     decompressed payload equals the full decompressed length
  4. ``zlib.crc32(payload.fat) == 0x7B2560CB`` through an exact GF(2) CRC32
     compensation word written into the first free cluster
  5. the Android boot image is rebuilt on 4 KiB page alignment
  6. every write is followed by an independent full read-back verification

Usage examples (placeholders only):

  python tools/tb520fu/pack_image.py --verify-only --src <path-to-img>
  python tools/tb520fu/pack_image.py --src <base.img> --dst <out.img> \\
      --kernel-zip <tb710fu-prelink.zip> --append-arg debug=0x14e

The verifier never writes anything. The packer refuses to overwrite its
source, refuses ``data-reset=1``/``data-reset=2``, requires ``tb710fu-cam=0``
unless ``--allow-cam`` is given, and requires UTF-8 boot-args below 1020 bytes.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import lzma
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path
from typing import Iterable, Sequence

FAT_SIZE = 83_886_080
TARGET_CRC = 0x7B2560CB
PAGE = 4096
SHIM_SIZE = 320
UEFI_FD_SIZE = 3_145_728
BOOT_ARGS_LIMIT = 1020  # strict "<", UTF-8 bytes
REQUIRED_ARG = "tb710fu-cam=0"
FORBIDDEN_ARG_RE = re.compile(r"^data-reset=[12]$")
TOML_NAME = b"UNIXNU~1TOM"
KERNEL_NAME = b"KERNEL~1MAC"
KERNEL_MEMBER = "kernel/kernel.macho"
ARGS_RE = re.compile(r'^args = "([^"]*)"$', re.M)
LZMA_FILTERS = [{"id": lzma.FILTER_LZMA1, "lc": 3, "lp": 0, "pb": 2}]

# UEFI FD memory-map invariants (RAM_High entry 33 of every RSRV0 table).
MEMMAP_ENTRY_SZ = 0x48
IDX_RAM_HIGH = 33
RAM_HIGH_ADDR = 0x8C0000000
RAM_HIGH_LEN = 0x22F800000
FD_FFS_POS = 0xF000
FD_SEC_HDR = 0xF018
FD_LZMA_BLOB = 0xF030
LZMA_GUID = bytes.fromhex("98584eee143959429d6edc7bd79403cf")


class ImageError(Exception):
    """Raised for any invariant violation; main() maps it to a non-zero exit."""


def u16(buf, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def u32(buf, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off: int) -> int:
    return struct.unpack_from("<Q", buf, off)[0]


def align_up(n: int, page: int = PAGE) -> int:
    return (n + page - 1) // page * page


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def crc32(buf) -> int:
    return zlib.crc32(buf) & 0xFFFFFFFF


# --- GF(2) CRC32 compensation -------------------------------------------------

def gf2_mat_vec(mat: Sequence[int], vec: int) -> int:
    res = 0
    i = 0
    while vec:
        if vec & 1:
            res ^= mat[i]
        vec >>= 1
        i += 1
    return res


def gf2_mat_sq(mat: Sequence[int]) -> list[int]:
    return [gf2_mat_vec(mat, col) for col in mat]


def crc32_shift_zeros(crc_diff: int, zero_bytes: int) -> int:
    """Propagate a raw CRC32 difference through ``zero_bytes`` zero bytes."""
    odd = [0] * 32
    odd[0] = 0xEDB88320
    row = 1
    for i in range(1, 32):
        odd[i] = row
        row <<= 1
    even = gf2_mat_sq(odd)
    odd = gf2_mat_sq(even)
    n = zero_bytes
    while n > 0:
        even = gf2_mat_sq(odd)
        if n & 1:
            crc_diff = gf2_mat_vec(even, crc_diff)
        n >>= 1
        if n == 0:
            break
        odd = gf2_mat_sq(even)
        if n & 1:
            crc_diff = gf2_mat_vec(odd, crc_diff)
        n >>= 1
    return crc_diff


def solve_gf2_32(cols: Sequence[int], target: int) -> int:
    """Solve cols * mask == target over GF(2); returns the 32-bit mask."""
    rows = [0] * 32
    for b in range(32):
        col = cols[b]
        for r in range(32):
            if (col >> r) & 1:
                rows[r] |= 1 << b
    for r in range(32):
        if (target >> r) & 1:
            rows[r] |= 1 << 32
    for col in range(32):
        pivot = None
        for r in range(col, 32):
            if (rows[r] >> col) & 1:
                pivot = r
                break
        if pivot is None:
            raise ImageError(f"Singular GF(2) matrix at column {col}")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(32):
            if r != col and (rows[r] >> col) & 1:
                rows[r] ^= rows[col]
    mask = 0
    for r in range(32):
        if (rows[r] >> 32) & 1:
            mask |= 1 << r
    return mask


def compensation_mask(cur_crc: int, target_crc: int, tail_zeros: int) -> int:
    diff = cur_crc ^ target_crc
    cols = []
    for bit in range(32):
        delta = (1 << bit).to_bytes(4, "little")
        c0 = crc32(b"\0\0\0\0") ^ crc32(delta)
        cols.append(crc32_shift_zeros(c0, tail_zeros))
    return solve_gf2_32(cols, diff)


# --- FAT32 --------------------------------------------------------------------

class Fat32:
    """Minimal in-memory FAT32 reader/writer for the payload volume."""

    def __init__(self, buf: bytearray):
        self.buf = buf
        if len(buf) < 512 or buf[510:512] != b"\x55\xaa":
            raise ImageError("not a FAT boot sector (missing 0x55AA)")
        self.bps, self.spc, self.res, self.fats = struct.unpack_from("<HBHB", buf, 11)
        self.spf = u32(buf, 36)
        self.tot_sec = u32(buf, 32)
        self.root_cluster = u32(buf, 44)
        if not (self.bps and self.spc and self.spf and self.fats >= 1 and self.tot_sec):
            raise ImageError("invalid FAT32 BPB")
        self.csz = self.bps * self.spc
        self.fat_starts = [self.res * self.bps + i * self.spf * self.bps for i in range(self.fats)]
        self.data_start = (self.res + self.fats * self.spf) * self.bps
        self.tot_cl = (self.tot_sec - (self.res + self.fats * self.spf)) // self.spc
        if self.data_start + self.tot_cl * self.csz > len(buf):
            raise ImageError("FAT32 geometry exceeds buffer")

    def get_fat(self, cl: int) -> int:
        return u32(self.buf, self.fat_starts[0] + cl * 4) & 0x0FFFFFFF

    def set_fat(self, cl: int, val: int) -> None:
        for fs in self.fat_starts:
            cur = u32(self.buf, fs + cl * 4)
            struct.pack_into("<I", self.buf, fs + cl * 4, (cur & 0xF0000000) | (val & 0x0FFFFFFF))

    def cl_off(self, cl: int) -> int:
        return self.data_start + (cl - 2) * self.csz

    def get_chain(self, first_cl: int) -> list[int]:
        chain = []
        cl = first_cl
        seen = set()
        while 2 <= cl < 0x0FFFFFF8:
            if cl in seen:
                raise ImageError(f"FAT chain loop at cluster {cl}")
            seen.add(cl)
            chain.append(cl)
            cl = self.get_fat(cl)
        return chain

    def free_clusters(self) -> list[int]:
        return [c for c in range(2, self.tot_cl + 2) if self.get_fat(c) == 0]

    def find_de(self, short_name: bytes) -> int:
        p = self.buf.find(short_name)
        if p == -1 or self.buf.count(short_name) != 1:
            raise ImageError(f"directory entry for {short_name!r} missing or ambiguous")
        return p

    def list_root(self) -> list[bytes]:
        names = []
        for cl in self.get_chain(self.root_cluster):
            base = self.cl_off(cl)
            for off in range(base, base + self.csz, 32):
                ent = self.buf[off:off + 32]
                first = ent[0]
                if first == 0x00:
                    return names
                if first == 0xE5 or ent[11] == 0x0F:
                    continue
                names.append(bytes(ent[:11]))
        return names

    def read_file(self, short_name: bytes) -> bytes:
        de = self.find_de(short_name)
        hi = u16(self.buf, de + 20)
        lo = u16(self.buf, de + 26)
        sz = u32(self.buf, de + 28)
        chain = self.get_chain((hi << 16) | lo)
        out = bytearray()
        rem = sz
        for cl in chain:
            take = min(rem, self.csz)
            o = self.cl_off(cl)
            out += self.buf[o:o + take]
            rem -= take
        if len(out) != sz:
            raise ImageError(f"short read for {short_name!r}: {len(out)} != {sz}")
        return bytes(out)

    def write_file(self, short_name: bytes, data: bytes) -> None:
        de = self.find_de(short_name)
        hi = u16(self.buf, de + 20)
        lo = u16(self.buf, de + 26)
        old_chain = self.get_chain((hi << 16) | lo)
        need = (len(data) + self.csz - 1) // self.csz
        if need < 1:
            raise ImageError("refusing to write an empty file")
        if need <= len(old_chain):
            chain = old_chain[:need]
            for cl in old_chain[need:]:
                self.set_fat(cl, 0)
        else:
            chain = list(old_chain)
            extra = need - len(old_chain)
            free_cls = self.free_clusters()
            if len(free_cls) < extra + 4:
                raise ImageError(f"not enough free FAT clusters: need {extra}, have {len(free_cls)}")
            chain.extend(free_cls[4:4 + extra])
        for i, cl in enumerate(chain):
            nxt = chain[i + 1] if i + 1 < len(chain) else 0x0FFFFFFF
            self.set_fat(cl, nxt)
        for i, cl in enumerate(chain):
            o = self.cl_off(cl)
            chunk = data[i * self.csz:(i + 1) * self.csz]
            self.buf[o:o + len(chunk)] = chunk
            if len(chunk) < self.csz:
                self.buf[o + len(chunk):o + self.csz] = bytes(self.csz - len(chunk))
        first = chain[0]
        struct.pack_into("<H", self.buf, de + 20, (first >> 16) & 0xFFFF)
        struct.pack_into("<H", self.buf, de + 26, first & 0xFFFF)
        struct.pack_into("<I", self.buf, de + 28, len(data))
        if self.buf[512:516] == b"RRaA" and self.buf[512 + 484:512 + 488] == b"rrAa":
            free_now = sum(1 for c in range(2, self.tot_cl + 2) if self.get_fat(c) == 0)
            struct.pack_into("<I", self.buf, 512 + 488, free_now)

    def fat_copies_identical(self) -> bool:
        first = bytes(self.buf[self.fat_starts[0]:self.fat_starts[0] + self.spf * self.bps])
        return all(
            bytes(self.buf[s:s + self.spf * self.bps]) == first for s in self.fat_starts[1:]
        )


def compensate_crc(fat_buf: bytearray, fs: Fat32, target: int = TARGET_CRC) -> int:
    """Write the GF(2) fix-up word into the first free cluster; return its offset."""
    free = fs.free_clusters()
    if len(free) < 16:
        raise ImageError(f"need >= 16 free clusters for CRC compensation, have {len(free)}")
    pos = fs.cl_off(free[0])
    tail_zeros = len(fat_buf) - (pos + 4)
    mask = compensation_mask(crc32(fat_buf), target, tail_zeros)
    orig = u32(fat_buf, pos)
    struct.pack_into("<I", fat_buf, pos, orig ^ mask)
    final = crc32(fat_buf)
    if final != target:
        raise ImageError(f"CRC compensation failed: 0x{final:08X} != 0x{target:08X}")
    return pos


# --- Boot-args ----------------------------------------------------------------

def validate_boot_args(args: str, allow_cam: bool = False) -> int:
    """Enforce the runtime hard constraints; return the UTF-8 byte length."""
    tokens = args.split()
    for tok in tokens:
        if FORBIDDEN_ARG_RE.match(tok):
            raise ImageError(f"forbidden boot-arg {tok!r}: it wipes the persistent Data volume on every boot")
    if not allow_cam and REQUIRED_ARG not in tokens:
        raise ImageError(f"boot-args must keep {REQUIRED_ARG!r} (use --allow-cam to override)")
    n = len(args.encode("utf-8"))
    if n >= BOOT_ARGS_LIMIT:
        raise ImageError(f"boot-args exceed budget: {n} bytes (limit < {BOOT_ARGS_LIMIT})")
    return n


def edit_boot_args(args: str, append: Iterable[str], remove: Iterable[str], allow_cam: bool = False) -> str:
    tokens = args.split()
    for tok in remove:
        if tok == REQUIRED_ARG and not allow_cam:
            raise ImageError(f"refusing to remove {REQUIRED_ARG!r} without --allow-cam")
        tokens = [t for t in tokens if t != tok]
    for tok in append:
        if tok and tok not in tokens:
            tokens.append(tok)
    new = " ".join(tokens)
    validate_boot_args(new, allow_cam)
    return new


def read_boot_args(fs: Fat32) -> str:
    text = fs.read_file(TOML_NAME).decode("utf-8")
    m = ARGS_RE.search(text)
    if m is None:
        raise ImageError(f"no args = \"...\" line in {TOML_NAME!r}")
    return m.group(1)


def write_boot_args(fs: Fat32, args: str) -> None:
    text = fs.read_file(TOML_NAME).decode("utf-8")
    if len(ARGS_RE.findall(text)) != 1:
        raise ImageError("args line missing or ambiguous")
    new_text = ARGS_RE.sub(lambda _m: f'args = "{args}"', text)
    fs.write_file(TOML_NAME, new_text.encode("utf-8"))


# --- LZMA1 kernel container ---------------------------------------------------

def lzma1_compress(kernel: bytes) -> bytes:
    raw = lzma.compress(kernel, format=lzma.FORMAT_ALONE, preset=6)
    return raw[:5] + len(kernel).to_bytes(8, "little") + raw[13:]


def lzma1_decompress(blob: bytes) -> bytes:
    if len(blob) < 13 or blob[0] != 0x5D:
        raise ImageError("KERNEL~1MAC is not an LZMA1 alone-format blob")
    dict_size = u32(blob, 1)
    ulen = u64(blob, 5)
    dec = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[dict(LZMA_FILTERS[0], dict_size=dict_size)])
    try:
        out = dec.decompress(blob[13:], max_length=ulen)
    except lzma.LZMAError as exc:
        raise ImageError(f"LZMA decompression failed: {exc}") from exc
    if len(out) != ulen or not dec.eof or dec.unused_data:
        raise ImageError(f"KERNEL~1MAC length mismatch: got {len(out)}, header says {ulen}")
    return out


def check_kernel(kernel: bytes, markers: Sequence[str], hashes: Sequence[str]) -> None:
    for marker in markers:
        if marker.encode("utf-8") not in kernel:
            raise ImageError(f"kernel marker missing: {marker!r}")
    for hex_digest in hashes:
        try:
            needle = bytes.fromhex(hex_digest)
        except ValueError as exc:
            raise ImageError(f"bad --check-sha256-hex value: {hex_digest!r}") from exc
        if needle not in kernel:
            raise ImageError(f"embedded firmware hash missing from kernel: {hex_digest}")


# --- UEFI FD ------------------------------------------------------------------

def _check_memmap_table(buf, off: int, label: str) -> None:
    o33 = off + IDX_RAM_HIGH * MEMMAP_ENTRY_SZ
    if bytes(buf[o33:o33 + 9]) != b"RAM_High\x00":
        raise ImageError(f"{label}: missing RAM_High entry")
    if struct.unpack_from("<QQ", buf, o33 + 32) != (RAM_HIGH_ADDR, RAM_HIGH_LEN):
        raise ImageError(f"{label}: unexpected RAM_High range")


def verify_uefi_fd(fd: bytes) -> None:
    """Validate the 3 MiB FD: FVH, FFS header checksum, padding, LZMA DXE and 4 RAM_High tables."""
    if len(fd) != UEFI_FD_SIZE or fd[40:44] != b"_FVH":
        raise ImageError("UEFI FD: wrong size or missing _FVH signature")
    if fd.count(b"RSRV0\x00") != 1 or fd.find(b"RSRV0\x00") != 0xBC20:
        raise ImageError("UEFI FD: SEC memory-map table missing")
    _check_memmap_table(fd, 0xBC20, "SEC")
    ffs_pos = FD_FFS_POS
    hdr_sum = (sum(fd[ffs_pos:ffs_pos + 17]) + sum(fd[ffs_pos + 18:ffs_pos + 23])) & 0xFF
    if hdr_sum != 0:
        raise ImageError("UEFI FD: FFS header checksum is non-zero")
    if fd[ffs_pos + 17] != 0xAA or fd[ffs_pos + 19] != 0x00:
        raise ImageError("UEFI FD: FFS header state/attributes unexpected")
    ffs_sz = fd[ffs_pos + 20] | (fd[ffs_pos + 21] << 8) | (fd[ffs_pos + 22] << 16)
    sec_sz = fd[FD_SEC_HDR] | (fd[FD_SEC_HDR + 1] << 8) | (fd[FD_SEC_HDR + 2] << 16)
    if ffs_sz != sec_sz + 24:
        raise ImageError("UEFI FD: FFS/section size mismatch")
    if fd[FD_SEC_HDR + 4:FD_SEC_HDR + 20] != LZMA_GUID:
        raise ImageError("UEFI FD: LZMA GUID section not found")
    if any(b != 0xFF for b in fd[ffs_pos + ffs_sz:]):
        raise ImageError("UEFI FD: trailing region is not erased to 0xFF")
    blob = fd[FD_LZMA_BLOB:FD_SEC_HDR + sec_sz]
    if len(blob) < 13 or blob[0] != 0x5D:
        raise ImageError("UEFI FD: DXE blob is not LZMA1 alone-format")
    dxe = lzma1_decompress(blob)
    pos, cnt = 0, 0
    while True:
        i = dxe.find(b"RSRV0\x00", pos)
        if i < 0:
            break
        _check_memmap_table(dxe, i, f"DXE[{cnt}]")
        cnt += 1
        pos = i + 1
    if cnt != 3:
        raise ImageError(f"UEFI FD: expected 3 DXE memory-map tables, found {cnt}")


# --- Android boot image -------------------------------------------------------

class BootImage:
    """Parsed Android boot image v4 (or v2) header with zero ramdisk."""

    def __init__(self, data: bytes):
        if len(data) < PAGE or data[:8] != b"ANDROID!":
            raise ImageError("not an Android boot image (missing ANDROID! magic)")
        self.data = data
        self.hdr = bytearray(data[:PAGE])
        self.version = u32(self.hdr, 40)
        if self.version == 4:
            self.ksize, rsize = struct.unpack_from("<II", self.hdr, 8)
            self.sig_sz = u32(self.hdr, 1580)
            page = PAGE
        elif self.version == 2:
            self.ksize = u32(self.hdr, 8)
            rsize = u32(self.hdr, 16)
            page = u32(self.hdr, 36)
            self.sig_sz = 0
            if u32(self.hdr, 24) != 0:
                raise ImageError("boot image has a second-stage loader; unsupported")
        else:
            raise ImageError(f"unsupported boot image header version {self.version}")
        if rsize != 0:
            raise ImageError("boot image carries a ramdisk; expected none")
        if page != PAGE:
            raise ImageError(f"boot image page size {page} is not {PAGE}")
        end = PAGE + align_up(self.ksize)
        if end + self.sig_sz != len(data):
            raise ImageError("boot image size does not match header (kernel padding / signature)")
        if len(data) % PAGE:
            raise ImageError("boot image is not 4 KiB aligned")
        self.blob = data[PAGE:PAGE + self.ksize]
        self.trailing = data[end:]

    def repack(self, blob: bytes) -> bytes:
        struct.pack_into("<I", self.hdr, 8, len(blob))
        kpad = align_up(len(blob))
        out = bytes(self.hdr) + blob + bytes(kpad - len(blob)) + self.trailing
        if len(out) % PAGE or len(out) != PAGE + kpad + self.sig_sz:
            raise ImageError("repacked image is not 4 KiB aligned")
        return out


def decompress_payload(blob: bytes) -> tuple[bytearray, bytes]:
    dobj = zlib.decompressobj(31)
    try:
        decomp = bytearray(dobj.decompress(blob) + dobj.flush())
    except zlib.error as exc:
        raise ImageError(f"gzip payload is corrupt: {exc}") from exc
    dtb = dobj.unused_data
    if dtb[:4] != b"\xd0\x0d\xfe\xed":
        raise ImageError("appended DTB magic missing")
    if u64(decomp, 16) != len(decomp):
        raise ImageError(f"BootShim decompressed length {u64(decomp, 16)} != {len(decomp)}")
    return decomp, dtb


def split_payload(decomp: bytearray) -> tuple[bytes, bytes, bytearray]:
    if len(decomp) != SHIM_SIZE + UEFI_FD_SIZE + FAT_SIZE:
        raise ImageError(f"decompressed payload is {len(decomp)} B, expected {SHIM_SIZE + UEFI_FD_SIZE + FAT_SIZE}")
    return bytes(decomp[:SHIM_SIZE]), bytes(decomp[SHIM_SIZE:SHIM_SIZE + UEFI_FD_SIZE]), decomp[-FAT_SIZE:]


def compress_payload(decomp: bytearray, dtb: bytes) -> bytes:
    struct.pack_into("<Q", decomp, 16, len(decomp))
    return gzip.compress(bytes(decomp), compresslevel=6, mtime=0) + dtb


def verify_image(data: bytes, *, skip_uefi: bool = False, require_cam: bool = True,
                 markers: Sequence[str] = (), hashes: Sequence[str] = ()) -> dict:
    """Run every invariant against an image; raise ImageError on the first failure."""
    bi = BootImage(data)
    decomp, dtb = decompress_payload(bi.blob)
    shim, fd, fat_buf = split_payload(decomp)
    if not skip_uefi:
        verify_uefi_fd(fd)
    if crc32(fat_buf) != TARGET_CRC:
        raise ImageError(f"payload.fat CRC32 0x{crc32(fat_buf):08X} != 0x{TARGET_CRC:08X}")
    fs = Fat32(fat_buf)
    if not fs.fat_copies_identical():
        raise ImageError("FAT1 != FAT2")
    kernel = lzma1_decompress(fs.read_file(KERNEL_NAME))
    check_kernel(kernel, markers, hashes)
    args = read_boot_args(fs)
    args_bytes = validate_boot_args(args, allow_cam=not require_cam)
    window = None
    if fs.buf.find(b"KERNEL~1ADT") != -1:
        adt = fs.read_file(b"KERNEL~1ADT")
        off = adt.find(b"darwinboot-memory-size\x00")
        if off >= 0:
            window = u64(adt, off + 36)
    return {
        "version": bi.version,
        "image_bytes": len(data),
        "decompressed_bytes": len(decomp),
        "shim_bytes": len(shim),
        "fd_bytes": len(fd),
        "fat_bytes": len(fat_buf),
        "fat_crc32": f"0x{crc32(fat_buf):08X}",
        "free_clusters": len(fs.free_clusters()),
        "root_entries": [n.decode("ascii", "replace").rstrip() for n in fs.list_root()],
        "kernel_bytes": len(kernel),
        "kernel_sha256": sha256(kernel),
        "boot_args": args,
        "boot_args_bytes": args_bytes,
        "darwinboot_memory_size": f"0x{window:x}" if window is not None else None,
    }


def print_report(title: str, report: dict) -> None:
    print(f"[{title}] boot header v{report['version']}, image {report['image_bytes']:,} B, "
          f"decompressed {report['decompressed_bytes']:,} B (shim {report['shim_bytes']} + FD {report['fd_bytes']:,} + FAT {report['fat_bytes']:,})")
    print(f"[{title}] payload.fat CRC32 {report['fat_crc32']}, FAT1 == FAT2, {report['free_clusters']} free clusters, "
          f"darwinboot-memory-size {report['darwinboot_memory_size']}")
    print(f"[{title}] KERNEL~1MAC {report['kernel_bytes']:,} B sha256={report['kernel_sha256']}")
    print(f"[{title}] boot-args {report['boot_args_bytes']} B (< {BOOT_ARGS_LIMIT}): {report['boot_args']}")


def load_kernel(args: argparse.Namespace) -> bytes:
    if args.kernel_zip:
        with zipfile.ZipFile(args.kernel_zip) as zf:
            bad = zf.testzip()
            if bad is not None:
                raise ImageError(f"corrupt zip member: {bad}")
            return zf.read(KERNEL_MEMBER)
    return args.kernel.read_bytes()


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="pack_image.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", type=Path, required=True, help="source boot image (read-only unless --dst names it)")
    p.add_argument("--dst", type=Path, help="output image; omit for --verify-only")
    p.add_argument("--verify-only", action="store_true", help="read-only verification; never writes any file")
    p.add_argument("--kernel-zip", type=Path, help="GitHub Actions prelink artifact containing kernel/kernel.macho")
    p.add_argument("--kernel", type=Path, help="raw kernel.macho replacing KERNEL~1MAC")
    p.add_argument("--append-arg", action="append", default=[], metavar="TOK", help="boot-arg to append (repeatable)")
    p.add_argument("--remove-arg", action="append", default=[], metavar="TOK", help="boot-arg to remove (repeatable)")
    p.add_argument("--check-marker", action="append", default=[], metavar="STR", help="require byte string in kernel.macho (repeatable)")
    p.add_argument("--check-sha256-hex", action="append", default=[], metavar="HEX", help="require embedded firmware SHA-256 bytes in kernel.macho (repeatable)")
    p.add_argument("--skip-uefi-check", action="store_true", help="skip the 3 MiB UEFI FD structural check")
    p.add_argument("--allow-cam", action="store_true", help=f"permit boot-args without {REQUIRED_ARG}")
    args = p.parse_args(argv)
    if args.kernel_zip and args.kernel:
        p.error("--kernel-zip and --kernel are mutually exclusive")
    if not args.verify_only and not args.dst:
        p.error("--dst is required unless --verify-only")
    return args


def pack(args: argparse.Namespace) -> dict:
    src, dst = args.src, args.dst
    if dst.resolve() == src.resolve():
        raise ImageError("--dst must not point at --src (refusing to overwrite the source image)")
    if not args.kernel_zip and not args.kernel and not args.append_arg and not args.remove_arg:
        raise ImageError("nothing to do: pass --kernel/--kernel-zip and/or --append-arg/--remove-arg")
    new_kernel = load_kernel(args) if (args.kernel_zip or args.kernel) else None
    if new_kernel is not None:
        check_kernel(new_kernel, args.check_marker, args.check_sha256_hex)

    data = src.read_bytes()
    print(f"[pack] source {src.name}: {len(data):,} B sha256={sha256(data)}")
    bi = BootImage(data)
    decomp, dtb = decompress_payload(bi.blob)
    _, fd, fat_buf = split_payload(decomp)
    if not args.skip_uefi_check:
        verify_uefi_fd(fd)
    if crc32(fat_buf) != TARGET_CRC:
        raise ImageError(f"source payload.fat CRC32 0x{crc32(fat_buf):08X} != 0x{TARGET_CRC:08X}")
    fs = Fat32(fat_buf)
    if not fs.fat_copies_identical():
        raise ImageError("source FAT1 != FAT2")
    old_args = read_boot_args(fs)
    validate_boot_args(old_args, allow_cam=True)  # source may lack cam=0 but must never carry data-reset
    targets = {KERNEL_NAME, TOML_NAME}
    untouched = {n: sha256(fs.read_file(n)) for n in fs.list_root() if n not in targets}

    if new_kernel is not None:
        fs.write_file(KERNEL_NAME, lzma1_compress(new_kernel))
        print(f"[pack] replaced {KERNEL_NAME.decode()}: kernel {len(new_kernel):,} B sha256={sha256(new_kernel)}")
    if args.append_arg or args.remove_arg:
        new_args = edit_boot_args(old_args, args.append_arg, args.remove_arg, args.allow_cam)
        write_boot_args(fs, new_args)
        print(f"[pack] boot-args {len(old_args.encode())} -> {len(new_args.encode())} B")

    pos = compensate_crc(fat_buf, fs)
    if not fs.fat_copies_identical():
        raise ImageError("FAT1 != FAT2 after edit")
    print(f"[pack] GF(2) CRC32 compensated to 0x{TARGET_CRC:08X} at offset {pos} (cluster {fs.free_clusters()[0]})")

    decomp[-FAT_SIZE:] = fat_buf  # split_payload() handed us a copy; splice the edited FAT back
    out = bi.repack(compress_payload(decomp, dtb))
    if dst.exists():
        print(f"[pack] overwriting existing {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(out)
    print(f"[pack] wrote {dst}: {len(out):,} B sha256={sha256(out)}")

    report = verify_image(dst.read_bytes(), skip_uefi=args.skip_uefi_check, require_cam=not args.allow_cam,
                          markers=args.check_marker, hashes=args.check_sha256_hex)
    rb_bi = BootImage(dst.read_bytes())
    rb_decomp, _ = decompress_payload(rb_bi.blob)
    rb_fs = Fat32(split_payload(rb_decomp)[2])
    for name, digest in untouched.items():
        if sha256(rb_fs.read_file(name)) != digest:
            raise ImageError(f"untouched file changed: {name.decode('ascii', 'replace')}")
    if new_kernel is not None and report["kernel_sha256"] != sha256(new_kernel):
        raise ImageError("read-back kernel SHA-256 differs from the injected kernel")
    print_report("readback", report)
    print(f"READBACK VERIFY PASS: {dst.name} (all {len(untouched)} untouched files intact)")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.verify_only:
            if args.dst or args.kernel_zip or args.kernel or args.append_arg or args.remove_arg or args.allow_cam:
                raise ImageError("--verify-only accepts only --src, --skip-uefi-check, --check-marker, --check-sha256-hex")
            report = verify_image(args.src.read_bytes(), skip_uefi=args.skip_uefi_check,
                                  markers=args.check_marker, hashes=args.check_sha256_hex)
            print_report("verify", report)
            print(f"VERIFY PASS: {args.src.name} (read-only, nothing written)")
            return 0
        pack(args)
        return 0
    except ImageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except (OSError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
