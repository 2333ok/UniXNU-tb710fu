/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* TB520FU (lapis) Original 3-pin Pogo Keyboard & Touchpad (QUP2_SE2 UART + owb_ppp).
 *
 * Verified hardware facts from TB520FU device-dump/devicetree/dt-base.tar.gz,
 * lenovo_keyboard.ko, liblenovo_keyboard.so, gcc-pineapple.ko, pinctrl-pineapple.ko:
 *   - QUP2_SE2 (0x00888000, size 0x4000), 921600 baud 8N1 half-duplex
 *   - GCC wrap2 vote reg 0x52010: BIT(0) core (0x23294), BIT(1) s_ahb (0x23290),
 *     BIT(2) m_ahb (0x2328c), BIT(3) core_2x (0x232a4), BIT(6) s2 (0x1e274)
 *   - GCC gcc_qupv3_wrap2_s2_clk_src: cmd_rcgr 0x1e280, dfs 0x1e294
 *   - GPIO10 = TX (qup2_se2_l2, mux 1, pull-up), GPIO11 = RX (qup2_se2_l3, mux 1, no-pull)
 *   - GPIO198 = plug-gpios (0=attached, 1=detached), GPIO173 = power-en-gpios (1=on, 0=off, 30ms)
 *   - GPIO119 = tx-en-gpios (1=TX + 450 us delay, 0=RX), GPIO171 = uart-wake-gpios
 *   - owb_ppp framing: 7E FF [seed] [scrambled...] [crc8] 7E
 */
#ifndef TB710FU_POGO_H
#define TB710FU_POGO_H

#include <stdint.h>
#include <stddef.h>
#include <string.h>

#define TB710FU_POGO_PPP_FLAG1          0x7Eu
#define TB710FU_POGO_PPP_FLAG2          0xFFu
#define TB710FU_POGO_PPP_ESC            0x7Du
#define TB710FU_POGO_PPP_FLAG1_ESC      0x5Eu
#define TB710FU_POGO_PPP_ESC_ESC        0x5Du

#define TB710FU_POGO_EVT_KEYPRESS       0x11u
#define TB710FU_POGO_EVT_MMKEY          0x12u
#define TB710FU_POGO_EVT_TOUCH          0x13u
#define TB710FU_POGO_EVT_KB_DISABLE_STS 0x14u
#define TB710FU_POGO_EVT_SYNC_UPLINK    0x16u

/* TB520FU QUP2_SE2 & GPIO hardware definitions */
#define LAPIS_POGO_SE_BASE              UINT64_C(0x00888000)
#define LAPIS_POGO_SE_BYTES             0x4000u
#define LAPIS_POGO_GCC_VOTE_REG         0x52010u
#define LAPIS_POGO_GCC_VOTE_MASK        0x0000004Fu /* bits 0..3 (wrap2) + bit 6 (s2) */
#define LAPIS_POGO_GCC_S2_CBCR          0x1E274u
#define LAPIS_POGO_GCC_S2_RCG_CMD       0x1E280u
#define LAPIS_POGO_GCC_S2_RCG_DFS       0x1E294u
#define LAPIS_POGO_GCC_CORE_CBCR        0x23294u
#define LAPIS_POGO_GCC_SAHB_CBCR        0x23290u
#define LAPIS_POGO_GCC_MAHB_CBCR        0x2328Cu
#define LAPIS_POGO_GCC_CORE2X_CBCR      0x232A4u

#define LAPIS_GPIO_POGO_TX              10u
#define LAPIS_GPIO_POGO_RX              11u
#define LAPIS_FUNC_QUP2_SE2             1u
#define LAPIS_GPIO_POGO_PLUG            198u
#define LAPIS_GPIO_POGO_POWER_EN        173u
#define LAPIS_GPIO_POGO_TX_EN           119u
#define LAPIS_GPIO_POGO_WAKE            171u
#define LAPIS_GPIO_POGO_PUPD            180u
#define LAPIS_GPIO_POGO_LID             200u
#define LAPIS_GENI_IOS                  0x908u

