/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* TB520FU Lenovo-signed gen70900_zap.mbn layout and SHA-256 verification facts.
 *
 * Provenance:
 *   - Reserved carveout: TB520FU adt-input.dts (/reserved-memory/gpu_microcode_region@9b09a000)
 *   - ELF segments & SHA-256: lenovo-sm8650 sm8650-common seventeen gen70900_zap.mbn (12,088 B, Lenovo-signed)
 */
#pragma once
#include <stdint.h>

#define TB_ZAP_IMAGE_BYTES      UINT64_C(0x2f38)      /* 12,088 B */
#define TB_ZAP_PHYSICAL_BASE    UINT64_C(0x9b09a000)
#define TB_ZAP_PHYSICAL_BYTES   UINT64_C(0x2000)      /* 8 KiB */
#define TB_ZAP_ELF_HEADER_BYTES UINT64_C(0x94)
#define TB_ZAP_HASH_OFFSET      UINT64_C(0x2000)
#define TB_ZAP_HASH_BYTES       UINT64_C(0xf38)
#define TB_ZAP_METADATA_BYTES   UINT64_C(0xfcc)       /* 0x94 + 0xf38 */
#define TB_ZAP_LOAD_OFFSET      UINT64_C(0x1000)
#define TB_ZAP_LOAD_FILE_BYTES  UINT64_C(0x430)
#define TB_ZAP_LOAD_MEMORY_BYTES UINT64_C(0x430)
#define TB_ZAP_RELOCATED_BYTES  UINT64_C(0x1000)

/* TB520FU (HA2BBB77 / Lapis Attestation CA1) gen70900_zap.mbn SHA-256 */
static const uint8_t tb710fu_a750_zap_sha256[32] = {
    0xba, 0xed, 0x33, 0xcd, 0xd4, 0xa5, 0xb5, 0xe6,
    0x43, 0x0b, 0x9e, 0xa9, 0xf0, 0x84, 0xaa, 0xb4,
    0x2e, 0x2d, 0x3f, 0x14, 0x22, 0xb8, 0x89, 0x51,
    0x63, 0x48, 0x39, 0x23, 0x58, 0x5d, 0x2f, 0x60,
};
