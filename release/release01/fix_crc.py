from pathlib import Path
import struct
import zlib

p = Path(__file__).resolve().parent / "payload.fat"
d = bytearray(p.read_bytes())
target = 0x7B2560CB
print("crc before", hex(zlib.crc32(d)))
bps, spc, reserved, fats = struct.unpack_from("<HBHB", d, 11)
spf = struct.unpack_from("<I", d, 36)[0]
data_start = (reserved + fats * spf) * bps
cluster_size = bps * spc
fat_start = reserved * bps
free = None
for c in range(2, 0x100000):
    if struct.unpack_from("<I", d, fat_start + c * 4)[0] & 0x0FFFFFFF == 0:
        free = c
        break
assert free is not None
pos = data_start + (free - 2) * cluster_size
print("free cluster", free, "pos", hex(pos))
base = zlib.crc32(d)
cols = []
for i in range(32):
    d2 = bytearray(d)
    d2[pos + i // 8] ^= 1 << (i % 8)
    cols.append(zlib.crc32(d2) ^ base)
delta = base ^ target
rows = []
for bit in range(32):
    row = 0
    for i, c in enumerate(cols):
        if (c >> bit) & 1:
            row |= 1 << i
    rows.append([row, (delta >> bit) & 1])
r = 0
piv = []
for col in range(32):
    sel = None
    for i in range(r, 32):
        if (rows[i][0] >> col) & 1:
            sel = i
            break
    if sel is None:
        continue
    rows[r], rows[sel] = rows[sel], rows[r]
    for i in range(32):
        if i != r and ((rows[i][0] >> col) & 1):
            rows[i][0] ^= rows[r][0]
            rows[i][1] ^= rows[r][1]
    piv.append((r, col))
    r += 1
x = 0
for rr, col in piv:
    if rows[rr][1]:
        x |= 1 << col
for i in range(32):
    if (x >> i) & 1:
        d[pos + i // 8] ^= 1 << (i % 8)
print("crc after", hex(zlib.crc32(d)))
assert zlib.crc32(d) == target
p.write_bytes(d)