/* Additional QUPv3 GENI UART register offsets (qcom_geni_serial.c / geni-se.h) */
#define LAPIS_GENI_OUTPUT_CTRL          0x024u
#define LAPIS_GENI_CGC_CTRL             0x028u
#define LAPIS_GENI_STATUS               0x040u
#define LAPIS_GENI_BYTE_GRAN            0x254u
#define LAPIS_GENI_GSI_EVENT_EN         0xE18u
#define LAPIS_GENI_SE_IRQ_EN            0xE1Cu
#define LAPIS_GENI_DMA_GENERAL_CFG      0xE30u
#define LAPIS_GENI_S_PARAM_RFR_OPEN     (1u << 7)
#define LAPIS_GENI_S_CMD_ACTIVE         (1u << 12)
#define TB710FU_GENI_UART_LOOPBACK_CFG  0x22Cu
#define TB710FU_GENI_UART_IO_MACRO_CTRL 0x240u
#define TB710FU_GENI_UART_TX_TRANS_CFG  0x25Cu
#define TB710FU_GENI_UART_TX_WORD_LEN   0x268u
#define TB710FU_GENI_UART_TX_STOP_LEN   0x26Cu
#define TB710FU_GENI_UART_TX_TRANS_LEN  0x270u
#define TB710FU_GENI_UART_RX_TRANS_CFG  0x280u
#define TB710FU_GENI_UART_RX_WORD_LEN   0x28Cu
#define TB710FU_GENI_UART_RX_STALE_CNT  0x294u
#define TB710FU_GENI_UART_TX_PARITY_CFG 0x2A4u
#define TB710FU_GENI_UART_RX_PARITY_CFG 0x2A8u
#define TB710FU_GENI_UART_MANUAL_RFR    0x2ACu
#define TB710FU_GENI_S_CMD0             0x630u
#define TB710FU_GENI_S_CMD_CTRL         0x634u

#define TB710FU_GENI_PROTO_UART         2u
#define TB710FU_GENI_UART_CTS_MASK      (1u << 1)
#define TB710FU_GENI_UART_MANUAL_RFR_EN (1u << 31)
#define TB710FU_GENI_UART_RFR_READY     (1u << 0)
#define TB710FU_GENI_UART_RFR_NOT_READY (1u << 1)
#define TB710FU_GENI_UART_START_TX      (1u << 27)
#define TB710FU_GENI_UART_START_READ    (1u << 27)
#define TB710FU_GENI_S_CMD_ABORT        (1u << 1)
#define TB710FU_GENI_S_CMD_DONE         (1u << 0)
#define TB710FU_GENI_S_CMD_ABORT_DONE   (1u << 5)

static const uint8_t kOwbKeyDict[64] = {
    0xB8, 0x02, 0xD9, 0x57, 0xC6, 0x48, 0xC2, 0x13, 0xD7, 0xA6, 0x30, 0xBF, 0x40, 0xD3, 0x07, 0xCE,
    0xC3, 0xAB, 0xFA, 0x51, 0x62, 0x18, 0xBD, 0x84, 0x7D, 0xCA, 0xE0, 0xCF, 0xF2, 0xAC, 0xBC, 0x12,
    0xF5, 0x14, 0xD0, 0x72, 0xDC, 0x1A, 0x50, 0x00, 0x00, 0x32, 0xD1, 0x7B, 0x33, 0xB6, 0x10, 0xDD,
    0x6A, 0x21, 0xEB, 0x7E, 0x52, 0x5B, 0x3D, 0x9F, 0x85, 0xCB, 0x1F, 0x66, 0x73, 0x96, 0xA1, 0x60,
};

struct LapisPad {
    int count, x, y, remainder;
    uint8_t buttons;
    int originX, originY, peak;
    uint8_t arrow;
    bool blocked;
};

struct PadReport {
    int8_t dx, dy, wheel;
    bool send;
    uint8_t arrow;
};

