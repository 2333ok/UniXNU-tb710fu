"""Build a temporary RAM-only test carrier locally. No device commands."""
import hashlib
import json
import lzma
import struct
import subprocess
import sys
import tempfile
import tomllib
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from verify_kernel import verify_image
from uefi_fv import inspect
from check_payload_fat import geometry

WORK = ROOT / ".work"
LAPIS = WORK / "lapis"
CI = LAPIS / "ci-49883770430"
FW = LAPIS / "early01"
OUT = LAPIS / "early01"
TAG = b"TB520FU-EARLY01!"
SIZE = 80 << 20
KERNEL = "970b46d00d31f9a05a3a68b9537b4dfce1ca48f3bd30b0e44b08a8065a54aedf"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def build():
    OUT.mkdir(exist_ok=True)
    fd = FW / "SILICIUM_UEFI.fd"
    firmware = fd.read_bytes()
    report = json.loads((FW / "firmware-result.json").read_text())
    check(report["sha256"] == "863d4955c3dcfd68330f98dba0a3cacbf83e5cbbf415d8091c883493819c9ce9", "EARLY-01 requires its original FD")
    check(report["lapis_early"] and report["manual_menu"] and report["lzma_kernel"]["darwinboot_patched"]
          and not report["ufs_chain"]["enabled"] and not report["usb_chain"]["enabled"]
          and digest(firmware) == report["sha256"], "wrong firmware variant")
    check("0d35cd8e-97ea-4f9a-96af-0f0d89f76567" not in inspect(firmware)["file_guids"], "UFSDxe present")
    kernel = (CI / "kernel.macho").read_bytes()
    check(digest(kernel) == KERNEL, "wrong CI kernel")
    verify_image(kernel, "prelinked", json.loads((CI / "kernel.json").read_text()))
    cache = OUT / "kernel.macho"
    if not cache.exists():
        data = lzma.compress(kernel, format=lzma.FORMAT_ALONE, preset=6)
        cache.write_bytes(data[:5] + struct.pack("<Q", len(kernel)) + data[13:])
    packed = cache.read_bytes()
    check(struct.unpack_from("<Q", packed, 5)[0] == len(kernel) and
          lzma.decompress(packed, format=lzma.FORMAT_ALONE) == kernel, "LZMA roundtrip")
    adt = (LAPIS / "lapis.adt").read_bytes()
    meta = json.loads((LAPIS / "lapis.json").read_text())
    check(meta["passed"] and meta["sha256"] == digest(adt) and meta["cpu_count"] == 8
          and "qcom,lapis" in meta["compatible"] and meta["source_sha256"] == digest((HERE / "lapis.dts").read_bytes()), "ADT mismatch")
    config = (HERE / "early01.toml").read_bytes()
    check(digest(config) == "0912a900ec22e555ecf6175495b73ed6846013865234d90073092f38542c3f2a", "unreviewed boot arguments")
    entries = tomllib.loads(config.decode())["entry"]
    args = entries[0]["args"]
    files = {"unixnu.toml": config, "Payloads/kernel.macho": packed, "Payloads/kernel.macho.adt": adt}
    fat = OUT / "payload.fat"
    with fat.open("wb") as stream:
        stream.truncate(SIZE)
    run("mkfs.fat", "--invariant", "-F", "32", "-s", "1", "-S", "512", "-n", "LAPIS01", fat)
    with fat.open("r+b") as f:
        for sector in (0, 6):
            f.seek(sector * 512 + 128)
            f.write(TAG)
    base = "::/EFI/UniXNU/"
    for name in ("::/EFI", base.rstrip("/"), base+"Payloads"):
        run("mmd", "-i", fat, name)
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "member"
        for name, blob in files.items():
            src.write_bytes(blob)
            run("mcopy", "-i", fat, src, base+name)
    run("fsck.fat", "-n", fat)
    dtb = ROOT.parent.parent / "device-dump/boot-chain/pineapplep-v2.dtb"
    check(digest(dtb.read_bytes()) == "a0ecaef6c41be6e3a979461ac3262d65246b996ac105e2b1b9b7d14f33319cdf", "DTB mismatch")
    final = OUT / "tb520fu-xnu-early01.img"
    image = OUT / "candidate.img"
    run(WORK / "UniXNU/unixnu", "bootimg", "-D", ROOT, "--os", "macos-27.3-26C5035r",
        "--uefi", WORK / "uefi-sheng", "--fd", fd, "--dtb", dtb, "--ramdisk", fat, "-o", image)
    data = image.read_bytes()
    ks, rs = struct.unpack_from("<II", data, 8)
    start = 4096 + ((ks+4095) & ~4095)
    decoder = zlib.decompressobj(31)
    body = decoder.decompress(data[4096:4096+ks])
    check(body[192:] == firmware and decoder.unused_data == dtb.read_bytes(), "FD or DTB readback")
    check(data[:8] == b"ANDROID!" and struct.unpack_from("<I", data, 40)[0] == 4
          and rs == SIZE and data[start:start+rs] == fat.read_bytes(), "invalid v4 ramdisk")
    disk = data[start:start+rs]
    g = geometry(disk)
    check(g["mountable"] and g["clusters"] >= 65525 and disk[128:144] == TAG, "FAT32 geometry/tag")
    for name, blob in files.items():
        check(subprocess.check_output(["mcopy", "-i", f"{image}@@{start}", base+name, "-"]) == blob, name)
    receipt = dict(stage="offline-only", sha256=digest(data), bytes=len(data), firmware=digest(firmware),
                   kernel=KERNEL, fat_offset=start, fat_size=SIZE, args=args, hardware_boot_verified=False,
                   files={k:digest(v) for k,v in files.items()})
    image.replace(final)
    final.with_suffix(".json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(final, digest(data))


if __name__ == "__main__":
    build()
