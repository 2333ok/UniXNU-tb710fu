// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <initializer_list>
#include "../package/Tb710fuInput/Tb710fuPogoPad.h"

static PogoPad pad;
static int buttons, motion, wheel, events;
static uint64_t now;

bool pogo_mouse_submit(uint8_t b, int8_t x, int8_t, int8_t w)
{
    buttons = b;
    motion += x;
    wheel += w;
    ++events;
    return true;
}

static void frame(unsigned count, unsigned x = 0, unsigned y = 0, unsigned click = 0, unsigned id = 0)
{
    uint8_t pay[23] = {};
    pay[1] = 1 + count * 5;
    pay[2] = click;
    for (unsigned i = 0; i < count; ++i) {
        uint8_t *p = pay + 3 + 5 * i;
        p[0] = 1 | ((id + i) << 4);
        p[1] = x;
        p[2] = x >> 8;
        p[3] = y;
        p[4] = y >> 8;
    }
    now += 20000000;
    pogo_pad_frame(pad, pay, pay[1] + 2, now);
    pogo_pad_release(pad, now);
}

int main()
{
    for (unsigned fingers : {1u, 2u}) {
        frame(fingers);
        frame(0);
        assert(buttons == int(fingers));
        pogo_pad_release(pad, now + 19999999);
        assert(buttons == int(fingers));
        pogo_pad_release(pad, now + 20000000);
        assert(buttons == 0);
    }

    frame(2, 0, 0, 1);
    assert(buttons == 0);
    frame(2, 0, 0, 1);
    assert(buttons == 2);
    frame(1, 0, 0, 1);
    assert(buttons == 2);
    frame(0);
    frame(0);
    assert(buttons == 0);

    for (int x = 0; x <= 12; ++x) frame(1, x);
    assert(motion == 8);
    frame(1, 300, 0, 0, 1);
    frame(1, 800, 0, 0, 1);
    assert(motion == 8);
    frame(0);

    frame(2);
    frame(2, 0, 112);
    frame(0);
    assert(wheel == -4 && buttons == 0);
    frame(3);
    frame(3, 0, 336);
    frame(0);
    assert(wheel == -16 && buttons == 0);

    frame(1);
    frame(0);
    assert(buttons == 1);
    pogo_pad_toggle(pad, true);
    pogo_pad_toggle(pad, true);
    assert(buttons == 0 && pad.disabled);
    int before = events;
    frame(1);
    frame(0);
    assert(events == before);
    pogo_pad_toggle(pad, false);
    pogo_pad_toggle(pad, true);
    assert(!pad.disabled);
    frame(1);
    frame(0);
    assert(buttons == 1);
}