static inline PadReport lapis_pad(LapisPad &p, const uint8_t *pay, int len)
{
    PadReport r{};
    int n=0, x=0, y=0;
    const uint8_t buttons=pay[2]&3u;
    for (int off=3; off+4<len && off+4<2+pay[1]; off+=5) {
        if (!(pay[off]&1)) continue;
        x+=pay[off+1] | (pay[off+2]<<8);
        y+=pay[off+3] | (pay[off+4]<<8);
        ++n;
    }
    if (n==0) {
        if (p.peak==3 && !p.blocked && !buttons) r.arrow=p.arrow;
        p.peak=0;
        p.blocked=false;
        p.arrow=0;
    } else {
        if (n>p.peak) p.peak=n;
        if (buttons || p.buttons) p.blocked=true;
        if (n==3 && p.count!=3) {
            p.originX=x;
            p.originY=y;
            p.arrow=0;
        }
        if (n==3 && !p.arrow) {
            const int sx=x-p.originX, sy=y-p.originY;
            const int ax=sx<0?-sx:sx, ay=sy<0?-sy:sy;
            // 300 units per contact. Swipe left reveals the space on the right.
            if (ax>=900 && ax>ay*2) p.arrow=sx<0?0x4f:0x50;
            if (ay>=900 && ay>ax*2) p.arrow=sy<0?0x52:0x51;
        }
    }
    if (n!=p.count || p.peak>=3) {
        p.remainder=0;
    } else if (n==1) {
        int dx=(x-p.x)/2, dy=(y-p.y)/2;
        r.dx=dx>127?127:dx< -127?-127:dx;
        r.dy=dy>127?127:dy< -127?-127:dy;
    } else if (n==2) {
        // Sum of both Y coordinates preserves half-unit centroid movements.
        const int delta=p.remainder+p.y-y;
        const int steps=delta/16;
        p.remainder=delta%16;
        r.wheel=steps>127?127:steps< -127?-127:steps;
    }
    r.send=buttons!=p.buttons || r.dx || r.dy || r.wheel;
    p.buttons=buttons;
    p.count=n;
    p.x=x;
    p.y=y;
    return r;
}

struct tb710fu_pogo_state {
    Region se7;
    Region txPin;
    Region rxPin;
    Region plugPin;
    Region powerEnPin;
    Region txEnPin;
    Region wakePin;
    Region pupdPin;
    Region lidPin;
    bool mapped;
    bool uartReady;
    bool attached;
    bool txActive;
    uint32_t txSeq;
    uint8_t rxRaw[512];
    size_t rxRawLen;
    LapisPad pad;
    uint32_t rxFrames;
    uint32_t rxErrors;
    uint32_t txFrames;
};

static inline void pogo_tlmm_cfg(Region pin, uint32_t cfg)
{
    const uint32_t cur = rd32(pin, 0x0000u);
    if ((cur & (1u << 11)) != 0u) {
        cfg |= (1u << 12); /* EGPIO_ENABLE=1: claim pin for APPS TLMM (pinctrl-msm.c) */
    }
    wr32(pin, 0x0000u, cfg);
}

static inline void pogo_power_set(struct tb710fu_pogo_state *st, bool on)
{
    if (st->powerEnPin.va == 0u) return;
    wr32(st->powerEnPin, 0x0004u, on ? 2u : 0u);
    IOSleep(30);
}

static inline void pogo_txen_set(struct tb710fu_pogo_state *st, bool tx)
{
    if (st->txEnPin.va == 0u) return;
    wr32(st->txEnPin, 0x0004u, tx ? 2u : 0u);
    if (tx) IODelay(450);
}

static inline size_t pogo_ppp_encode(const uint8_t *payload, size_t len, uint8_t seed,
                                     uint8_t *out, size_t outCap)
{
    if (!payload || !out || len == 0u || len > 128u || outCap < (len * 2u + 8u)) return 0u;
    size_t pos = 0u;
    uint8_t crc = 0u;
    out[pos++] = TB710FU_POGO_PPP_FLAG1;
    out[pos++] = TB710FU_POGO_PPP_FLAG1;
    out[pos++] = TB710FU_POGO_PPP_FLAG2;

    auto emit_esc = [&](uint8_t b) {
        if (b == TB710FU_POGO_PPP_FLAG1) {
            out[pos++] = TB710FU_POGO_PPP_ESC;
            out[pos++] = TB710FU_POGO_PPP_FLAG1_ESC;
            crc = (uint8_t)(crc + TB710FU_POGO_PPP_ESC + TB710FU_POGO_PPP_FLAG1_ESC);
        } else if (b == TB710FU_POGO_PPP_ESC) {
            out[pos++] = TB710FU_POGO_PPP_ESC;
            out[pos++] = TB710FU_POGO_PPP_ESC_ESC;
            crc = (uint8_t)(crc + TB710FU_POGO_PPP_ESC + TB710FU_POGO_PPP_ESC_ESC);
        } else {
            out[pos++] = b;
            crc = (uint8_t)(crc + b);
        }
    };

    seed &= 0x7Fu;
    emit_esc(seed);
    for (size_t i = 0u; i < len; ++i) {
        emit_esc((uint8_t)(payload[i] ^ kOwbKeyDict[(seed + i) % 64u]));
    }
    if (crc == TB710FU_POGO_PPP_FLAG1) {
        out[pos++] = TB710FU_POGO_PPP_ESC;
        out[pos++] = TB710FU_POGO_PPP_FLAG1_ESC;
    } else if (crc == TB710FU_POGO_PPP_ESC) {
        out[pos++] = TB710FU_POGO_PPP_ESC;
        out[pos++] = TB710FU_POGO_PPP_ESC_ESC;
    } else {
        out[pos++] = crc;
    }
    out[pos++] = TB710FU_POGO_PPP_FLAG1;
    return pos;
}

