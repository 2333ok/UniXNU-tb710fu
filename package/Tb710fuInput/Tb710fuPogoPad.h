/* SPDX-License-Identifier: BSD-2-Clause-Patent */
#pragma once

struct PogoPad {
    int8_t trackId;
    bool touchHavePrev;
    int32_t touchPrevX;
    int32_t touchPrevY;
    int32_t accX;
    int32_t accY;
    bool scrollValid;
    int32_t scrollPrevY;
    int32_t accScrollY;
    uint8_t btnRaw;
    uint8_t btnRawCount;
    uint8_t btnCommitted;
    bool physClickIsRight;
    uint8_t prevTouchButtons;
    uint8_t prevActiveCount;
    uint8_t tapMaxFingers;
    bool tapMoved;
    bool tapPhysClicked;
    int32_t tapStartX;
    int32_t tapStartY;
    uint64_t tapStartNs;
    uint8_t tapPendingBtn;
    uint64_t tapReleaseNs;
    bool disabled;
    bool toggleHeld;
};

bool pogo_mouse_submit(uint8_t buttons, int8_t dx, int8_t dy, int8_t wheel);

static inline void pogo_pad_toggle(PogoPad &pad, bool held)
{
    if (held && !pad.toggleHeld) {
        if (pad.prevTouchButtons) pogo_mouse_submit(0, 0, 0, 0);
        const bool disabled = !pad.disabled;
        pad = {};
        pad.disabled = disabled;
    }
    pad.toggleHeld = held;
}

