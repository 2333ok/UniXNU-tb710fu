"""Run the actual RAM DXE slice selection code with simulated ABL layouts."""
import json
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[3]
stage = root / ".work/lapis/early01"
driver = root / ".work/UniXNU/package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.c"
source = driver.read_text()
if "  // Only accept the observed low ABL" in source:
    # Test the new read-only shim volume gate, then restore the old initrd
    # selector in a throwaway directory to keep its regression tests live.
    start = source.index("  // Only accept the observed low ABL")
    end = source.index("  mRamBase", start)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "test-volume"
        harness = r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <sys/mman.h>
#include <zlib.h>
#define CONST const
#define VOID void
#define UINTN uintptr_t
#define UINT8 uint8_t
#define UINT32 uint32_t
#define UINT64 uint64_t
#define CompareMem memcmp
#define EFI_ERROR(x) (x)
static struct { const char *Stage; } mLapis;
static int calc(void *p, size_t n, UINT32 *crc) { *crc = crc32(0,p,n); return 0; }
static struct { int (*CalculateCrc32)(void *,size_t,UINT32 *); } services={calc}, *gBS=&services;
static int ok;
static void locate(UINT64 Start, UINT64 End) {
    ok=0;
""" + source[start:end] + r"""
    ok=Start==0xB9000000ULL && End==0xBE000000ULL;
}
int main(int argc, char **argv) {
    assert(argc==2);
    FILE *f=fopen(argv[1],"rb");
    unsigned char *v=mmap((void*)0xb9000000,0x5000000,PROT_READ|PROT_WRITE,
        MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED_NOREPLACE,-1,0);
    assert(v==(void*)0xb9000000 && f && fread(v,1,0x5000000,f)==0x5000000);
    fclose(f);
    locate(0xb7226000,0xb7fff05c); assert(ok);
    locate(0xb7226000,0xb9000001); assert(!ok);
    v[0x4ffffff]^=1;
    locate(0xb7226000,0xb7fff05c); assert(!ok && !strcmp(mLapis.Stage,"CRC"));
    v[128]^=1;
    locate(0xb7226000,0xb7fff05c); assert(!ok && !strcmp(mLapis.Stage,"NO-TAG"));
    puts("PASS E03: observed FDT range, overlap refusal, CRC corruption and missing tag");
}
"""
        subprocess.run(["cc","-Wall","-Wextra","-Werror","-x","c","-","-lz","-o",exe],
                       input=harness, text=True, check=True)
        subprocess.run([exe, stage / "payload.fat"], check=True)
        local = Path(tmp) / driver.name
        local.write_text(source)
        delta = (root / "firmware/patches/0009-unixnu-lapis-shim-fat.patch").read_text()
        subprocess.run(["patch", "-s", "-R", str(local)], input=delta.split("--- a/package/UniXNUPkg/Library")[0],
                       cwd=tmp, text=True, check=True)
        source = local.read_text()
start = source.index("  // ABL can prefix")
end = source.index("  mRamBase", start)
test = r"""
#define _GNU_SOURCE
#include <assert.h>
#include <sys/mman.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#define CONST const
#define VOID void
#define UINTN uintptr_t
#define UINT8 uint8_t
#define UINT32 uint32_t
#define UINT64 uint64_t
#define CompareMem memcmp
#define ScanMem8(ptr,n,c) memchr(ptr,c,n)
static UINT32 ReadUnaligned32(const void *p) { UINT32 v; memcpy(&v,p,4); return v; }
static UINT64 result;
static struct { const char *Stage; } mLapis;
static void locate(UINT64 Start, UINT64 End) {
    result = 0;
""" + source[start:end] + r"""
    assert(End - Start == 0x5000000);
    result = Start;
}
int main(int argc, char **argv) {
    assert(argc==4);
    uintptr_t base=0xB7226000, size=0x5000000;
    void *map=mmap((void*)base, 0x8000000, PROT_READ|PROT_WRITE,
                  MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED_NOREPLACE,-1,0);
    assert(map==(void*)base);
    unsigned char header[512];
    FILE *fp=fopen(argv[1],"rb");
    assert(fp && fseek(fp,atol(argv[2]),SEEK_SET)==0 && fread(header,1,512,fp)==512);
    fclose(fp);
    FILE *vendor=fopen(argv[3],"rb");
    unsigned char h[4096];
    assert(vendor && fread(h,1,sizeof(h),vendor)==sizeof(h));
    assert(memcmp(h,"VNDRBOOT",8)==0 && ReadUnaligned32(h+12)==4096);
    UINT32 bytes=ReadUnaligned32(h+24);
    assert(bytes>0 && bytes<32*1024*1024);
    assert(fread(map,1,bytes,vendor)==bytes);
    fclose(vendor);
    uintptr_t prefix[]={0, 28361*512, 28361*512-37, 16*1024*1024, bytes};
    for (int i=4;i>=0;i--){
        unsigned char *p=(void*)(base+prefix[i]);
        memcpy(p,header,512);
        uintptr_t end=base+prefix[i]+size;
        locate(base,end); assert(result==(uintptr_t)p);
        locate(base,end+127); assert(result==(uintptr_t)p);
        locate(base,end-1); assert(!result);
        p[128]^=1; locate(base,end); assert(!result); p[128]^=1;
        p[32]^=1; locate(base,end); assert(!result); p[32]^=1;
        p[510]^=1; locate(base,end); assert(!result);
        memset(p,0,512);
    }
    locate(base,base); assert(!result);
    locate(base,0xC0000001); assert(!result);
    locate(0xB6FFFFFF,base+size); assert(!result);
    puts("PASS initrd: vendor_boot_b and 4 prefix layouts, suffix, truncation, bad marker/BPB/signature, bounds");
}
"""
image = stage / "tb520fu-xnu-early01.img"
offset = json.loads(image.with_suffix(".json").read_text())["fat_offset"]
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "test-initrd"
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-x", "c", "-", "-o", exe],
                   input=test, text=True, check=True)
    subprocess.run([exe, image, str(offset), root.parent.parent / "device-dump/boot-chain/vendor_boot_b.img"], check=True)
