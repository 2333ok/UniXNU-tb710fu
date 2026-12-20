/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* WCN7850 PMU rail provider for TB520FU (lapis, SM8650).
 *
 * The WCN7850 module is powered by seven RPMH rails. The operating points below come from
 * TB520FU's exported cnss-kiwi node:
 *
 *   vdd-wlan       = smpi4   940 mV   qcom,vdd-wlan-config       = 0xe57e0
 *   vdd-wlan-io    = ldob15 1800 mV   qcom,vdd-wlan-io-config    = 0x1b7740
 *   vdd-wlan-io12  = ldoc3  1200 mV   qcom,vdd-wlan-io12-config  = 0x124f80
 *   vdd-wlan-aon   = smpc2   976 mV   qcom,vdd-wlan-aon-config   = 0xee480
 *   vdd-wlan-dig   = smpc3   916 mV   qcom,vdd-wlan-dig-config   = 0xdfa20
 *   vdd-wlan-rfa2  = smpc1  1316 mV   qcom,vdd-wlan-rfa2-config  = 0x1414a0
 *   vdd-wlan-rfa1  = smpc6  1856 mV   qcom,vdd-wlan-rfa1-config  = 0x1c5200
 *
 * TB520FU maps those supplies to phandles 0x3a8 (smpi4), 0x126 (ldob15), 0x3a1
 * (ldoc3), 0x39a (smpc2), 0x39b (smpc3), 0x399 (smpc1), and 0x39e (smpc6). Their
 * qcom,resource-name values are the cmd-db ids in tb_wcn_rails[].
 *
 * The RPMH transaction itself is CdcQcomRpmh.h, the same helper the CDC transport uses to
 * raise those USB rails. Nothing here re-implements an RPMH command: this file only supplies
 * the resource list and the read-modify-write policy.
 *
 * Every lookup is resolved against the live cmd-db first. A rail that the command database does
 * not describe is reported and skipped; no address is invented and no write is issued for it.
 */
#ifndef TB710FU_WCN_PMU_H
#define TB710FU_WCN_PMU_H

#include <stddef.h>
#include <stdint.h>

/* The RPMH transaction types come from CdcQcomRpmh.h (the same helper the USB CDC transport
 * uses). Forward-declaring them here keeps this header free of that dependency for callers that
 * only need the rail table. */
struct tb710fu_cdc_rsc_layout;
struct tb710fu_cdc_rpmh_write;

/* This header is shared by a C translation unit (Tb710fuWcnPmu.c) and a C++ one
 * (Tb710fuBluetoothWcnPmu.cpp). The definitions live in the C object, so the C++ caller has to
 * see C linkage; without these guards it emits a mangled reference and the kernel link fails on
 * an undefined _Z14tb_wcn_resolvePKhmP16tb_wcn_pmu_state. Every other header shared across the
 * boundary in this tree (Tb710fuBluetoothPower.h, Tb710fuWifiBoard.h, ...) carries the same
 * guards. */
#ifdef __cplusplus
extern "C" {
#endif

/* Live command database and the apps RSC TCS block, both from CdcHardware.h:
 * sm8650.dtsi cmd-db 0x81c60000 + 0x20000 and apps RSC 0x17a20000. */
#define TB_WCN_CMD_DB_BASE   UINT64_C(0x081c60000)
#define TB_WCN_CMD_DB_BYTES  0x20000u
#define TB_WCN_RSC_BASE      UINT64_C(0x17a20000)
#define TB_WCN_RSC_BYTES     0x10000u

/* RPMH_REGULATOR_MODE_HPM, the mode every vreg_* in the board DTS requests. */
#define TB_WCN_REG_MODE_HPM  7u

struct tb_wcn_rail {
    const char *resource;   /* cmd-db name, e.g. "ldob15" */
    const char *node;       /* device-tree label, for the log */
    uint32_t millivolts;
};

/* The resource names put the PMIC letter before the number (smpi4, ldob15, ldoc3, smpc2,
 * smpc3, smpc1, smpc6), matching qcom,resource-name in TB520FU's rpmh-vrm-regulator nodes.
 * The RPMH level registers take millivolts, as the existing USB rail path does. */
static const struct tb_wcn_rail tb_wcn_rails[] = {
    {"smpi4",  "vreg_s4i_0p3",   940},
    {"ldob15", "vreg_l15b_1p8", 1800},
    {"ldoc3",  "vreg_l3c_1p2",  1200},
    {"smpc2",  "vreg_s2c_0p5",   976},
    {"smpc3",  "vreg_s3c_0p9",   916},
    {"smpc1",  "vreg_s1c_1p2",  1316},
    {"smpc6",  "vreg_s6c_1p8",  1856},
};

#define TB_WCN_RAIL_COUNT (sizeof(tb_wcn_rails) / sizeof(tb_wcn_rails[0]))

/* Per-rail outcome, so a partial power-up names exactly which rail failed instead of
 * collapsing to one error code. */
struct tb_wcn_rail_result {
    uint32_t found;        /* cmd-db described the resource */
    uint32_t enabled;      /* the enable write was issued */
    uint32_t address;      /* resource base from cmd-db (0 when not found) */
};

struct tb_wcn_pmu_state {
    uint32_t rails_found;
    uint32_t rails_enabled;
    uint32_t failed_at;    /* index of the first rail that did not resolve, or TB_WCN_RAIL_COUNT */
    struct tb_wcn_rail_result rail[TB_WCN_RAIL_COUNT];
};

/* Resolve every board rail against the live command database. Returns the number of rails the
 * database actually describes. Rails it does not describe are left unresolved in `state` and
 * are never encoded. */
unsigned tb_wcn_resolve(const uint8_t *db, size_t bytes, struct tb_wcn_pmu_state *state);

/* Encode the mode -> level -> enable RPMH request for one resolved rail. Returns the number of
 * TCS writes produced, or 0 when that rail did not resolve. */
unsigned tb_wcn_rail_writes(const struct tb_wcn_pmu_state *state, unsigned index,
                            const struct tb710fu_cdc_rsc_layout *layout, unsigned tcs,
                            struct tb710fu_cdc_rpmh_write *writes, unsigned capacity);

/* Return the TCS to idle once the request has been accepted. */
unsigned tb_wcn_finish_writes(const struct tb710fu_cdc_rsc_layout *layout, unsigned tcs,
                              struct tb710fu_cdc_rpmh_write *writes, unsigned capacity);

#ifdef __cplusplus
}
#endif

#endif /* TB710FU_WCN_PMU_H */
