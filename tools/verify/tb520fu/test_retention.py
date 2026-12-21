"""Check EARLY-05 constants against unmodified EARLY-04 kernel instructions."""
import hashlib
import struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_X0

lapis = Path(__file__).resolve().parents[3] / '.work/lapis'
image = (lapis / 'ci-49883770430/kernel.macho').read_bytes()
assert hashlib.sha256(image).hexdigest() == '970b46d00d31f9a05a3a68b9537b4dfce1ca48f3bd30b0e44b08a8065a54aedf'
vm = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
base, va, args = 0x8c0004000, 0xfffffff007004000, 0x8c892c000
vm.mem_map(base, 0x9000000)
offset = 32
for _ in range(struct.unpack_from('<I', image, 16)[0]):
    cmd, length = struct.unpack_from('<II', image, offset)
    if cmd == 0x19:
        addr, size, start, count = struct.unpack_from('<QQQQ', image, offset + 24)
        vm.mem_write(base + addr - va, image[start:start+count])
    if cmd == 5:
        entry = base + struct.unpack_from('<Q', image, offset+16+32*8)[0] - va
    offset += length
assert entry == 0x8c4b9e488
vm.mem_write(args, struct.pack('<IIQQQ', 2, 2, va, base, 0x180000000))
vm.reg_write(UC_ARM64_REG_X0, args)
root = 0x8c0ddb000
def word(ptr):
    return struct.unpack('<Q',vm.mem_read(ptr,8))[0]

def matches():
    return sum(word(root + (0x23+i)*8) == 0x8c0ddd003+i*4096 and
               word(root + (2+i)*4096) == 0x00400008c0000601+i*0x40000000
               for i in range(6))

assert matches() == 0
# Stop before the second mapping loop, after the identity map has been built.
end = 0x8c4ba005c + (44+56)*4
vm.emu_start(entry, end, count=100000)
print('stop', hex(vm.reg_read(UC_ARM64_REG_PC)), 'pairs', matches())
assert vm.reg_read(UC_ARM64_REG_PC) == end and matches() == 6

def kva_matches():
    return sum(word(root+4096+(0xc0+i)*8) == 0x8c0de3003+i*4096 and
               word(root+(8+i)*4096+(0 if i else 56)*8) ==
               0x00400008c0000601+max(0,i*512-56)*0x200000
               for i in range(7))

l0 = root + 23*4096
assert kva_matches() == 0 and word(l0) == 0
vm.emu_start(end, 0x8c4ba02b4, count=100000)
print('KVA', kva_matches(), 'L0', hex(word(l0)))
assert kva_matches() == 7 and word(l0) == root+3
# The loader must not itself supply any of these positive C-stage markers.
assert word(0x8c0dd95a8+8) != va and word(0x8c0dd95a8+144*8) == 0
assert word(0x8c0e98760+160) == 0 and word(0x8c0dda108) == 0

# Validate only the frame layout. Model stack translation by using the
# physical backing page. This does not simulate the MMU transition.
from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_X19, UC_ARM64_REG_LR
top = 0x8c891c000
frame = top - 208
assert word(0x8c588c170) == 0 and word(0x8c0e986e0) == 0
assert vm.reg_read(UC_ARM64_REG_SP) == va + top - base
lr = vm.reg_read(UC_ARM64_REG_LR)
assert lr == 0xfffffff00c497dc8
vm.reg_write(UC_ARM64_REG_X19, lr)
vm.reg_write(UC_ARM64_REG_SP, top)
start = lr-va+base
vm.emu_start(start, start+36,count=9)
assert [word(frame+i*8) for i in (17,18,19,20,22,23)] == [root,0x180000000,base,va,args,lr]
print('PASS arm_init saved register layout only')

# EARLY-08. Derive the KC ranges from the actual fileset load commands.
segments = []
offset = 32
for _ in range(struct.unpack_from('<I', image, 16)[0]):
    cmd, length = struct.unpack_from('<II', image, offset)
    if cmd == 0x19:
        addr, size, _, _, prot = struct.unpack_from('<QQQQI', image, offset+24)
        name = image[offset+8:offset+24].rstrip(b'\0')
        if size:
            segments.append((addr, addr+size, not (prot & 2) and name != b'__LINKEDIT'))
    offset += length
assert min(a for a,b,r in segments) == min(a for a,b,r in segments if r) == va
assert max(b for a,b,r in segments) == 0xfffffff00f92c000
assert max(b for a,b,r in segments if r) == 0xfffffff00c528000
for ptr in (0x8c0e986c0, 0x8c0e986e0, 0x8c0df1078, 0x8c0dda2f8, 0x8c0dda300, 0x8c0dda308, 0x8c58d8fd0):
    assert word(ptr) == 0, hex(ptr)
print('PASS KC bounds and empty initial markers')
