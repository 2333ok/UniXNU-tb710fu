"""EARLY-03. Carry a fixed read-only FAT with the compressed firmware."""
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from build_early import ROOT, WORK, LAPIS, HERE, check, digest, inspect

sys.path.insert(0, str(WORK / "UniXNU/scripts"))
from unixnu.bootimg import compile_shim, verify

OUT = LAPIS / ("early23" if "--trace" in sys.argv else "early22" if "--commpage" in sys.argv else "early21" if "--screen" in sys.argv else "early20" if "--bootstrap" in sys.argv else "early19" if "--vmpages" in sys.argv else "early18" if "--memlimit" in sys.argv else "early17" if "--pages" in sys.argv else "early16" if "--vmtrace" in sys.argv else "early15" if "--kdebug" in sys.argv else "early14" if "--cluster" in sys.argv else "early13" if "--split" in sys.argv else "early12" if "--cpu" in sys.argv else "early11" if "--marker" in sys.argv else "early10" if "--fixups" in sys.argv else "early09" if "--compact" in sys.argv else "early08" if "--kc" in sys.argv else "early07" if "--frame" in sys.argv else "early06" if "--stages" in sys.argv else "early05" if "--retention" in sys.argv else "early04" if "--bands" in sys.argv else "early03")
UEFI = WORK / "uefi-sheng"


def build():
    OUT.mkdir(exist_ok=True)
    fw = WORK / "firmware-artifacts"
    report = json.loads((fw / "firmware-result.json").read_text())
    check(report['handoff_stages']['enabled'] == (OUT.name in ('early04', 'early05', 'early06', 'early07', 'early08', 'early09', 'early10', 'early11', 'early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong band mode')
    check(report['handoff_stages'].get('retention', False) == (OUT.name in ('early05', 'early06', 'early07', 'early08', 'early09', 'early10', 'early11', 'early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong retention mode')
    check(report['handoff_stages'].get('stages', False) == (OUT.name in ('early06','early07','early08','early09','early10','early11','early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong stage mode')
    check(report['handoff_stages'].get('frame', False) == (OUT.name in ('early07','early08','early09','early10','early11','early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong frame mode')
    check(report['handoff_stages'].get('kc', False) == (OUT.name in ('early08','early09','early10','early11','early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong KC mode')
    check(report['handoff_stages'].get('compact', False) == (OUT.name in ('early09','early10','early11','early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong display mode')
    check(report['handoff_stages'].get('fixups', False) == (OUT.name in ('early10','early11','early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong fixups mode')
    check(report['handoff_stages'].get('marker', False) == (OUT.name in ('early11','early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong marker mode')
    check(report['handoff_stages'].get('cpu',False) == (OUT.name in ('early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong CPU mode')
    check(report['handoff_stages'].get('split',False) == (OUT.name in ('early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong split mode')
    check(report['handoff_stages'].get('cluster',False) == (OUT.name in ('early14','early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong cluster mode')
    check(report['handoff_stages'].get('kdebug',False) == (OUT.name in ('early15','early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong kdebug mode')
    check(report['handoff_stages'].get('vmtrace',False) == (OUT.name in ('early16','early17','early18','early19','early20','early21','early22','early23')), 'wrong vmtrace mode')
    check(report['handoff_stages'].get('pages',False) == (OUT.name in ('early17','early18','early19','early20','early21','early22','early23')), 'wrong pages mode')
    check(report['handoff_stages'].get('memlimit',False) == (OUT.name in ('early18','early19','early20','early21','early22','early23')), 'wrong memlimit mode')
    check(report['handoff_stages'].get('vmpages',False) == (OUT.name in ('early19','early20','early21','early22','early23')), 'wrong VM checkpoint mode')
    check(report['handoff_stages'].get('bootstrap',False) == (OUT.name in ('early20','early21','early22','early23')), 'wrong bootstrap mode')
    check(report['handoff_stages'].get('screen',False) == (OUT.name in ('early21','early22','early23')), 'wrong screen mode')
    check(report['handoff_stages'].get('commpage',False) == (OUT.name in ('early22','early23')), 'wrong commpage mode')
    check(report['handoff_stages'].get('trace',False) == (OUT.name == 'early23'), 'wrong trace mode')
    fd = (fw / "SILICIUM_UEFI.fd").read_bytes()
    check(report["lapis_shim_fat"] and report["manual_menu"] and report["lzma_kernel"]["darwinboot_patched"]
          and not report["ufs_chain"]["enabled"] and not report["usb_chain"]["enabled"]
          and digest(fd) == report["sha256"] and len(fd) == 0x300000, "wrong firmware")
    check("0d35cd8e-97ea-4f9a-96af-0f0d89f76567" not in inspect(fd)["file_guids"], "UFSDxe")
    if OUT.name in ('early11','early12','early13','early14','early15','early16','early17','early18','early19','early20','early21','early22','early23'):
        fat = (OUT/'payload.fat').read_bytes()
        pair = json.loads((OUT/'paired.json').read_text())
        check(digest(fat) == pair['fat'] and zlib.crc32(fat) == pair['crc'], 'wrong paired FAT')
    else:
        fat = (LAPIS / "early01/payload.fat").read_bytes()
        check(digest(fat) == "98a056a5bef2c298f9c1d720ab064ba93c10bbac46e44adbd84677c44bcfe8ed", "wrong FAT")
    tree = (ROOT.parent.parent / "device-dump/boot-chain/pineapplep-v2.dtb").read_bytes()
    check(digest(tree) == "a0ecaef6c41be6e3a979461ac3262d65246b996ac105e2b1b9b7d14f33319cdf", "wrong DTB")
    source = (UEFI / "BootShim/BootShim.S").read_bytes()
    check(digest(source) == "e3c053fe31bda28780c048b7144cdd407576234bd344bcc2f405f6a985aeb552", "shim source changed")
    # FD_SIZE in the ARM64 image header covers both components. Only the
    # 3 MiB firmware may be relocated to FD_BASE by the original loop.
    code = source.decode().replace("=FD_SIZE", "=0x300000")
    code = code.replace("_Start:\n", "_Start:\n" + (HERE / "shim-fat.S.inc").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "BootShim").mkdir()
        (tmp / "BootShim/BootShim.S").write_text(code)
        shim = compile_shim(tmp, 0xa7100000, len(fd)+len(fat), True, tmp)
        combined = shim + fd + fat
        (tmp / "kernel").write_bytes(gzip.compress(combined, mtime=0) + tree)
        empty = tmp / "empty"
        empty.write_bytes(b"")
        image = OUT / "candidate.img"
        subprocess.run([sys.executable, UEFI / "Resources/Scripts/mkbootimg.py",
                        "--kernel", tmp / "kernel", "--ramdisk", empty,
                        "--header_version", "4", "--pagesize", "4096", "-o", image], check=True)
        result = verify(image, combined, tree, empty, dict(header_version=4, pagesize=4096))
        check(result["ramdisk_bytes"] == 0, "unexpected Android ramdisk")
        result.update(image_sha256=digest(image.read_bytes()), image_bytes=image.stat().st_size,
                      fd_sha256=digest(fd), fat_sha256=digest(fat), fat_crc32=hex(zlib.crc32(fat)),
                      shim_bytes=len(shim), hardware_tested=False)
        for name in ("firmware-result.json", "SILICIUM_UEFI.fd"):
            shutil.copy2(fw / name, OUT / name)
        image.replace(OUT / f"tb520fu-xnu-{OUT.name}.img")
        (OUT / "boot.json").write_text(json.dumps(result, indent=2)+"\n")
        print(result)


if __name__ == "__main__":
    build()
