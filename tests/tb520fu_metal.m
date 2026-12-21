#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <time.h>

static NSString *const source =
    @"#include <metal_stdlib>\n"
     "using namespace metal;\n"
     "kernel void pattern(device uint* dst [[buffer(0)]], uint i [[thread_position_in_grid]]) {"
     "    dst[i] = i * 17u + 35u;"
     "}"
     "vertex float4 vs(uint i [[vertex_id]]) {"
     "    float2 a[3] = {float2(-1,-1), float2(3,-1), float2(-1,3)};"
     "    return float4(a[i],0,1);"
     "}"
     "fragment float4 fs() { return float4(1,0,0,1); }";

static BOOL submit(id<MTLCommandBuffer> cmd, id<MTLCommandEncoder> encoder, int iteration) {
    if (!encoder) {
        NSLog(@"No encoder at iteration %d", iteration);
        return NO;
    }
    [encoder endEncoding];
    [cmd commit];
    [cmd waitUntilCompleted];
    if (cmd.status == MTLCommandBufferStatusCompleted && !cmd.error) return YES;
    NSLog(@"Iteration %d status %lu %@", iteration, (unsigned long)cmd.status, cmd.error);
    return NO;
}

static BOOL compute(id<MTLCommandQueue> queue, id<MTLLibrary> lib, NSUInteger count, BOOL threads) {
    NSError *error = nil;
    id<MTLComputePipelineState> pipe = [queue.device
        newComputePipelineStateWithFunction:[lib newFunctionWithName:@"pattern"] error:&error];
    if (!pipe) {
        NSLog(@"Compute pipeline %@", error);
        return NO;
    }
    __attribute__((objc_precise_lifetime)) id<MTLBuffer> output = [queue.device newBufferWithLength:count * 4 options:MTLResourceStorageModeShared];
    uint32_t *words = output.contents;
    if (!words) return NO;
    for (int n = 0; n < 32; n++) @autoreleasepool {
        memset(words, 0xa5, count * 4);
        id<MTLCommandBuffer> cmd = queue.commandBuffer;
        id<MTLComputeCommandEncoder> enc = cmd.computeCommandEncoder;
        [enc setComputePipelineState:pipe];
        [enc setBuffer:output offset:0 atIndex:0];
        if (threads)
            [enc dispatchThreads:MTLSizeMake(count, 1, 1) threadsPerThreadgroup:MTLSizeMake(128, 1, 1)];
        else
            [enc dispatchThreadgroups:MTLSizeMake(count / 64, 1, 1) threadsPerThreadgroup:MTLSizeMake(64, 1, 1)];
        if (!submit(cmd, enc, n)) return NO;
        for (NSUInteger i = 0; i < count; i++) {
            uint32_t expected = (uint32_t)i * 17u + 35u;
            if (words[i] != expected) {
                NSLog(@"Iteration %d element %lu got %u expected %u", n, (unsigned long)i, words[i], expected);
                return NO;
            }
        }
    }
    return YES;
}

static BOOL texture(id<MTLCommandQueue> queue, id<MTLLibrary> lib, BOOL upload, BOOL backed) {
    enum { side = 512, pitch = side * 4, size = pitch * side };
    MTLRegion region = MTLRegionMake2D(0, 0, side, side);
    MTLTextureDescriptor *td = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm
        width:side height:side mipmapped:NO];
    td.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
    td.storageMode = MTLStorageModeShared;
    __attribute__((objc_precise_lifetime)) id<MTLBuffer> output = [queue.device newBufferWithLength:size options:MTLResourceStorageModeShared];
    if (!output.contents) return NO;
    memset(output.contents, 0xa5, size);
    id<MTLTexture> tex = backed ? [output newTextureWithDescriptor:td offset:0 bytesPerRow:pitch]
                                : [queue.device newTextureWithDescriptor:td];
    if (!tex) return NO;
    if (upload) {
        id<MTLBuffer> input = [queue.device newBufferWithLength:size options:MTLResourceStorageModeShared];
        if (!input.contents) return NO;
        id<MTLCommandBuffer> cmd = queue.commandBuffer;
        id<MTLBlitCommandEncoder> enc = cmd.blitCommandEncoder;
        [enc fillBuffer:input range:NSMakeRange(0, size) value:93];
        if (!submit(cmd, enc, 0)) return NO;
        const uint8_t *bytes = input.contents;
        for (NSUInteger i = 0; i < size; i++) {
            if (bytes[i] != 93) {
                NSLog(@"Buffer fill failed at byte %lu", (unsigned long)i);
                return NO;
            }
        }
        [tex replaceRegion:region mipmapLevel:0 withBytes:input.contents bytesPerRow:pitch];
    } else {
        MTLRenderPipelineDescriptor *desc = [MTLRenderPipelineDescriptor new];
        desc.vertexFunction = [lib newFunctionWithName:@"vs"];
        desc.fragmentFunction = [lib newFunctionWithName:@"fs"];
        desc.colorAttachments[0].pixelFormat = td.pixelFormat;
        NSError *error = nil;
        id<MTLRenderPipelineState> pipe = [queue.device newRenderPipelineStateWithDescriptor:desc error:&error];
        if (!pipe) {
            NSLog(@"Render pipeline %@", error);
            return NO;
        }
        MTLRenderPassDescriptor *pass = [MTLRenderPassDescriptor renderPassDescriptor];
        MTLRenderPassColorAttachmentDescriptor *a = pass.colorAttachments[0];
        a.texture = tex;
        a.clearColor = MTLClearColorMake(0, 1, 0, 1);
        a.loadAction = MTLLoadActionClear;
        a.storeAction = MTLStoreActionStore;
        for (int n = 0; n < 16; n++) @autoreleasepool {
            id<MTLCommandBuffer> cmd = queue.commandBuffer;
            id<MTLRenderCommandEncoder> enc = [cmd renderCommandEncoderWithDescriptor:pass];
            [enc setRenderPipelineState:pipe];
            [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
            if (!submit(cmd, enc, n)) return NO;
        }
    }
    if (!backed) [tex getBytes:output.contents bytesPerRow:pitch fromRegion:region mipmapLevel:0];
    const uint32_t *pixels = output.contents;
    const uint32_t expected = upload ? 0x5d5d5d5d : 0xffff0000;
    for (NSUInteger i = 0; i < side * side; i++) {
        if (pixels[i] != expected) {
            NSLog(@"Pixel %lu got %08x expected %08x", (unsigned long)i, pixels[i], expected);
            return NO;
        }
    }
    return YES;
}