static inline int pogo_ppp_decode_frame(const uint8_t *frame, size_t len,
                                        uint8_t *outPayload, size_t outCap)
{
    if (!frame || !outPayload || len <= 5u) return -1;
    size_t head = 0u;
    while (head + 2u < len) {
        if (frame[head] == TB710FU_POGO_PPP_FLAG1 && frame[head + 1u] == TB710FU_POGO_PPP_FLAG2)
            break;
        ++head;
    }
    if (head + 2u >= len) return -1;
    head += 2u;

    size_t endFlag = head;
    while (endFlag < len && frame[endFlag] != TB710FU_POGO_PPP_FLAG1) ++endFlag;
    if (endFlag >= len || endFlag <= head + 1u) return -1;

    uint8_t crcCal = 0u;
    size_t tail = 0u;
    if (frame[endFlag - 1u] == TB710FU_POGO_PPP_ESC) return -1;
    if (endFlag >= head + 2u && frame[endFlag - 2u] == TB710FU_POGO_PPP_ESC) {
        if (frame[endFlag - 1u] == TB710FU_POGO_PPP_FLAG1_ESC) crcCal = TB710FU_POGO_PPP_FLAG1;
        else if (frame[endFlag - 1u] == TB710FU_POGO_PPP_ESC_ESC) crcCal = TB710FU_POGO_PPP_ESC;
        else return -1;
        tail = endFlag - 2u;
    } else {
        crcCal = frame[endFlag - 1u];
        tail = endFlag - 1u;
    }
    if (tail <= head) return -1;

    uint8_t raw[256];
    size_t rawLen = 0u;
    uint8_t crcSum = 0u;
    for (size_t i = head; i < tail;) {
        if (rawLen >= sizeof(raw)) return -1;
        if (frame[i] == TB710FU_POGO_PPP_ESC) {
            if (i + 1u >= tail) return -1;
            if (frame[i + 1u] == TB710FU_POGO_PPP_FLAG1_ESC) {
                raw[rawLen++] = TB710FU_POGO_PPP_FLAG1;
                crcSum = (uint8_t)(crcSum + TB710FU_POGO_PPP_ESC + TB710FU_POGO_PPP_FLAG1_ESC);
            } else if (frame[i + 1u] == TB710FU_POGO_PPP_ESC_ESC) {
                raw[rawLen++] = TB710FU_POGO_PPP_ESC;
                crcSum = (uint8_t)(crcSum + TB710FU_POGO_PPP_ESC + TB710FU_POGO_PPP_ESC_ESC);
            } else {
                return -1;
            }
            i += 2u;
        } else {
            crcSum = (uint8_t)(crcSum + frame[i]);
            raw[rawLen++] = frame[i++];
        }
    }
    if (crcSum != crcCal || rawLen < 2u || (rawLen - 1u) > outCap) return -1;

    const uint8_t seed = raw[0];
    const size_t payLen = rawLen - 1u;
    for (size_t i = 0u; i < payLen; ++i) {
        outPayload[i] = (uint8_t)(raw[1u + i] ^ kOwbKeyDict[(seed + i) % 64u]);
    }
    return (int)payLen;
}