static inline void pogo_pad_frame(PogoPad &pad, const uint8_t *pay, int plen, uint64_t now)
{
    if (pad.disabled || plen < 3) return;
    const uint8_t rawButtons = pay[2] & 0x03u;
    const unsigned fingers = (pay[1] > 1u) ? ((unsigned)(pay[1] - 1u) / 5u) : 0u;
    if (fingers <= 4u && (size_t)plen >= 3u + 5u * fingers) {
        int8_t actId[4];
        int32_t actX[4], actY[4];
        unsigned activeCount = 0u;
        for (unsigned f = 0u; f < fingers; ++f) {
            const size_t off = 3u + 5u * f;
            if ((pay[off] & 0x01u) != 0u) {
                actId[activeCount] = (int8_t)((pay[off] >> 4) & 0x0Fu);
                actX[activeCount] = (int32_t)(pay[off + 1u] | (pay[off + 2u] << 8));
                actY[activeCount] = (int32_t)(pay[off + 3u] | (pay[off + 4u] << 8));
                ++activeCount;
            }
        }
        if (rawButtons == pad.btnRaw) {
            if (pad.btnRawCount < 2u) ++pad.btnRawCount;
        } else {
            pad.btnRaw = rawButtons;
            pad.btnRawCount = 1u;
        }
        if (pad.btnRawCount >= 2u && pad.btnCommitted != pad.btnRaw) {
            const uint8_t prevB = pad.btnCommitted;
            pad.btnCommitted = pad.btnRaw;
            if (prevB == 0u && pad.btnCommitted == 1u && activeCount >= 2u)
                pad.physClickIsRight = true;
            else if (pad.btnCommitted == 0u)
                pad.physClickIsRight = false;
        }
        uint8_t outButtons = pad.btnCommitted;
        if (outButtons == 1u && pad.physClickIsRight) outButtons = 2u;
        if (outButtons != 0u) {
            pad.tapPendingBtn = 0u;
            pad.tapReleaseNs = 0u;
        }
        auto abs32 = [](int32_t v) { return v < 0 ? -v : v; };
        if (activeCount > 0u && pad.prevActiveCount == 0u) {
            pad.tapStartNs = now;
            pad.tapMaxFingers = (uint8_t)activeCount;
            pad.tapStartX = actX[0];
            pad.tapStartY = actY[0];
            pad.tapMoved = false;
            pad.tapPhysClicked = (rawButtons != 0u);
        } else if (activeCount > 0u) {
            if (activeCount > pad.tapMaxFingers) pad.tapMaxFingers = (uint8_t)activeCount;
            if (rawButtons != 0u) pad.tapPhysClicked = true;
            if (activeCount == 1u &&
                (abs32(actX[0] - pad.tapStartX) > 95 || abs32(actY[0] - pad.tapStartY) > 95))
                pad.tapMoved = true;
        } else if (activeCount == 0u && pad.prevActiveCount > 0u) {
            const uint64_t ms = (now >= pad.tapStartNs) ? ((now - pad.tapStartNs) / 1000000ull) : 999ull;
            if (!pad.tapMoved && !pad.tapPhysClicked && outButtons == 0u && ms >= 12ull && ms <= 260ull) {
                if (pad.tapMaxFingers == 1u || pad.tapMaxFingers == 2u) {
                    pad.tapPendingBtn = pad.tapMaxFingers;
                    pad.tapReleaseNs = now + 20000000ull;
                }
            }
        }
        pad.prevActiveCount = (uint8_t)activeCount;

        int8_t dx = 0, dy = 0, wheel = 0;
        auto clamp8 = [](int32_t v) -> int8_t { return v > 127 ? 127 : (v < -127 ? -127 : (int8_t)v); };
        if (activeCount == 1u) {
            pad.scrollValid = false;
            pad.accScrollY = 0;
            if (pad.touchHavePrev && pad.trackId == actId[0]) {
                const int32_t rdx = actX[0] - pad.touchPrevX;
                const int32_t rdy = actY[0] - pad.touchPrevY;
                if (abs32(rdx) <= 450 && abs32(rdy) <= 450) {
                    const int32_t sx = pad.accX + rdx * 2;
                    const int32_t sy = pad.accY + rdy * 2;
                    const int32_t ox = sx / 3;
                    const int32_t oy = sy / 3;
                    pad.accX = sx - ox * 3;
                    pad.accY = sy - oy * 3;
                    dx = clamp8(ox);
                    dy = clamp8(oy);
                } else {
                    pad.accX = pad.accY = 0;
                }
            } else {
                pad.accX = pad.accY = 0;
            }
            pad.trackId = actId[0];
            pad.touchPrevX = actX[0];
            pad.touchPrevY = actY[0];
            pad.touchHavePrev = true;
        } else if (activeCount >= 2u) {
            pad.touchHavePrev = false;
            pad.accX = pad.accY = 0;
            const int32_t midY = (actY[0] + actY[1]) / 2;
            if (pad.scrollValid) {
                const int32_t dsy = midY - pad.scrollPrevY;
                if (abs32(dsy) <= 450) {
                    pad.accScrollY += dsy;
                    int32_t ticks = 0;
                    while (pad.accScrollY >= 28) { --ticks; pad.accScrollY -= 28; }
                    while (pad.accScrollY <= -28) { ++ticks; pad.accScrollY += 28; }
                    if (ticks != 0) { pad.tapMoved = true; wheel = clamp8(ticks); }
                }
            } else {
                pad.accScrollY = 0;
            }
            pad.scrollPrevY = midY;
            pad.scrollValid = true;
        } else {
            pad.touchHavePrev = false;
            pad.trackId = -1;
            pad.accX = pad.accY = 0;
            pad.scrollValid = false;
            pad.accScrollY = 0;
        }
        const uint8_t finalBtn = outButtons ? outButtons : pad.tapPendingBtn;
        if (finalBtn != pad.prevTouchButtons || dx != 0 || dy != 0 || wheel != 0) {
            pad.prevTouchButtons = finalBtn;
            pogo_mouse_submit(finalBtn, dx, dy, wheel);
        }
    }
}

static inline void pogo_pad_release(PogoPad &pad, uint64_t now)
{
    if (pad.tapPendingBtn != 0u && now >= pad.tapReleaseNs) {
        pad.tapPendingBtn = 0u;
        pad.tapReleaseNs = 0u;
        uint8_t outBtn = pad.btnCommitted;
        if (outBtn == 1u && pad.physClickIsRight) outBtn = 2u;
        if (outBtn != pad.prevTouchButtons) {
            pad.prevTouchButtons = outBtn;
            pogo_mouse_submit(outBtn, 0, 0, 0);
        }
    }
}
