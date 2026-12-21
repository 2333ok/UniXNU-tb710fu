// SPDX-License-Identifier: BSD-2-Clause-Patent
#include "VtWire.h"
#include <cassert>
#include <cstdio>
#include <vector>

using namespace vtwire;

static void check(uint32_t size, unsigned expectedParts, unsigned reject = 0) {
    uint8_t session[16] = {1}, uuid[16] = {2}, message[MaxGuestMessage];
    std::vector<uint8_t> sample(size), decoded;
    for (unsigned i = 0; i < size; ++i) sample[i] = i % 251;
    unsigned part = 0;
    const int32_t error = size ? 0 : -12911;
    const bool sent = sendEncodedSample(message, session, 103, 42, uuid, error, sample.data(), size,
        [&](const uint8_t *bytes, uint32_t length) {
            ++part;
            assert(length <= 16384);
            Header h;
            assert(header(bytes, length, h) && h.type == cc("Eemt"));
            assert(!memcmp(h.uuid, session, 16));
            assert(h.flags == (part == expectedParts ? FlagHostRequest : 0x10u));
            assert(h.request == (part == expectedParts ? 103u : 0u));
            int64_t frame;
            int32_t status, flags;
            Param id, data;
            assert(paramS64(bytes, length, cc(",frm"), frame) == (part == 1));
            if (part == 1) {
                assert(frame == 42);
                assert(paramS32(bytes, length, cc(",err"), status) && status == error);
                assert(paramS32(bytes, length, cc(",efl"), flags) && flags == (error ? 3 : 1));
                assert(param(bytes, length, cc(",uui"), id) && id.size == 16 && !memcmp(id.value, uuid, 16));
            }
            assert(param(bytes, length, cc(",sbf"), data) == (size != 0));
            if (size) {
                assert(data.type == cc("=sbf"));
                decoded.insert(decoded.end(), data.value, data.value + data.size);
            }
            return part != reject;
        });
    assert(sent == !reject);
    assert(part == (reject ? reject : expectedParts));
    if (sent) assert(decoded == sample);
}

int main() {
    check(0, 1);           // FrameDropped
    check(16224, 1);       // 16 KiB less the first message's 160-byte envelope
    check(16225, 2);
    check(35683, 3);       // largest H.264 packet in the lapis 640x360 clip
    check(35683, 3, 2);    // failed continuation must not be followed by a final request
    check(35683, 3, 3);
    puts("PASS: VideoToolbox encoded sample fragmentation");
}
