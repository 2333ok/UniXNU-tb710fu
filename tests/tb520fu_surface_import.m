// Probe new IOSurface imports for isolated 64-byte transparent runs in opaque BGRA.
#import <Foundation/Foundation.h>
#import <IOSurface/IOSurface.h>
#import <Metal/Metal.h>

enum { Width = 1280, Height = 768, Pitch = Width * 4, Bytes = Pitch * Height };

enum Preparation { Direct, LockOnly, Prefault };

static int probe(id<MTLDevice> device, IOSurfaceRef surface, enum Preparation prep, const char *mode)
{
    if (prep != Direct) {
        if (IOSurfaceLock(surface, kIOSurfaceLockReadOnly, NULL)) return 2;
        volatile const uint8_t *ptr = IOSurfaceGetBaseAddress(surface);
        if (ptr && prep == Prefault) {
            for (size_t i = 0; i < Bytes; i += 4096) (void)ptr[i];
            (void)ptr[Bytes - 1];
        }
        if (IOSurfaceUnlock(surface, kIOSurfaceLockReadOnly, NULL) || !ptr) return 2;
    }
    MTLTextureDescriptor *desc = [MTLTextureDescriptor
        texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:Width height:Height mipmapped:NO];
    desc.storageMode = MTLStorageModeShared;
    desc.usage = MTLTextureUsageShaderRead;
    __attribute__((objc_precise_lifetime)) id<MTLTexture> texture =
        [device newTextureWithDescriptor:desc iosurface:surface plane:0];
    if (!texture || IOSurfaceLock(surface, 0, NULL)) return 2;
    void *base = IOSurfaceGetBaseAddress(surface);
    if (base) memset(base, 0xff, Bytes);
    if (IOSurfaceUnlock(surface, 0, NULL) || !base) return 2;

    if (IOSurfaceLock(surface, kIOSurfaceLockReadOnly, NULL)) return 2;
    const volatile uint32_t *pixels = IOSurfaceGetBaseAddress(surface);
    unsigned bad = 0, runs = 0;
    if (pixels) for (unsigned y = 0; y < Height; ++y) {
        unsigned count = 0;
        for (unsigned x = 0; x < Width; ++x) {
            uint32_t word = pixels[y * Width + x];
            if (word != UINT32_MAX) ++bad;
            if (word == 0) ++count;
            else {
                if (count == 16 && x % 16 == 0) ++runs;
                count = 0;
            }
        }
        if (count == 16) ++runs;
    }
    if (IOSurfaceUnlock(surface, kIOSurfaceLockReadOnly, NULL) || !pixels) return 2;
    const char *labels[] = {"direct", "lock", "prefault"};
    printf("%s %s badPixels=%u zero16=%u\n", mode, labels[prep], bad, runs);
    return bad ? 1 : 0;
}

int main(void)
{
    @autoreleasepool {
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        if (!device) return 2;
        const int modes[] = { kIOSurfaceMapDefaultCache, kIOSurfaceMapWriteCombineCache, kIOSurfaceMapInhibitCache };
        const char *names[] = { "default", "WC", "NC" };
        int result = 0;
        for (unsigned i = 0; i < 3; ++i) for (unsigned j = 0; j < 9; ++j) @autoreleasepool {
            NSDictionary *props = @{
                (id)kIOSurfaceWidth: @(Width), (id)kIOSurfaceHeight: @(Height),
                (id)kIOSurfaceBytesPerElement: @4, (id)kIOSurfaceBytesPerRow: @(Pitch),
                (id)kIOSurfacePixelFormat: @((uint32_t)'BGRA'), (id)kIOSurfaceCacheMode: @(modes[i])
            };
            IOSurfaceRef surface = IOSurfaceCreate((__bridge CFDictionaryRef)props);
            if (!surface) return 2;
            int rc = probe(device, surface, (enum Preparation)(j % 3), names[i]);
            CFRelease(surface);
            if (rc == 2) return 2;
            if (rc) result = 1;
        }
        return result;
    }
}
