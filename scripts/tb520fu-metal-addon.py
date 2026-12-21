"""Replace the GPU bundle in the lapis NGPUADD2 payload and update GPU and HAL trust entries."""
from pathlib import Path
import struct
import sys
import uuid
import zlib

import zopfli.zlib

from metal_signature import cdhash


def entries(data):
    magic, count, _, total = struct.unpack_from('<8sIIQ', data)
    if magic != b'NGPUADD2' or total != len(data):
        raise ValueError('invalid GPU addon')
    at = 24
    for _ in range(count):
        start = at
        plen, mode, size, packed = struct.unpack_from('<IIQQ', data, at)
        at += 24
        name = data[at:at + plen - 1].decode()
        at += (plen + 7) & ~7
        content = zlib.decompress(data[at:at + packed])
        if len(content) != size:
            raise ValueError(name)
        at += (packed + 7) & ~7
        yield name, (mode, content, data[start:at])


def replace_gpu(base, gpu, audio, output):
    prefix = 'GPUBundles/NativeAdrenoMetal.bundle/'
    executable = prefix + 'Contents/MacOS/NativeAdrenoMetal'
    original = dict(entries((base / 'power-wifi.addon').read_bytes()))
    replacements = dict(entries(gpu.read_bytes()))
    if set(replacements) != {name for name in original if name.startswith(prefix)}:
        raise ValueError('GPU bundle file list changed')
    files = original | replacements
    content = bytearray()
    for name, (mode, body, record) in files.items():
        # Recover space in the 80 MiB FAT without changing the ADSP image.
        if name == 'EFI/UniXNU/firmware/Adsp/adsp.mbn':
            compressed = zopfli.zlib.compress(body, numiterations=5)
            raw = name.encode() + b'\0'
            record = (struct.pack('<IIQQ', len(raw), mode, len(body), len(compressed))
                      + raw + bytes(-len(raw) % 8)
                      + compressed + bytes(-len(compressed) % 8))
        content += record
    addon = output / 'power-wifi.addon'
    addon.write_bytes(struct.pack('<8sIIQ', b'NGPUADD2', len(files), 0, 24 + len(content)) + content)
    for name, (mode, body, _) in entries(addon.read_bytes()):
        if (mode, body) != files[name][:2]:
            raise ValueError(f'addon readback failed: {name}')

    old = cdhash(original[executable][1])
    new = cdhash(replacements[executable][1])
    cache = (base / 'tc-audio.bin').read_bytes()
    modules, start, end = struct.unpack_from('<III', cache)
    if start != 4 + modules * 4:
        raise ValueError('unexpected trust cache header')
    version, _, count = struct.unpack_from('<I16sI', cache, start)
    if version != 2 or end - start != 24 * (count + 1):
        raise ValueError('invalid owner trust module')
    records = dict(struct.iter_unpack('<20s4s', cache[start + 24:end]))
    records[new] = records.pop(old)
    if len(records) != count:
        raise ValueError('duplicate GPU trust entry')
    # The HAL lives on Data and is deployed separately. Keep the installed
    # driver trusted until the newly signed bundle is installed.
    hal = cdhash((audio / 'Contents/MacOS/Tb710fuAudio').read_bytes(), audio)
    records[hal] = bytes((2, 0, 0, 0))  # SHA-256, no flags
    hashes = sorted(records)
    ident = uuid.uuid5(uuid.NAMESPACE_URL, 'org.blu-sharky.adreno-metal:' + ''.join(h.hex() for h in hashes))
    owner = struct.pack('<I16sI', version, ident.bytes, len(records))
    owner += b''.join(h + records[h] for h in hashes)
    header = bytearray(cache[:start])
    delta = len(owner) - (end - start)
    for pos in range(8, start, 4):
        offset, = struct.unpack_from('<I', cache, pos)
        struct.pack_into('<I', header, pos, offset + delta)
    (output / 'tc-audio.bin').write_bytes(header + owner + cache[end:])
    print(f'HAL CDHash={hal.hex()}, owner entries={len(records)}')


if __name__ == '__main__':
    replace_gpu(*map(Path, sys.argv[1:]))