static int check(const char *name, BOOL passed) {
    printf("%s %s\n", passed ? "PASS" : "FAIL", name);
    return !passed;
}

static BOOL stress(id<MTLCommandQueue> queue, id<MTLLibrary> lib, int seconds) {
    NSString *kernel =
        @"#include <metal_stdlib>\n"
         "using namespace metal;\n"
         "kernel void mixBits(device uint* data [[buffer(0)]], uint i [[thread_position_in_grid]]) {"
         "    uint x = data[i];"
         "    for (uint j = 0; j < 64; ++j) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; }"
         "    data[i] = x;"
         "}";
    NSError *error = nil;
    id<MTLLibrary> shaders = [queue.device newLibraryWithSource:kernel options:nil error:&error];
    if (!shaders) {
        NSLog(@"Stress shader %@", error);
        return NO;
    }
    id<MTLComputePipelineState> pipe = [queue.device
        newComputePipelineStateWithFunction:[shaders newFunctionWithName:@"mixBits"] error:&error];
    if (!pipe) {
        NSLog(@"Stress pipeline %@", error);
        return NO;
    }
    enum { count = 1048576, passes = 8 };
    id<MTLBuffer> data = [queue.device newBufferWithLength:count * 4 options:MTLResourceStorageModeShared];
    uint32_t *words = data.contents;
    if (!words) return NO;
    const uint64_t start = clock_gettime_nsec_np(CLOCK_MONOTONIC);
    int rounds = 0, elapsed = 0, nextReport = 60;
    do @autoreleasepool {
        uint32_t seed = (uint32_t)rounds + 1;
        for (unsigned i = 0; i < count; i++) words[i] = seed + i;
        for (int n = 0; n < passes; n++) {
            id<MTLCommandBuffer> cmd = queue.commandBuffer;
            id<MTLComputeCommandEncoder> enc = cmd.computeCommandEncoder;
            [enc setComputePipelineState:pipe];
            [enc setBuffer:data offset:0 atIndex:0];
            [enc dispatchThreads:MTLSizeMake(count, 1, 1) threadsPerThreadgroup:MTLSizeMake(128, 1, 1)];
            if (!submit(cmd, enc, n)) return NO;
        }
        for (unsigned i = rounds % 1024; i < count; i += 1024) {
            uint32_t x = seed + i;
            for (int j = 0; j < 64 * passes; j++) {
                x ^= x << 13;
                x ^= x >> 17;
                x ^= x << 5;
            }
            if (words[i] != x) {
                NSLog(@"Round %d element %u got %u expected %u", rounds, i, words[i], x);
                return NO;
            }
        }
        if (!compute(queue, lib, 4096, NO) || !texture(queue, lib, YES, NO) ||
            !texture(queue, lib, NO, NO) || !texture(queue, lib, NO, YES)) return NO;
        rounds++;
        elapsed = (int)((clock_gettime_nsec_np(CLOCK_MONOTONIC) - start) / 1000000000);
        if (elapsed >= nextReport || elapsed >= seconds) {
            printf("%d s, %d rounds, %d dispatches, %d draws\n", elapsed, rounds,
                   rounds * (passes + 32), rounds * 32);
            fflush(stdout);
            nextReport += 60;
        }
    } while (elapsed < seconds);
    return YES;
}

int main(int argc, const char *argv[]) {
    int seconds = argc == 3 ? atoi(argv[2]) : 0;
    if (argc != 1 && (argc != 3 || strcmp(argv[1], "--stress") || seconds <= 0)) {
        fprintf(stderr, "usage: tb520fu-metal [--stress seconds]\n");
        return 1;
    }
    @autoreleasepool {
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        id<MTLCommandQueue> queue = device.newCommandQueue;
        NSError *error = nil;
        id<MTLLibrary> lib = [device newLibraryWithSource:source options:[MTLCompileOptions new] error:&error];
        if (!queue || !lib) {
            NSLog(@"Metal setup failed %@ %@", device, error);
            return 1;
        }
        NSLog(@"%@", device.name);
        int failures = check("large groups", compute(queue, lib, 1048576, NO));
        failures += check("small groups", compute(queue, lib, 4096, NO));
        failures += check("dispatchThreads", compute(queue, lib, 4096, YES));
        failures += check("upload readback", texture(queue, lib, YES, NO));
        failures += check("render readback", texture(queue, lib, NO, NO));
        failures += check("buffer-backed render", texture(queue, lib, NO, YES));
        if (!failures && seconds) failures += check("stress", stress(queue, lib, seconds));
        return failures != 0;
    }
}