static inline bool pogo_uart_vote_and_config_clocks(void)
{
    Region gcc{};
    if (!map_region(TB710FU_GCC_BASE, 0x60000u, gcc)) {
        return false;
    }

    /* Vote all 4 QUP2 wrapper common branches + SE2 branch (0x52010 bits 0..3 + bit 6) */
    const uint32_t voteBefore = rd32(gcc, LAPIS_POGO_GCC_VOTE_REG);
    wr32(gcc, LAPIS_POGO_GCC_VOTE_REG, voteBefore | LAPIS_POGO_GCC_VOTE_MASK);

    /* Disable DFS before programming gcc_qupv3_wrap2_s2_clk_src */
    const uint32_t dfsBefore = rd32(gcc, LAPIS_POGO_GCC_S2_RCG_DFS);
    wr32(gcc, LAPIS_POGO_GCC_S2_RCG_DFS, dfsBefore & ~1u);

    /* Configure gcc_qupv3_wrap2_s2_clk_src to 14.7456 MHz (921600 * 16):
     * P_GCC_GPLL0_OUT_EVEN (src=6, 300 MHz), div=1 (hid_div=1), M=768, N=15625.
     * Must clear BIT(20) (HW_CLK_CTRL) and full 8-bit div field (Tb710fuBluetoothClock.c:128). */
    const uint32_t cmd = LAPIS_POGO_GCC_S2_RCG_CMD;
    const uint32_t mVal = 768u;
    const uint32_t nVal = 15625u;
    const uint32_t notNMinusM = (~(nVal - mVal)) & 0xFFFFu;
    const uint32_t not2D = (~nVal) & 0xFFFFu;
    wr32(gcc, cmd + 0x08u, (rd32(gcc, cmd + 0x08u) & ~0xFFFFu) | mVal);
    wr32(gcc, cmd + 0x0Cu, (rd32(gcc, cmd + 0x0Cu) & ~0xFFFFu) | notNMinusM);
    wr32(gcc, cmd + 0x10u, (rd32(gcc, cmd + 0x10u) & ~0xFFFFu) | not2D);
    uint32_t cfg = rd32(gcc, cmd + 0x04u);
    const uint32_t cfgBefore = cfg;
    cfg &= ~(0xFFu | (0x7u << 8) | (0x3u << 12) | (1u << 20));
    cfg |= (6u << 8) | 1u | (2u << 12); /* src=6, div=1, dual-edge MND, HW_CLK_CTRL=0 */
    wr32(gcc, cmd + 0x04u, cfg);
    wr32(gcc, cmd, rd32(gcc, cmd) | 1u);
    for (unsigned i = 0u; i < 500u; ++i) {
        if ((rd32(gcc, cmd) & 1u) == 0u) break;
        IODelay(1);
    }
    const uint32_t cmdAfter = rd32(gcc, cmd);
    const uint32_t cfgAfter = rd32(gcc, cmd + 0x04u);
    const uint32_t dfsAfter = rd32(gcc, LAPIS_POGO_GCC_S2_RCG_DFS);
    TB710FU_LOG("pogo: RCG dfs=0x%x->0x%x cfg=0x%x->0x%x cmd=0x%x\n",
                dfsBefore, dfsAfter, cfgBefore, cfgAfter, cmdAfter);
    (void)dfsBefore; (void)dfsAfter; (void)cfgBefore; (void)cfgAfter; (void)cmdAfter;

    static const uint32_t kCbcrs[5] = {
        LAPIS_POGO_GCC_CORE_CBCR,
        LAPIS_POGO_GCC_SAHB_CBCR,
        LAPIS_POGO_GCC_MAHB_CBCR,
        LAPIS_POGO_GCC_CORE2X_CBCR,
        LAPIS_POGO_GCC_S2_CBCR,
    };
    bool running = false;
    for (unsigned retry = 0u; retry < 25u; ++retry) {
        bool allOn = true;
        for (unsigned c = 0u; c < 5u; ++c) {
            const uint32_t cbcr = rd32(gcc, kCbcrs[c]);
            if (cbcr == UINT32_MAX || (cbcr & TB710FU_GCC_BRANCH_OFF) != 0u) {
                allOn = false;
                break;
            }
        }
        if (allOn) {
            running = true;
            break;
        }
        IOSleep(1);
    }
    gcc.keep->release();
    return running;
}

