"""Select one ordinary, non-authenticated KC relocation per sampled page."""
import hashlib
import struct
from pathlib import Path
root = Path(__file__).resolve().parents[3]
a = (root/'.work/lapis/ci-49883770430/kernel.macho').read_bytes()
assert hashlib.sha256(a).hexdigest() == '970b46d00d31f9a05a3a68b9537b4dfce1ca48f3bd30b0e44b08a8065a54aedf'
def get(fmt, offset):
    return struct.unpack_from('<'+fmt, a, offset)[0]
base = 0xfffffff007004000
offset = 32
segments = []
for _ in range(get('I', 16)):
    cmd, size = struct.unpack_from('<II', a, offset)
    if cmd == 0x19:
        segments.append(struct.unpack_from('<QQQQ', a, offset+24))
    if cmd == 0x80000034:
        start = get('I',offset+8)
    offset += size
p = start + get('I',start+4)
samples = []
for i in range(get('I',p)):
    off = get('I', p+4+i*4)
    if not off:
        continue
    h = p+off
    _, page, fmt, delta, _, pages = struct.unpack_from('<IHHQIH',a,h)
    addr, size, foff, count = segments[i]
    assert addr == base + delta and fmt == 8 and page == 16384
    pool = []
    for j in range(pages):
        k = get('H', h+22+j*2)
        while k != 65535:
            assert k+8 <= page and j*page+k+8 <= count
            raw = get('Q',foff+j*page+k)
            target = raw & 0x3fffffff
            if not raw >> 63 and not (raw >> 30 & 3) and target and k%8 == 0 and target < 0x8928000:
                pool.append((delta+j*page+k, target, raw))
                break
            step = (raw>>51 & 4095)*4
            if not step:
                break
            k += step
    print(i,len(pool))
    n = min(12,len(pool))
    samples.extend(pool[j*(len(pool)-1)//max(1,n-1)] for j in range(n))
print(len(samples))
assert len(samples)==38 and len({off//16384 for off,_,_ in samples})==38
rows = ''.join('      { 0x%X, 0x%X, 0x%XULL },\n'%row for row in samples)
if __name__=='__main__':
    patch = (root/'firmware/patches/0016-darwinboot-lapis-fixups.patch').read_text()
    assert all('+'+line in patch for line in rows.splitlines())
