"""Exercise DarwinEnter extracted from EARLY-04 up to, but not into, XNU."""
from pathlib import Path
import sys
import lzma
import struct
import uuid
import zlib
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_PC

stage = Path(__file__).resolve().parents[3] / ".work/lapis" / ("early23" if "--trace" in sys.argv else "early22" if "--commpage" in sys.argv else "early21" if "--screen" in sys.argv else "early20" if "--bootstrap" in sys.argv else "early19" if "--vmpages" in sys.argv else "early18" if "--memlimit" in sys.argv else "early17" if "--pages" in sys.argv else "early16" if "--vmtrace" in sys.argv else "early15" if "--kdebug" in sys.argv else "early14" if "--cluster" in sys.argv else "early13" if "--split" in sys.argv else "early12" if "--cpu" in sys.argv else "early11" if "--marker" in sys.argv else "early10" if "--fixups" in sys.argv else "early09" if "--compact" in sys.argv else "early08" if "--kc" in sys.argv else "early07" if "--frame" in sys.argv else "early06" if "--stages" in sys.argv else "early05" if "--retention" in sys.argv else "early04")
boot = (stage / f"tb520fu-xnu-{stage.name}.img").read_bytes()
fd = zlib.decompress(boot[4096:], 31)[304:304+0x300000]
assert fd == (stage / "SILICIUM_UEFI.fd").read_bytes()
i = fd.rindex(uuid.UUID("EE4E5898-3914-4259-9D6E-DC7BD79403CF").bytes_le)
volume = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(
    fd[i-4+struct.unpack_from("<H", fd, i+16)[0]:])
if stage.name == "early23":
    assert all(m in volume for m in (b"E23: blue=exit call", b"E23 prior ARM=", b"E23 prior VM=", b"E23 prior MEM=", b"E23 prior BOOT=", b"E23 no valid BOOT marker"))
    assert b"E22 prior VM=" not in volume
elif stage.name == "early22":
    assert all(m in volume for m in (b"E22: blue=exit call", b"E22 prior ARM=", b"E22 prior VM=", b"E22 prior MEM=", b"E22 prior BOOT=", b"E22 no valid BOOT marker"))
    assert b"E21 prior VM=" not in volume
elif stage.name == "early21":
    assert all(m in volume for m in (b"E21: blue=exit call", b"E21 prior ARM=", b"E21 prior VM=", b"E21 prior MEM=", b"E21 prior BOOT=", b"E21 no valid BOOT marker"))
    assert b"E20 prior VM=" not in volume
elif stage.name == "early20":
    assert all(m in volume for m in (b"E20: blue=exit call", b"E20 prior ARM=", b"E20 prior VM=", b"E20 prior MEM=", b"E20 prior BOOT=", b"E20 no valid BOOT marker"))
    assert b"E19 prior VM=" not in volume
elif stage.name == "early19":
    assert all(m in volume for m in (b"E19: blue=exit call", b"E19 prior ARM=", b"E19 prior VM=", b"E19 no valid VM marker"))
    assert b"E18 memMB=" not in volume
elif stage.name == "early18":
    assert all(m in volume for m in (b"E18: blue=exit call", b"E18 last XNU stage=", b"E18 memMB=", b"E18 total=", b"E18 outside=", b"page_frame_init"))
elif stage.name == "early17":
    assert all(m in volume for m in (b"E17: blue=exit call", b"E17 last XNU stage=", b"E17 buckets=", b"E17 total=", b"E17 outside=", b"page_frame_init"))
elif stage.name == "early16":
    assert all(m in volume for m in (b"E16: blue=exit call", b"E16 last XNU stage=", b"E16 phase=", b"E16 prior=", b"E16 outside=", b"vm_page_bootstrap complete", b"vm_fault_init"))
elif stage.name == "early15":
    assert all(m in volume for m in (b"E15: blue=exit call", b"E15 last XNU stage=", b"E15 phase=", b"E15 prior=", b"vm_mem_bootstrap", b"PE_init_iokit"))
elif stage.name == "early14":
    assert all(m in volume for m in (b"E14: blue=exit call", b"E14 last XNU stage=", b"E14 frames=", b"E14 psets="))
elif stage.name == "early13":
    assert all(m in volume for m in (b"E13: blue=exit call", b"E13 last XNU stage=", b"E13 frames=", b"E13 psets="))
elif stage.name == "early12":
    assert all(m in volume for m in (b"E12: blue=exit call", b"E12 last XNU stage=", b"E12 frames=", b"E12 psets="))
elif stage.name == "early11":
    assert all(marker in volume for marker in (b"E11: blue=exit call", b"E11 last XNU stage=", b"E11 no retained stage"))
    assert b"E10 fix=" not in volume
elif stage.name == "early10":
    assert all(marker in volume for marker in (b"E10: blue=exit call", b"E10 fix=", b"E10 ready=", b"E10 KVA="))
elif stage.name == "early09":
    assert all(marker in volume for marker in (b"E09: blue=exit call", b"E09 KC=", b"E09 ready=", b"E09 KVA="))
elif stage.name == "early08":
    assert b"E08: blue=exit call" in volume and b"E08 base=" in volume
elif stage.name == "early07":
    assert b"E07: blue=exit call" in volume and b"E07 ready=" in volume
elif stage.name == "early06":
    assert b"E06: blue=exit call" in volume and b"E06 KVA=" in volume
elif stage.name == "early05":
    assert b"E05: blue=exit call" in volume and b"E05 prior RAM: entry=" in volume
else:
    assert b"E04: blue=exit call" in volume
sig = struct.pack("<III", 0xd5034fdf, 0xaa1f03ec, 0xd2baa20d)
assert volume.count(sig) == 1
pos = volume.index(sig)
fb = 0xd5100000
size = 11776*1840
target = 0x8c4b9e488
for base, length in [(fb,size), (fb+4096,size), (fb,size-8)]:
    vm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    vm.mem_map(0x100000,4096)
    vm.mem_write(0x100000,volume[pos:pos+4096])
    vm.mem_map(0x8c0000000,4096)
    vm.mem_map(target & ~4095,4096)
    expected = bytearray(size)
    if (base,length) == (fb,size):
        vm.mem_map(fb,size)
        for j,color in enumerate([0xff00ff00,0xffff8000,0xffffff00,0xff00ffff,0xffffffff]):
            offset = (1632+j*16)*11776
            expected[offset:offset+16*11776] = struct.pack("<I",color)*(16*2944)
    for j,value in enumerate([0x8c892c000,target,0x8c0000000,4096,base,length]):
        vm.reg_write(UC_ARM64_REG_X0+j,value)
    vm.emu_start(0x100000,target,count=1000000)
    assert vm.reg_read(UC_ARM64_REG_PC)==target
    assert vm.reg_read(UC_ARM64_REG_X0)==0x8c892c000
    if (base,length)==(fb,size):
        assert vm.mem_read(fb,size)==expected
    print("PASS DarwinEnter",hex(base),hex(length))