static inline bool pogo_uart_init_hw(struct tb710fu_pogo_state *st)
{
    if (!pogo_uart_vote_and_config_clocks()) {
        TB710FU_LOG("pogo: QUP2_SE2 clock did not start; Pogo UART disabled\n");
        return false;
    }
    if (!map_region(LAPIS_POGO_SE_BASE, LAPIS_POGO_SE_BYTES, st->se7)) {
        TB710FU_LOG("pogo: QUP2_SE2 MMIO did not map\n");
        return false;
    }

    const uint32_t fwRev = rd32(st->se7, TB710FU_GENI_FW_REVISION_RO);
    const uint32_t proto = (fwRev >> TB710FU_GENI_FW_PROTO_SHIFT) & 0xFFu;
    const uint32_t ioMacro = rd32(st->se7, TB710FU_GENI_UART_IO_MACRO_CTRL);
    (void)ioMacro;
    if (proto != TB710FU_GENI_PROTO_UART) {
        TB710FU_LOG("pogo: QUP2_SE2 proto=%u (expected UART=2, fwRev=0x%08x); Pogo UART disabled\n",
                    proto, fwRev);
        return false;
    }

    /* Abort any stale RX command */
    wr32(st->se7, TB710FU_GENI_S_CMD_CTRL, TB710FU_GENI_S_CMD_ABORT);
    for (unsigned i = 0u; i < 100u; ++i) {
        if ((rd32(st->se7, TB710FU_GENI_S_CMD_CTRL) & TB710FU_GENI_S_CMD_ABORT) == 0u) break;
        IODelay(10);
    }
    wr32(st->se7, TB710FU_GENI_S_IRQ_CLEAR, TB710FU_GENI_S_CMD_DONE | TB710FU_GENI_S_CMD_ABORT_DONE);
    wr32(st->se7, TB710FU_GENI_FORCE_DEFAULT, TB710FU_GENI_FORCE_DEFAULT_BIT);

    /* FIFO polled mode, 4x8 LSB-first packing (v0=0x00e, v1=0x10e, v2=0x20e, v3=0x30f),
     * 921600 8N1 (14.7456 MHz / (16 * 1)). Matches Tb710fuBluetoothGeni.c & qcom-geni-se.c. */
    wr32(st->se7, LAPIS_GENI_SE_IRQ_EN, rd32(st->se7, LAPIS_GENI_SE_IRQ_EN) & ~0xFu);
    wr32(st->se7, TB710FU_GENI_DMA_MODE_EN, 0u);
    wr32(st->se7, LAPIS_GENI_GSI_EVENT_EN, 0u);
    wr32(st->se7, LAPIS_GENI_DMA_GENERAL_CFG, rd32(st->se7, LAPIS_GENI_DMA_GENERAL_CFG) | 0xFu);
    wr32(st->se7, LAPIS_GENI_CGC_CTRL, rd32(st->se7, LAPIS_GENI_CGC_CTRL) | 0x7Fu);
    wr32(st->se7, TB710FU_GENI_TX_PACKING_CFG0, 0x0004380Eu);
    wr32(st->se7, TB710FU_GENI_TX_PACKING_CFG1, 0x000C3E0Eu);
    wr32(st->se7, TB710FU_GENI_RX_PACKING_CFG0, 0x0004380Eu);
    wr32(st->se7, TB710FU_GENI_RX_PACKING_CFG1, 0x000C3E0Eu);
    wr32(st->se7, LAPIS_GENI_BYTE_GRAN, 0u);
    wr32(st->se7, TB710FU_GENI_CLK_SEL, 0u);
    wr32(st->se7, TB710FU_GENI_SER_M_CLK_CFG, (1u << 4) | 1u);
    wr32(st->se7, TB710FU_GENI_SER_S_CLK_CFG, (1u << 4) | 1u);
    wr32(st->se7, TB710FU_GENI_UART_LOOPBACK_CFG, 0u);
    /* msm_geni_serial_port_setup writes 0x431c to SE_UART_IO_MACRO_CTRL (0x240):
     * bootloader leaves 0x031c which disconnects IO3 (RX). */
    wr32(st->se7, TB710FU_GENI_UART_IO_MACRO_CTRL, 0x431Cu);
    wr32(st->se7, TB710FU_GENI_UART_TX_TRANS_CFG, TB710FU_GENI_UART_CTS_MASK);
    wr32(st->se7, TB710FU_GENI_UART_TX_PARITY_CFG, 0u);
    wr32(st->se7, TB710FU_GENI_UART_RX_TRANS_CFG, 0u);
    wr32(st->se7, TB710FU_GENI_UART_RX_PARITY_CFG, 0u);
    wr32(st->se7, TB710FU_GENI_UART_TX_WORD_LEN, 8u);
    wr32(st->se7, TB710FU_GENI_UART_RX_WORD_LEN, 8u);
    wr32(st->se7, TB710FU_GENI_UART_TX_STOP_LEN, 0u);
    wr32(st->se7, TB710FU_GENI_UART_RX_STALE_CNT, 160u);
    wr32(st->se7, TB710FU_GENI_RX_WATERMARK, 2u);
    wr32(st->se7, TB710FU_GENI_RX_RFR_WATERMARK, 14u);
    wr32(st->se7, TB710FU_GENI_UART_MANUAL_RFR,
         TB710FU_GENI_UART_MANUAL_RFR_EN | TB710FU_GENI_UART_RFR_READY);
    wr32(st->se7, LAPIS_GENI_OUTPUT_CTRL, 0x7Fu);
    wr32(st->se7, TB710FU_GENI_FORCE_DEFAULT, TB710FU_GENI_FORCE_DEFAULT_BIT);
    wr32(st->se7, TB710FU_GENI_M_IRQ_CLEAR, 0xFFFFFFFFu);
    wr32(st->se7, TB710FU_GENI_S_IRQ_CLEAR, 0xFFFFFFFFu);
    IODelay(100);
    wr32(st->se7, TB710FU_GENI_S_CMD0, TB710FU_GENI_UART_START_READ | LAPIS_GENI_S_PARAM_RFR_OPEN);
    const uint32_t ioMacroAfter = rd32(st->se7, TB710FU_GENI_UART_IO_MACRO_CTRL);
    (void)ioMacroAfter;
    st->uartReady = true;
    TB710FU_LOG("pogo: QUP2_SE2 UART 921600 ready (fwRev=0x%08x ioMacro=0x%08x->0x%08x)\n",
                fwRev, ioMacro, ioMacroAfter);
    return true;
}

