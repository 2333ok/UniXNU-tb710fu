"""Run the packed AArch64 shim, stopping immediately before UEFI entry."""
from pathlib import Path
import hashlib
import sys
import json
import struct
import zlib
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_PROT_READ, UC_PROT_EXEC
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_X0

lapis = Path(__file__).resolve().parents[3] / ".work/lapis"
stage = lapis / ("early23" if "--trace" in sys.argv else "early22" if "--commpage" in sys.argv else "early21" if "--screen" in sys.argv else "early20" if "--bootstrap" in sys.argv else "early19" if "--vmpages" in sys.argv else "early18" if "--memlimit" in sys.argv else "early17" if "--pages" in sys.argv else "early16" if "--vmtrace" in sys.argv else "early15" if "--kdebug" in sys.argv else "early14" if "--cluster" in sys.argv else "early13" if "--split" in sys.argv else "early12" if "--cpu" in sys.argv else "early11" if "--marker" in sys.argv else "early10" if "--fixups" in sys.argv else "early09" if "--compact" in sys.argv else "early08" if "--kc" in sys.argv else "early07" if "--frame" in sys.argv else "early06" if "--stages" in sys.argv else "early05" if "--retention" in sys.argv else "early04" if "--bands" in sys.argv else "early03")
report = json.loads((stage / "boot.json").read_text())
image = (stage / f"tb520fu-xnu-{stage.name}.img").read_bytes()
assert hashlib.sha256(image).hexdigest() == report["image_sha256"]
data = zlib.decompress(image[4096:], 31)
assert struct.unpack_from("<Q", data, 16)[0] == len(data)
fd = (stage / "SILICIUM_UEFI.fd").read_bytes()
fat = ((stage if stage.name in ("early11","early12","early13","early14","early15","early16","early17","early18","early19","early20","early21","early22","early23") else lapis/"early01") / "payload.fat").read_bytes()
assert len(data) == report["shim_bytes"] + len(fd) + len(fat)
assert len(fd) == 0x300000 and len(fat) == 0x5000000


def simulate(base, fdt, copy):
    vm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    vm.mem_map(base, (len(data)+4095)&~4095, UC_PROT_READ | UC_PROT_EXEC)
    vm.mem_write(base, data)
    vm.mem_map(0xa7100000, len(fd))
    if copy:
        vm.mem_map(0xb9000000, len(fat))
    vm.reg_write(UC_ARM64_REG_X0, fdt)
    vm.emu_start(base, 0xa7100000, timeout=20000000)
    assert vm.reg_read(UC_ARM64_REG_PC) == 0xa7100000
    assert vm.reg_read(UC_ARM64_REG_X0) == fdt
    assert vm.mem_read(0xa7100000, len(fd)) == fd
    if copy:
        assert vm.mem_read(0xb9000000, len(fat)) == fat
    print("PASS", hex(base), hex(fdt), "FAT copy", copy)


simulate(0xa8000000, 0xb7025000, True)
simulate(0xa8010000, 0xb7025000, True)
simulate(0xa8000000, 0xb7026000, False)
simulate(0xb2000000, 0xb7025000, False)
