// Run on lapis with osascript -l JavaScript < tests/tb520fu_metal.js
ObjC.import('Metal')

const device = $.MTLCreateSystemDefaultDevice()
const queue = device.newCommandQueue
const error = Ref()
const source = [
    '#include <metal_stdlib>',
    'using namespace metal;',
    'kernel void pattern(device uint* dst [[buffer(0)]], uint i [[thread_position_in_grid]]) {',
    '    dst[i] = i * 17u + 35u;',
    '}',
    'vertex float4 vs(uint i [[vertex_id]]) {',
    '    float2 a[3] = {float2(-1,-1), float2(3,-1), float2(-1,3)};',
    '    return float4(a[i],0,1);',
    '}',
    'fragment float4 fs() { return float4(1,0,0,1); }'
].join('\n')
const lib = device.newLibraryWithSourceOptionsError($(source), $.MTLCompileOptions.alloc.init, error)
if (lib.isNil()) throw Error(ObjC.unwrap(error[0].localizedDescription))

function submit(cmd, encoder) {
    encoder.endEncoding
    cmd.commit
    cmd.waitUntilCompleted
    if (Number(cmd.status) !== 4) throw Error('command buffer status ' + cmd.status)
}

function compute(count, useThreads) {
    const pipe = device.newComputePipelineStateWithFunctionError(lib.newFunctionWithName('pattern'), error)
    if (pipe.isNil()) throw Error(ObjC.unwrap(error[0].localizedDescription))
    const output = device.newBufferWithLengthOptions(4 * count, 0)
    for (let n = 0; n < 32; n++) {
        const cmd = queue.commandBuffer
        const enc = cmd.computeCommandEncoder
        enc.setComputePipelineState(pipe)
        enc['setBuffer:offset:atIndex:'](output, 0, 0)
        if (useThreads) {
            enc.dispatchThreadsThreadsPerThreadgroup($.MTLSizeMake(count, 1, 1), $.MTLSizeMake(128, 1, 1))
        } else {
            enc.dispatchThreadgroupsThreadsPerThreadgroup($.MTLSizeMake(count / 64, 1, 1), $.MTLSizeMake(64, 1, 1))
        }
        submit(cmd, enc)
    }
    const bytes = output.contents
    for (let i = 0; i < count; i += count === 4096 ? 13 : 1023) {
        const value = i * 17 + 35
        for (let k = 0; k < 4; k++) {
            if ((bytes[4 * i + k] & 255) !== ((value >>> (8 * k)) & 255))
                throw Error('mismatch at element ' + i)
        }
    }
}

function texture(upload, shared) {
    const size = 512 * 512 * 4
    const region = $.MTLRegionMake2D(0, 0, 512, 512)
    const td = $.MTLTextureDescriptor.texture2DDescriptorWithPixelFormatWidthHeightMipmapped(80, 512, 512, false)
    td.usage = 5
    td.storageMode = 0
    const output = device.newBufferWithLengthOptions(size, 0)
    const tex = shared ? output.newTextureWithDescriptorOffsetBytesPerRow(td, 0, 2048) : device.newTextureWithDescriptor(td)
    if (upload) {
        const input = device.newBufferWithLengthOptions(size, 0)
        const cmd = queue.commandBuffer
        const enc = cmd.blitCommandEncoder
        enc.fillBufferRangeValue(input, $.NSMakeRange(0, size), 93)
        submit(cmd, enc)
        if (Number(input.contents[0]) !== 93 || Number(input.contents[1024]) !== 93) throw Error('buffer fill')
        tex.replaceRegionMipmapLevelWithBytesBytesPerRow(region, 0, input.contents, 2048)
    } else {
        const desc = $.MTLRenderPipelineDescriptor.alloc.init
        desc.vertexFunction = lib.newFunctionWithName('vs')
        desc.fragmentFunction = lib.newFunctionWithName('fs')
        desc.colorAttachments.objectAtIndexedSubscript(0).pixelFormat = 80
        const pipe = device.newRenderPipelineStateWithDescriptorError(desc, error)
        if (pipe.isNil()) throw Error(ObjC.unwrap(error[0].localizedDescription))
        const pass = $.MTLRenderPassDescriptor.renderPassDescriptor
        const a = pass.colorAttachments.objectAtIndexedSubscript(0)
        a.clearColor = $.MTLClearColorMake(0, 1, 0, 1)
        a.texture = tex
        a.loadAction = 2
        a.storeAction = 1
        for (let n = 0; n < 16; n++) {
            const cmd = queue.commandBuffer
            const enc = cmd.renderCommandEncoderWithDescriptor(pass)
            enc.setRenderPipelineState(pipe)
            enc.drawPrimitivesVertexStartVertexCount(3, 0, 3)
            submit(cmd, enc)
        }
    }
    if (!shared) tex.getBytesBytesPerRowFromRegionMipmapLevel(output.contents, 2048, region, 0)
    const bytes = output.contents
    const expected = upload ? [93, 93, 93, 93] : [0, 0, 255, 255]
    for (let i = 0; i < size / 4; i += 257) {
        for (let k = 0; k < 4; k++) {
            if ((bytes[i * 4 + k] & 255) !== expected[k])
                throw Error('pixel ' + i + ', BGRA channel ' + k + ' = ' + bytes[i * 4 + k])
        }
    }
}

console.log(ObjC.unwrap(device.name))
let failures = 0
function check(name, test) {
    try {
        test()
        console.log('PASS ' + name)
    } catch (e) {
        failures++
        console.log('FAIL ' + name + ': ' + e.message)
    }
}
check('large groups', () => compute(1048576, false))
check('small groups', () => compute(4096, false))
check('dispatchThreads', () => compute(4096, true))
check('upload readback', () => texture(true, false))
check('render readback', () => texture(false, false))
check('buffer-backed render', () => texture(false, true))
if (failures) throw Error(failures + ' Metal checks failed')