static inline void pogo_uart_write_raw(struct tb710fu_pogo_state *st, const uint8_t *data, size_t len)
{
    if (!st->uartReady || !data || len == 0u) return;
    pogo_txen_set(st, true);
    wr32(st->se7, TB710FU_GENI_M_IRQ_CLEAR, TB710FU_GENI_M_CMD_DONE);
    wr32(st->se7, TB710FU_GENI_UART_TX_TRANS_LEN, (uint32_t)len);
    wr32(st->se7, TB710FU_GENI_M_CMD0, TB710FU_GENI_UART_START_TX);

    for (size_t i = 0u; i < len; i += 4u) {
        uint32_t word = 0u;
        const size_t chunk = (len - i) < 4u ? (len - i) : 4u;
        for (size_t b = 0u; b < chunk; ++b) {
            word |= (uint32_t)data[i + b] << (8u * b);
        }
        for (unsigned spin = 0u; spin < 500u; ++spin) {
            if ((rd32(st->se7, TB710FU_GENI_TX_FIFO_STATUS) & TB710FU_GENI_TX_FIFO_WC_MASK) < 14u)
                break;
            IODelay(10);
        }
        wr32(st->se7, TB710FU_GENI_TX_FIFO, word);
    }
    bool txDone = false;
    uint32_t lastMIrq = 0u;
    for (unsigned spin = 0u; spin < 2000u; ++spin) {
        lastMIrq = rd32(st->se7, TB710FU_GENI_M_IRQ_STATUS);
        if ((lastMIrq & TB710FU_GENI_M_CMD_DONE) != 0u) {
            wr32(st->se7, TB710FU_GENI_M_IRQ_CLEAR, TB710FU_GENI_M_CMD_DONE);
            txDone = true;
            break;
        }
        IODelay(10);
    }
    IODelay(20);
    pogo_txen_set(st, false);
    static unsigned txLogBudget = 6u;
    if (txLogBudget > 0u) {
        --txLogBudget;
        TB710FU_LOG("pogo: tx len=%zu done=%u mIrq=0x%x\n", len, txDone ? 1u : 0u, lastMIrq);
    }
    (void)txDone;
    (void)lastMIrq;
}

