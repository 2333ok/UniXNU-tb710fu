#import <Foundation/Foundation.h>
#import <Metal/Metal.h>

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

int main(void) {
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
        return failures != 0;
    }
}
