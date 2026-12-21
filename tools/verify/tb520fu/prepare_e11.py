"""Validate the pinned stage build, produce the paired read-only RAM volume and reader."""
from build_early import ROOT, WORK, LAPIS, check, digest, HERE
from verify_kernel import verify_archive
import difflib, json, lzma, struct, subprocess, sys, zipfile, zlib

out = LAPIS/'early11'
ci = LAPIS/'ci-50016641679'
archive = ci/'prelink.zip'
check(digest(archive.read_bytes()) == sys.argv[1], 'artifact digest mismatch')
with zipfile.ZipFile(archive) as bundle:
    patches = json.loads(bundle.read('xnu-inputs.json'))['patches']
    check(any(p['sha256']==digest((out/'0027-lapis-arm-stages.patch').read_bytes()) for p in patches), 'stage patch absent')
verified, _ = verify_archive(archive, ci)
kernel = ci/'kernel.macho'
data = kernel.read_bytes()
symbols = subprocess.check_output(['llvm-nm',kernel],text=True).split('Symbols for com.apple.kernel:')[-1].split('Symbols for ')[0]
(out/'xnu.nm').write_text(symbols)
[stage] = [int(l.split()[0],16) for l in symbols.splitlines() if l.endswith(' _lapis_arm_stage')]
segments = []
pos=32
for _ in range(struct.unpack_from('<I',data,16)[0]):
    cmd, length = struct.unpack_from('<II',data,pos)
    if cmd==25:
        segments.append(struct.unpack_from('<QQQQI',data,pos+24))
    if cmd==5:
        entry=struct.unpack_from('<Q',data,pos+272)[0]
    pos+=length
base=min(v for v,s,*_ in segments if s)
check(base==0xfffffff007004000 and stage%128==0, 'unexpected symbol layout')
[v] = [v for v,s,f,n,p in segments if v<=stage and stage+8<=v+s and p&2]
delta=stage-base
print('Stage offset',hex(delta),flush=True)
fat=out/'payload.fat'
old=(LAPIS/'early01/payload.fat').read_bytes()
check(digest(old)=='98a056a5bef2c298f9c1d720ab064ba93c10bbac46e44adbd84677c44bcfe8ed','wrong baseline')
fat.write_bytes(old)
packed=lzma.compress(data,format=lzma.FORMAT_ALONE,preset=6)
packed=packed[:5]+struct.pack('<Q',len(data))+packed[13:]
(out/'kernel.lzma').write_bytes(packed)
def read(name):
    return subprocess.check_output(['mcopy','-i',fat,'::/EFI/UniXNU/'+name,'-'])
subprocess.run(['mcopy','-o','-i',fat,out/'kernel.lzma','::/EFI/UniXNU/Payloads/kernel.macho'],check=True)
# mcopy may allocate a new chain, leaving the old compressed kernel in free clusters.
image = bytearray(fat.read_bytes())
bps, spc, reserved, copies = struct.unpack_from('<HBHB', image, 11)
sectors = struct.unpack_from('<I', image, 36)[0]
check(bps == 512 and spc == 1 and copies == 2 and image[82:90] == b'FAT32   ', 'unexpected FAT32 layout')
start = (reserved + copies * sectors) * bps
count = (len(image) - start) // bps
check(0 < count < sectors * bps // 4 - 2, 'invalid cluster count')
for idx in range(count):
    if struct.unpack_from('<I', image, reserved * bps + (idx + 2) * 4)[0] == 0:
        pos = start + idx * bps
        image[pos:pos + bps] = bytes(bps)
fat.write_bytes(image)
del image
subprocess.run(['fsck.fat','-n',fat],check=True)
check(lzma.decompress(read('Payloads/kernel.macho'),format=lzma.FORMAT_ALONE)==data,'kernel mismatch')
check(read('unixnu.toml')==(HERE/'early01.toml').read_bytes() and read('Payloads/kernel.macho.adt')==(LAPIS/'lapis.adt').read_bytes(),'inputs changed')
crc=zlib.crc32(fat.read_bytes())
def patch(repo,filename,before,after,patchname):
    path=repo/filename
    s=path.read_text()
    assert s.count(before)==1
    t=s.replace(before,after).replace('E10: blue','E11: blue')
    (ROOT/'firmware/patches'/patchname).write_text(''.join(difflib.unified_diff(s.splitlines(True),t.splitlines(True),'a/'+filename,'b/'+filename)))
src=WORK/'UniXNU'
patch(src,'package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.c','0xE5F1B3DEU',f'0x{crc:08X}U','0017-unixnu-lapis-stage-volume.patch')
repo=src/'drivers/DarwinBoot'
name='DarwinBootPkg/Driver/DarwinBoot.c'
s=(repo/name).read_text()
oldblock=s[s.index('  // Only compare constants'):s.index('  ZeroMem ((VOID *)(UINTN)Address, (UINTN)Used);')]
newblock=f'''  // This word belongs to the pinned diagnostic kernel, inside our allocated span.
  if ((Address == 0x8C0004000ULL) && (Kernel.Entry == 0x{entry:X}ULL) &&
      (Used >= 0x{delta+8:X}ULL) && (Allocated >= Used)) {{
    volatile UINT64 *Marker = (volatile UINT64 *)(UINTN)(Address + 0x{delta:X}ULL);
    UINT64 Word = *Marker;
    UINT32 Step = (UINT32)((Word >> 16) & 0xFFFF);
    if ((Word >> 32) == 0x54423532U && ((Word & 0xFFFF) == (Step ^ 0xFFFFU)) &&
        (Step >= 1) && (Step <= 19)) {{
      DEBUG ((DEBUG_ERROR, "\\nE11 last XNU stage=%u/19 (prior boot)\\n", Step));
    }} else {{
      DEBUG ((DEBUG_ERROR, "\\nE11 no retained stage (expected on first boot)\\n"));
    }}
    *Marker = 0;
    __asm__ volatile ("dc cvac, %0" : : "r" (Marker) : "memory");
    __asm__ volatile ("dsb sy" ::: "memory");
  }} else {{
    DEBUG ((DEBUG_ERROR, "\\nE11 skipped: layout mismatch\\n"));
  }}
  DEBUG ((DEBUG_ERROR, "Photo now. Continuing in 12 seconds.\\n"));
  gBS->Stall (12000000);
'''
patch(repo,name,oldblock,newblock,'0018-darwinboot-lapis-stage-reader.patch')
(out/'paired.json').write_text(json.dumps(dict(fat=digest(fat.read_bytes()),crc=crc,kernel=digest(data),offset=delta,entry=entry),indent=2))