static inline size_t pogo_uart_read_bytes(struct tb710fu_pogo_state *st, uint8_t *buf, size_t cap)
{
    if (!st->uartReady || !buf || cap == 0u) return 0u;
    const uint32_t sIrq = rd32(st->se7, TB710FU_GENI_S_IRQ_STATUS);
    if (sIrq != 0u) wr32(st->se7, TB710FU_GENI_S_IRQ_CLEAR, sIrq);
    if ((rd32(st->se7, LAPIS_GENI_STATUS) & LAPIS_GENI_S_CMD_ACTIVE) == 0u) {
        wr32(st->se7, TB710FU_GENI_S_CMD0, TB710FU_GENI_UART_START_READ | LAPIS_GENI_S_PARAM_RFR_OPEN);
    }

    const uint32_t status = rd32(st->se7, TB710FU_GENI_RX_FIFO_STATUS);
    const uint32_t wc = status & TB710FU_GENI_RX_WC_MASK;
    if (wc == 0u) return 0u;

    const bool lastPartial = (status & TB710FU_GENI_RX_LAST) != 0u;
    const uint32_t lastValid = (status >> TB710FU_GENI_RX_LAST_VALID_SHIFT) & TB710FU_GENI_RX_LAST_VALID_MASK;
    size_t got = 0u;
    for (uint32_t w = 0u; w < wc; ++w) {
        const uint32_t word = rd32(st->se7, TB710FU_GENI_RX_FIFO);
        const uint32_t bytesInWord = (w + 1u == wc && lastPartial && lastValid != 0u) ? lastValid : 4u;
        for (uint32_t b = 0u; b < bytesInWord; ++b) {
            if (got < cap) buf[got++] = (uint8_t)((word >> (8u * b)) & 0xFFu);
        }
    }
    return got;
}

static inline bool pogo_init(struct tb710fu_pogo_state *st)
{
    memset(st, 0, sizeof(*st));
    if (!map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_TX * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->txPin) ||
        !map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_RX * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->rxPin) ||
        !map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_PLUG * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->plugPin) ||
        !map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_POWER_EN * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->powerEnPin) ||
        !map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_TX_EN * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->txEnPin) ||
        !map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_WAKE * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->wakePin) ||
        !map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_PUPD * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->pupdPin) ||
        !map_region(TB710FU_TLMM_BASE + (uint64_t)LAPIS_GPIO_POGO_LID * TB710FU_TLMM_GPIO_STRIDE,
                    TB710FU_TLMM_GPIO_STRIDE, st->lidPin)) {
        TB710FU_LOG("pogo: TLMM GPIOs did not map\n");
        return false;
    }

    /* GPIO10 -> qup2_se2_l2 (mux 1, pull-up), GPIO11 -> qup2_se2_l3 (mux 1, bias-disable) */
    pogo_tlmm_cfg(st->txPin, (LAPIS_FUNC_QUP2_SE2 << TB710FU_TLMM_MUX_SHIFT) | 3u);
    pogo_tlmm_cfg(st->rxPin, (LAPIS_FUNC_QUP2_SE2 << TB710FU_TLMM_MUX_SHIFT) | 0u);
    /* GPIO198 plug-detect: input, bias-disable (0=attached, 1=detached) */
    pogo_tlmm_cfg(st->plugPin, 0u);
    /* GPIO171 uart-wake: input, bias-disable */
    pogo_tlmm_cfg(st->wakePin, 0u);
    /* GPIO173 power-en: GPIO output low initially (driven high on attach) */
    wr32(st->powerEnPin, 0x0004u, 0u);
    pogo_tlmm_cfg(st->powerEnPin, (1u << 9));
    /* GPIO119 tx-en: GPIO output low (RX mode) */
    wr32(st->txEnPin, 0x0004u, 0u);
    pogo_tlmm_cfg(st->txEnPin, (1u << 9) | (3u << 6));

    st->mapped = true;
    st->attached = (rd32(st->plugPin, 0x0004u) & 1u) == 0u;
    (void)pogo_uart_init_hw(st);
    TB710FU_LOG("pogo: GPIO198 initial=%s uart=%u ios=0x%x pwr=%x/%x txen=%x/%x pupd=%x/%x wake=%x/%x lid=%x/%x\n",
                st->attached ? "attached" : "detached", st->uartReady ? 1u : 0u,
                st->uartReady ? rd32(st->se7, LAPIS_GENI_IOS) : 0u,
                rd32(st->powerEnPin, 0u), rd32(st->powerEnPin, 4u),
                rd32(st->txEnPin, 0u), rd32(st->txEnPin, 4u),
                rd32(st->pupdPin, 0u), rd32(st->pupdPin, 4u),
                rd32(st->wakePin, 0u), rd32(st->wakePin, 4u),
                rd32(st->lidPin, 0u), rd32(st->lidPin, 4u));
    return true;
}

#endif /* TB710FU_POGO_H */
