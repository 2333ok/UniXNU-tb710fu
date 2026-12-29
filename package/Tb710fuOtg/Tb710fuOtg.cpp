// SPDX-License-Identifier: BSD-2-Clause-Patent
// TB710FU (SM8650Q-AB) USB OTG / Host driver using native AppleUSBXHCI on DWC3 (0x0a600000).
// Hardware addresses & wiring from TB710FU Ubuntu boot_a.img DTB (usb@a600000, phy@88e3000,
// pm8550b-eusb2-repeater @ SPMI 0x7fd, GIC SPI 133 -> INTID 165, SMMU SID 0x40).
// Runtime AppleUSBXHCI subclassing uses PAC-verified 427-slot vtable cloning (0/427 mismatches
// against macOS 27.3 26C5035r) with slots 7 (getMetaClass), 292 (defaultPowerState=3),
// 419 (regRead64), 420 (regWrite32), and 421 (regWrite64 hi-lo quirk) overridden.
// All three registered interrupt sources dispatch AppleUSBXHCI's own callbacks: SPI 165
// dispatches sources[0..2] by IMAN state, and the WorkLoop timer fallback drains sources[1..2].
#include "Tb710fuOtgAbi.h"
#include <IOKit/IOBufferMemoryDescriptor.h>
#include <IOKit/IODeviceMemory.h>
#include <IOKit/IOInterruptController.h>
#include <IOKit/IOLib.h>
#include <IOKit/IOLocks.h>
#include <IOKit/IOPlatformExpert.h>
#include <IOKit/IOService.h>
#include <IOKit/IOWorkLoop.h>
#include <IOKit/IOTimerEventSource.h>
#include <IOKit/pwr_mgt/IOPM.h>
#include <kern/clock.h>
#include <kern/kalloc.h>
#include <kern/thread.h>
#include <libkern/kernel_mach_header.h>
#include <libkern/OSKextLib.h>
#include <libkern/c++/OSArray.h>
#include <libkern/c++/OSBoolean.h>
#include <libkern/c++/OSData.h>
#include <libkern/c++/OSDictionary.h>
#include <libkern/c++/OSMetaClass.h>
#include <libkern/c++/OSNumber.h>
#include <libkern/c++/OSString.h>
#include <libkern/c++/OSSymbol.h>
#include <mach/kmod.h>
#include <pexpert/pexpert.h>
#include <ptrauth.h>
#include <string.h>
#include <sys/errno.h>
#include <sys/sysctl.h>

extern "C" {
int armcpu_spi_attach(uint32_t intid, bool edge, void (*handler)(void *), void *context,
                      uint32_t *out_flags, uint64_t *out_token) __attribute__((weak_import));
int armcpu_spi_mask(uint32_t intid, bool mask) __attribute__((weak_import));
int tb710fu_cdc_yield_to_host(void) __attribute__((weak_import));
void tb710fu_cdc_reclaim_from_host(void) __attribute__((weak_import));
int tb710fu_cdc_hw_ready(void) __attribute__((weak_import));
int tb710fu_cdc_owns_usb(void) __attribute__((weak));
int tb710fu_cdc_usb3_supply(int enable) __attribute__((weak_import));
int tb710fu_eusb2_rails_enable(void) __attribute__((weak_import));
int tb710fu_cdc_smmu_info(uint32_t *slot, uint32_t *bank) __attribute__((weak_import));
IOLock *tb710fu_apps_smmu_lock(void) __attribute__((weak_import));
int lapis_qup1_i2c_write8(unsigned busIdx, uint8_t addr7, uint8_t reg, uint8_t val) __attribute__((weak_import));
int lapis_qup1_i2c_read8(unsigned busIdx, uint8_t addr7, uint8_t reg, uint8_t *outVal) __attribute__((weak_import));
// Defined by patched ArmDTPlatform (UniXNU/ArmDTPlatform PR #4): 1 when USB host
// devices attach to their hardware power parent instead of IOPMrootDomain.
extern volatile uint32_t armdt_platform_pm_tree;
}

static inline bool platformPowerTree()
{
    return armdt_platform_pm_tree != 0u;
}

namespace {

constexpr uint64_t kDwc3Base = 0x0a600000ULL;
constexpr uint64_t kDwc3GlobalBase = kDwc3Base + 0xc000ULL;
constexpr uint64_t kQscratchBase = kDwc3Base + 0xf8800ULL;
constexpr uint64_t kSmmuBase = 0x15000000ULL;
constexpr uint64_t kSmmuBytes = 0x100000ULL;
constexpr uint64_t kSpmiCoreBase = 0x0c400000ULL;
constexpr uint64_t kSpmiCnfgBase = 0x0c42d000ULL;
constexpr uint64_t kSpmiChnBase = 0x0c500000ULL;
constexpr uint32_t kUsbIrq = 133u + 32u; // GIC SPI 133 -> INTID 165
constexpr uint32_t kUsbSid = 0x40u;

constexpr uint32_t kCbSctlr = 0x000u;
constexpr uint32_t kCbTtbr0 = 0x020u;
constexpr uint32_t kCbTtbr1 = 0x028u;
constexpr uint32_t kCbTcr = 0x030u;
constexpr uint32_t kCbTcr2 = 0x010u;
constexpr uint32_t kCbMair0 = 0x038u;
constexpr uint32_t kCbMair1 = 0x03cu;
constexpr uint32_t kCbFsr = 0x058u;
constexpr uint32_t kCbFar = 0x060u;
constexpr uint32_t kCbFsynr0 = 0x068u;
constexpr uint32_t kCbFsynr1 = 0x06cu;
constexpr uint32_t kCbTlbiAsid = 0x610u;
constexpr uint32_t kCbTlbSync = 0x7f0u;
constexpr uint32_t kCbTlbStatus = 0x7f4u;

enum OtgRole : int {
    kRoleDevice = 0,
    kRoleHost = 1,
    kRoleBlocked = 2,
};

struct MmioRegion {
    IOMemoryMap *map;
    volatile uint32_t *va;
};

void barrier() { __asm__ volatile("dsb sy" ::: "memory"); }

bool mapMmio(MmioRegion &r, uint64_t pa, uint64_t bytes)
{
    IODeviceMemory *d = IODeviceMemory::withRange(pa, bytes);
    r.map = d ? d->map(kIOMapAnywhere | kIOMapInhibitCache) : nullptr;
    OSSafeReleaseNULL(d);
    r.va = r.map ? reinterpret_cast<volatile uint32_t *>(r.map->getVirtualAddress()) : nullptr;
    return r.va != nullptr;
}

void unmapMmio(MmioRegion &r)
{
    if (r.map) {
        r.map->release();
        r.map = nullptr;
    }
    r.va = nullptr;
}

// ---------------------------------------------------------------------------
// PM8550B eUSB2 Repeater (SPMI SID 7, 0xfd00) host/device mode switch
// ---------------------------------------------------------------------------
bool spmiWait(volatile uint32_t *reg)
{
    for (unsigned i = 0; i < 1000; ++i) {
        const uint32_t st = reg[0x8 / 4];
        if (st & 1u) {
            return (st & 0x1eu) == 0;
        }
        IODelay(10);
    }
    return false;
}

bool spmiWriteByte(volatile uint32_t *chn, uint8_t off, uint8_t val)
{
    chn[0x10 / 4] = val;
    barrier();
    chn[0x0 / 4] = (0u << 27) | (static_cast<uint32_t>(off) << 4); // EXT_WRITEL, 1 byte
    barrier();
    return spmiWait(chn);
}

bool repeaterSetHostMode(bool host)
{
    MmioRegion core = {}, cnfg = {}, chn = {};
    if (!mapMmio(core, kSpmiCoreBase, 0x3000) || !mapMmio(cnfg, kSpmiCnfgBase, 0x2000)) {
        unmapMmio(core);
        unmapMmio(cnfg);
        return false;
    }
    int apid = -1;
    const uint32_t count = core.va[0x4 / 4] & 0x7ffu;
    for (uint32_t i = 0; i < count && i < 1024; ++i) {
        const uint32_t m = core.va[(0x2000 + 4 * i) / 4];
        if (((m >> 8) & 0xfffu) != 0x7fdu) continue;
        const int owner = static_cast<int>(cnfg.va[i] & 7u);
        if (apid < 0 || owner == 0) apid = static_cast<int>(i);
    }
    bool ok = false;
    if (apid >= 0 && mapMmio(chn, kSpmiChnBase + 0x1000ULL * static_cast<uint64_t>(apid), 0x1000)) {
        const uint8_t force = host ? (1u << 6) : 0u; // F_CLK_19P2M_EN / V_CLK_19P2M_EN
        ok = spmiWriteByte(chn.va, 0xe8u, force) && spmiWriteByte(chn.va, 0xedu, force);
        if (ok && host) {
            // TB520FU (lapis) live FDT pm8550b eUSB2 repeater param-override-seq.
            (void)spmiWriteByte(chn.va, 0x51u, 0x0du);
            (void)spmiWriteByte(chn.va, 0x54u, 0x02u);
            (void)spmiWriteByte(chn.va, 0x57u, 0x07u);
            (void)spmiWriteByte(chn.va, 0x53u, 0x06u);
            (void)spmiWriteByte(chn.va, 0x59u, 0x00u);
        }
        printf("TB710FU OTG: PM8550B clock force=%02x ok=%u\n", force, ok ? 1u : 0u);
    }
    unmapMmio(chn);
    unmapMmio(cnfg);
    unmapMmio(core);
    return ok;
}

// ---------------------------------------------------------------------------
// SMMU SID 0x40 coherent WB-ISH Stage-1 identity map for AppleUSBXHCI DMA
// ---------------------------------------------------------------------------
IOBufferMemoryDescriptor *gSmmuTable = nullptr;
bool gSmmuCoherentActive = false;
bool gSmmuRestorePending = false;
uint32_t gSmmuSavedSctlr = 0;
uint32_t gSmmuSavedCbar = 0;
uint32_t gSmmuSavedCba2r = 0;
constexpr unsigned kContextRegs[] = {
    kCbTcr2, kCbTcr, kCbTtbr0, kCbTtbr0 + 4, kCbTtbr1, kCbTtbr1 + 4, kCbMair0, kCbMair1
};
constexpr unsigned kContextCount = sizeof(kContextRegs) / sizeof(kContextRegs[0]);
uint32_t gSavedContext[kContextCount] = {};
uint32_t gSmmuSlot = 0xffffffffu;
uint32_t gSmmuBank = 0xffffffffu;
bool gSmmuOwnsStream = false;

// W1C-clear any latched context fault and report the fault syndrome before/after.
// Must be called with the APPS SMMU lock held; no sleeping inside.
void clearSmmuContextFault(volatile uint32_t *cb, const char *phase)
{
    const uint32_t fsr = cb[kCbFsr / 4];
    if (!fsr) return;
    const uint32_t far = cb[kCbFar / 4];
    const uint32_t fsynr0 = cb[kCbFsynr0 / 4];
    const uint32_t fsynr1 = cb[kCbFsynr1 / 4];
    cb[kCbFsr / 4] = fsr; // W1C
    barrier();
    const uint32_t after = cb[kCbFsr / 4];
    printf("TB710FU OTG: SMMU fault %s bank=%u fsr=%08x->%08x fsynr0=%08x fsynr1=%08x far=%08x\n",
           phase, gSmmuBank, fsr, after, fsynr0, fsynr1, far);
}

bool ensureSmmuCoherent(bool enable)
{
    MmioRegion smmu = {};
    IOLock *smmuLock = nullptr;
    bool ok = false;
    // Allocate and prepare the Stage-1 table before taking the shared APPS SMMU
    // lock: IOBufferMemoryDescriptor::withOptions() and prepare() may sleep, and
    // the lock is shared with Audio/Iris/Camera/Wi-Fi. Never sleep while held.
    if (enable && !gSmmuTable) {
        IOBufferMemoryDescriptor *table = IOBufferMemoryDescriptor::withOptions(
            static_cast<IOOptionBits>(kIODirectionInOut) | static_cast<IOOptionBits>(kIOMemoryPhysicallyContiguous),
            4096, 4096);
        uint64_t *words = nullptr;
        if (table && table->prepare() == kIOReturnSuccess)
            words = static_cast<uint64_t *>(table->getBytesNoCopy());
        if (words) {
            bzero(words, 4096);
            // 1 GiB blocks for 2..64 GiB: AF=1 (bit 10), SH=3 ISH (bits 9:8), AP=1 RW (bit 6), AttrIdx=0 (WB-RA-WA), Block=1.
            for (uint64_t i = 2; i < 64; ++i) {
                words[i] = (i << 30) | (1ULL << 10) | (3ULL << 8) | (1ULL << 6) | 1ULL;
            }
            for (uintptr_t at = reinterpret_cast<uintptr_t>(words);
                 at < reinterpret_cast<uintptr_t>(words) + 4096; at += 64) {
                __asm__ volatile("dc cvac, %0" :: "r"(at) : "memory");
            }
            barrier();
            gSmmuTable = table;
        } else {
            OSSafeReleaseNULL(table);
        }
    }
    if (!mapMmio(smmu, kSmmuBase, kSmmuBytes)) return false;

    // Shared APPS SMMU with Audio/Iris/Camera/Wi-Fi: serialize bank discovery and
    // context writes with the same lock the other drivers take. A missing weak symbol
    // is tolerated; a present symbol returning null means the lock is unavailable.
    if (tb710fu_apps_smmu_lock) {
        smmuLock = tb710fu_apps_smmu_lock();
        if (!smmuLock) {
            unmapMmio(smmu);
            return false;
        }
        IOLockLock(smmuLock);
    }

    do {
        const uint32_t idr0 = smmu.va[0x20 / 4];
        const uint32_t idr1 = smmu.va[0x24 / 4];
        const uint32_t idr2 = smmu.va[0x28 / 4];
        const uint32_t oas = (idr2 >> 4) & 7u;
        unsigned groups = idr0 & 0xffu;
        if (groups > 128u) groups = 128u;
        const unsigned banks = idr1 & 0xffu;
        const unsigned pages = 1u << (((idr1 >> 28) & 7u) + 1u);
        if ((idr1 >> 31) || !groups || banks < 2u || banks > 128u || pages > 128u ||
            (pages + banks) * 4096u > kSmmuBytes || oas > 5u) {
            printf("TB710FU OTG: unsupported SMMU geometry idr0=%08x idr1=%08x idr2=%08x oas=%u\n",
                   idr0, idr1, idr2, oas);
            break;
        }

        // Track banks claimed by other SMR/S2CR translation streams so our bank
        // selection never collides with CDC/ADSP/Audio/Iris/Wi-Fi contexts.
        uint64_t usedBanks[2] = {};
        uint32_t cSlot = 0xffffffffu, cBank = 0xffffffffu, freeSlot = 0xffffffffu;
        for (unsigned i = 0; i < groups; ++i) {
            const uint32_t smr = smmu.va[(0x800 + 4 * i) / 4];
            if (!(smr & 0x80000000u)) {
                if (freeSlot == 0xffffffffu) freeSlot = i;
                continue;
            }
            const uint32_t s2cr = smmu.va[(0xc00 + 4 * i) / 4];
            const unsigned bank = s2cr & 0x7fu;
            if (((s2cr >> 16) & 3u) == 0u && bank < banks)
                usedBanks[bank / 64u] |= 1ULL << (bank % 64u);
            const uint32_t mask = (smr >> 16) & 0x7fffu;
            if (((smr ^ kUsbSid) & 0xffffu & ~mask) == 0 && (mask & kUsbSid) == 0 &&
                ((s2cr >> 16) & 3u) == 0u && bank < banks && cSlot == 0xffffffffu) {
                cSlot = i;
                cBank = bank;
            }
        }

        // Reuse the CDC context bank for SID 0x40, or claim an unused SMR/bank pair.
        if (gSmmuBank == 0xffffffffu) {
            uint32_t infoSlot = 0xffffffffu, infoBank = 0xffffffffu;
            if (tb710fu_cdc_smmu_info && tb710fu_cdc_smmu_info(&infoSlot, &infoBank) &&
                infoBank < banks && infoSlot < groups) {
                cSlot = infoSlot;
                cBank = infoBank;
            }
            if (cSlot != 0xffffffffu && cBank < banks) {
                gSmmuSlot = cSlot;
                gSmmuBank = cBank;
                gSmmuOwnsStream = false;
            } else {
                // Prefer the highest bank no active SMR uses, leaving the shared bypass bank free.
                for (unsigned b = banks - 1u; b-- > 0u;) {
                    if ((usedBanks[b / 64u] >> (b % 64u)) & 1ULL) continue;
                    if (smmu.va[(pages + b) * 1024u] & 1u) continue;
                    gSmmuBank = b;
                    break;
                }
                if (gSmmuBank < banks && freeSlot < groups) {
                    gSmmuSlot = freeSlot;
                    gSmmuOwnsStream = true;
                }
            }
        }
        if (gSmmuBank == 0xffffffffu || gSmmuBank >= banks || gSmmuSlot >= groups) {
            printf("TB710FU OTG: SMMU SID 0x40 slot=%u bank=%u not available\n", gSmmuSlot, gSmmuBank);
            gSmmuSlot = 0xffffffffu;
            gSmmuBank = 0xffffffffu;
            break;
        }

        volatile uint32_t *cb = smmu.va + (pages + gSmmuBank) * 1024u;
        if (enable) {
            clearSmmuContextFault(cb, "entry");
            if (!gSmmuTable) break;
            const uint64_t tablePa = gSmmuTable->getPhysicalSegment(0, nullptr, 0);
            if (!gSmmuRestorePending) {
                gSmmuSavedSctlr = cb[kCbSctlr / 4];
                if (gSmmuSavedSctlr & 1u) break;
                gSmmuSavedCbar = smmu.va[0x1000 / 4 + gSmmuBank];
                gSmmuSavedCba2r = smmu.va[0x1800 / 4 + gSmmuBank];
                for (unsigned index = 0; index < kContextCount; ++index)
                    gSavedContext[index] = cb[kContextRegs[index] / 4];
                gSmmuRestorePending = true;
            }
            smmu.va[(0x1800 + 4 * gSmmuBank) / 4] = 1u;                                // CBA2R: VA64
            smmu.va[(0x1000 + 4 * gSmmuBank) / 4] = (1u << 16) | (0xfu << 12) | (3u << 8); // CBAR: S1 + S2 bypass, WB-ISH
            cb[kCbTcr2 / 4] = oas | (7u << 15);                                        // PA width from IDR2.OAS, sign-extend
            cb[kCbTcr / 4] = 28u | (1u << 8) | (1u << 10) | (3u << 12) | (1u << 23);// T0SZ=28 (64G), WB-ISH walk, 4K, EPD1
            cb[kCbTtbr0 / 4] = static_cast<uint32_t>(tablePa);
            cb[kCbTtbr0 / 4 + 1] = static_cast<uint32_t>(tablePa >> 32);
            cb[kCbTtbr1 / 4] = 0;
            cb[kCbTtbr1 / 4 + 1] = 0;
            cb[kCbMair0 / 4] = 0xffu;                                                  // Attr0: Normal WB-RA-WA
            cb[kCbMair1 / 4] = 0;
            barrier();
            cb[kCbTlbiAsid / 4] = 0;
            cb[kCbTlbSync / 4] = 0;
            barrier();
            for (unsigned i = 0; i < 1000 && (cb[kCbTlbStatus / 4] & 1u); ++i) IODelay(10);
            if (cb[kCbTlbStatus / 4] & 1u) break;
            clearSmmuContextFault(cb, "pre-enable");
            cb[kCbSctlr / 4] = 1u | (1u << 1) | (1u << 2) | (1u << 5) | (1u << 8) | (1u << 12); // M, TRE, AFE, CFRE, HUPCF, ASIDPNE
            barrier();
            if (gSmmuOwnsStream) {
                smmu.va[(0xc00 + 4 * gSmmuSlot) / 4] = gSmmuBank;
                barrier();
                smmu.va[(0x800 + 4 * gSmmuSlot) / 4] = 0x80000000u | kUsbSid;
                barrier();
            }
            gSmmuCoherentActive = (cb[kCbSctlr / 4] & 1u) != 0;
            printf("TB710FU OTG: SMMU slot=%u bank=%u oas=%u idr2=%08x coherent=%u sctlr=%08x\n",
                   gSmmuSlot, gSmmuBank, oas, idr2, gSmmuCoherentActive ? 1u : 0u, cb[kCbSctlr / 4]);
            ok = gSmmuCoherentActive;
        } else if (gSmmuRestorePending) {
            // Capture and W1C-clear any latched translation fault before giving the bank back to CDC.
            clearSmmuContextFault(cb, "exit");
            if (gSmmuOwnsStream) {
                smmu.va[(0x800 + 4 * gSmmuSlot) / 4] = 0u;
                barrier();
            }
            cb[kCbSctlr / 4] = gSmmuSavedSctlr;
            barrier();
            cb[kCbTlbiAsid / 4] = 0;
            cb[kCbTlbSync / 4] = 0;
            barrier();
            for (unsigned poll = 0; poll < 1000 && (cb[kCbTlbStatus / 4] & 1u); ++poll)
                IODelay(10);
            if ((cb[kCbTlbStatus / 4] & 1u) || cb[kCbSctlr / 4] != gSmmuSavedSctlr) break;
            smmu.va[0x1800 / 4 + gSmmuBank] = gSmmuSavedCba2r;
            smmu.va[0x1000 / 4 + gSmmuBank] = gSmmuSavedCbar;
            for (unsigned index = 0; index < kContextCount; ++index)
                cb[kContextRegs[index] / 4] = gSavedContext[index];
            barrier();
            clearSmmuContextFault(cb, "restored");
            if (smmu.va[0x1000 / 4 + gSmmuBank] != gSmmuSavedCbar ||
                smmu.va[0x1800 / 4 + gSmmuBank] != gSmmuSavedCba2r) break;
            if (gSmmuOwnsStream) {
                smmu.va[(0xc00 + 4 * gSmmuSlot) / 4] = 0u;
                gSmmuOwnsStream = false;
                gSmmuSlot = 0xffffffffu;
                gSmmuBank = 0xffffffffu;
            }
            gSmmuCoherentActive = false;
            gSmmuRestorePending = false;
            ok = true;
        } else {
            ok = true;
        }
    } while (false);

    if (smmuLock) IOLockUnlock(smmuLock);
    unmapMmio(smmu);
    return ok;
}

// Sample once per host entry. A write never resets an attached drive.
// Default 8: 5 Gbps Gen1 + QcomDwc3 host quirks + SS enumeration guard (mode 9 = 10 Gbps Gen2).
// (override via boot-arg tb710fu-otg-usb3=0..9 or sysctl kern.tb710fu_otg_usb3).
static int gUsb3Requested = 8;
static struct sysctl_oid gUsb3Oid;

static int usb3Control(struct sysctl_oid *oid, void *, int, struct sysctl_req *req)
{
    int value = __atomic_load_n(&gUsb3Requested, __ATOMIC_ACQUIRE);
    const int error = sysctl_handle_int(oid, &value, 0, req);
    if (error || !req->newptr) return error;
    if (value < 0 || value > 9) return EINVAL;
    __atomic_store_n(&gUsb3Requested, value, __ATOMIC_RELEASE);
    return 0;
}

static void registerUsb3Control()
{
    uint32_t usb3Arg = 0;
    if (PE_parse_boot_argn("tb710fu-otg-usb3", &usb3Arg, sizeof(usb3Arg)) && usb3Arg <= 9u) {
        __atomic_store_n(&gUsb3Requested, static_cast<int>(usb3Arg), __ATOMIC_RELEASE);
    }
    gUsb3Oid.oid_parent = &sysctl__kern_children;
    gUsb3Oid.oid_number = OID_AUTO;
    gUsb3Oid.oid_kind = int(CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED | CTLFLAG_OID2);
    gUsb3Oid.oid_name = "tb710fu_otg_usb3";
    gUsb3Oid.oid_handler = usb3Control;
    gUsb3Oid.oid_fmt = "I";
    gUsb3Oid.oid_descr = "Next host entry: 0 USB2, 1 SS, 2 invert, 3 PIPE reset, 4 Gen1, 5 combo, 6 sparse, 7 SUSPHY, 8 Gen1+guard (default), 9 Gen2+guard";
    gUsb3Oid.oid_version = SYSCTL_OID_VERSION;
    sysctl_register_oid(&gUsb3Oid);
}

static bool selectPipeClock(volatile uint32_t *qs, bool superspeed)
{
    constexpr uint32_t selection = 1u | (1u << 3);
    constexpr uint32_t disable = 1u << 8;
    const uint32_t wanted = superspeed ? 0u : selection;
    volatile uint32_t &config = qs[0x8 / 4];
    config = config | disable;
    barrier();
    IODelay(100);
    config = (config & ~selection) | wanted;
    barrier();
    IODelay(100);
    config = config & ~disable;
    barrier();
    return (config & (selection | disable)) == wanted;
}

#include "Tb710fuUsb3Phy.h"
#include "Tb710fuDp.h"

// SM8650 GCC USB30_PRIM read-only adoption predicates shared with CDC
// (package/Tb710fuUsbCdc/CdcHardware.h). 5 branch clocks: master, sleep,
// mock_utmi, cfg, aggre; GDSC USB30_PRIM power-on status is bit16.
struct ColdBootClockState {
    uint32_t reset, power_status, master, sleep, mock_utmi, config, aggregate;
};
static inline bool coldBootBranchActive(uint32_t value, bool hardwareGated)
{
    return (value & 1u) && (!(value & (1u << 31)) || (hardwareGated && (value & 2u)));
}
static inline bool coldBootClocksActive(const ColdBootClockState *s)
{
    return !(s->reset & 1u) && (s->power_status & Usb3Phy::kGdscPowerOn) &&
           coldBootBranchActive(s->master, false) &&
           coldBootBranchActive(s->sleep, false) &&
           coldBootBranchActive(s->mock_utmi, false) &&
           coldBootBranchActive(s->config, true) &&
           coldBootBranchActive(s->aggregate, true);
}
struct ColdBootPhyState {
    uint32_t reset, reference, control0, control5, common0, control2;
};
static inline bool coldBootPhyAdoptable(const ColdBootPhyState *s)
{
    return !(s->reset & 1u) && (s->reference & 1u) &&
           (s->common0 & 9u) == 9u && !(s->common0 & 4u) &&
           !(s->control5 & 2u) && (s->control0 & 1u) &&
           !(s->control0 & (3u << 3)) &&
           (!(s->control2 & 8u) || (s->control2 & 4u));
}

// DWC_usb31 1.90a has a separate link register bank at 0xd000.
// Offsets here are relative to the global window at 0xc000.
constexpr unsigned kLinkLfpsRxTim = 0x1010 / 4; // DWC31_LINK_LU3LFPSRXTIM(0)
constexpr unsigned kLinkControl = 0x1024 / 4;
constexpr unsigned kLinkDebug = 0x1050 / 4;
constexpr unsigned kExtraInput = 0x1e4 / 4;
constexpr uint32_t kLfpsU3ExitMask = (0xffu << 16) | 0xffu;
// Qualcomm dwc3_msm: reduce U3 exit LFPS handshake timer (8 us -> ~300 ns: Gen2=6, Gen1=5).
constexpr uint32_t kLfpsU3Exit300ns = (6u << 16) | 5u;
// Qualcomm dwc3_msm host start: schedule control stages in separate microframes.
constexpr uint32_t kSparseControl = 1u << 17; // GUCTL.SPRSCTRLTRANSEN
// UniXNU/QcomDwc3 DWC_usb31 1.90a host quirks for USB2/3 hubs & Multi-TT split transactions:
//   bit  8: L1_SUSPEND_THRLD
//   bit 10: RESUME_OPMODE_HS_HOST
//   bit 15: PARKMODE_DISABLE_FSLS (FS/LS devices behind HS hubs)
//   bit 16: PARKMODE_DISABLE_HS
//   bit 17: PARKMODE_DISABLE_SS
//   bit 28: TX_IPGAP_LINECHECK_DIS
//   bits [23:21] = 1: Synopsys EL_23 HS inter-packet gap on DWC_usb31 >= 1.70a
constexpr uint32_t kGuctl1HostBits =
    (1u << 8) | (1u << 10) | (1u << 15) | (1u << 16) | (1u << 17) | (1u << 28);
constexpr uint32_t kGuctl1El23Mask = 7u << 21;
constexpr uint32_t kGuctl1El23Val = 1u << 21;
constexpr uint32_t kGuctl1HostMask = kGuctl1HostBits | kGuctl1El23Mask;
constexpr uint32_t kGfladj30MhzMask = 0x3fu | (1u << 7);
constexpr uint32_t kGfladj30MhzVal = 0x20u | (1u << 7); // GFLADJ_30MHZ=0x20 + SDBND_SEL
constexpr uint32_t kGctlU2RstEcn = 1u << 16;

static bool configureHostLink(volatile uint32_t *g, volatile uint32_t *qs, bool host, bool gen1)
{
    constexpr uint32_t forceUtmi = 1u << 26; // GUCTL1, set by CDC
    constexpr uint32_t disableSS = 1u << 5;  // Qualcomm EXTRA_INP_SS_DISABLE
    constexpr uint32_t forceGen1 = 1u << 10; // LLUCTL
    auto &st = Usb3Phy::state;
    if (!host && !st.linkConfigured) return true;
    volatile uint32_t &clock = g[0x11c / 4], &extra = qs[kExtraInput], &ll = g[kLinkControl];
    volatile uint32_t &lfps = g[kLinkLfpsRxTim];
    const uint32_t c = clock, e = extra, l = ll, t = lfps;
    if (c == UINT32_MAX || e == UINT32_MAX || l == UINT32_MAX || t == UINT32_MAX) return false;
    if (host) {
        st.savedClock = c & forceUtmi;
        st.savedExtra = e & disableSS;
        st.savedGen1 = l & forceGen1;
        st.savedLfpsTim = t & kLfpsU3ExitMask;
        st.linkConfigured = true;
    }
    const uint32_t wantC = (c & ~forceUtmi) | (host ? 0u : st.savedClock);
    const uint32_t wantE = (e & ~disableSS) | (host ? 0u : st.savedExtra);
    const uint32_t wantL = (l & ~forceGen1) | (host && gen1 ? forceGen1 : st.savedGen1);
    const uint32_t wantT = (t & ~kLfpsU3ExitMask) | (host ? kLfpsU3Exit300ns : st.savedLfpsTim);
    // Enter only with PIPE running. Restore CDC's clock request before
    // switching QSCRATCH back to UTMI and shutting down the QMP.
    if (l != wantL) ll = wantL;
    if (t != wantT) lfps = wantT;
    if (c != wantC) clock = wantC;
    if (e != wantE) extra = wantE;
    barrier();
    const uint32_t afterC = clock, afterE = extra, afterL = ll;
    printf("TB710FU OTG: link host=%u clk=%08x->%08x extra=%08x->%08x ll=%08x->%08x lfps=%08x->%08x ltssm=%08x\n",
           host ? 1u : 0u, c, afterC, e, afterE, l, afterL, t, lfps, g[kLinkDebug]);
    return !(((afterC ^ wantC) & forceUtmi) | ((afterE ^ wantE) & disableSS) |
             ((afterL ^ wantL) & forceGen1));
}

bool switchDwc3Role(bool host)
{
    MmioRegion gbl = {}, scratch = {};
    if (!mapMmio(gbl, kDwc3GlobalBase, 0x2000) || !mapMmio(scratch, kQscratchBase & ~0xfffULL, 0x1000)) {
        unmapMmio(gbl);
        unmapMmio(scratch);
        return false;
    }
    volatile uint32_t *qs = scratch.va + ((kQscratchBase & 0xfffULL) / 4);
    const uint32_t gsnpsid = gbl.va[0x120 / 4];
    const uint32_t gver = gbl.va[0x1a0 / 4];
    const uint32_t ip = gsnpsid >> 16;
    const bool needsCoreReset = (ip == 0x5533u) || (ip == 0x3331u && gver < 0x3139302au);

    if (host) {
        // Mask device event interrupt and halt device controller if running
        gbl.va[0x408 / 4] = gbl.va[0x408 / 4] | (1u << 31);
        barrier();
        const uint32_t dctl0 = gbl.va[0x704 / 4] & ~(0xfu << 5);
        if (dctl0 & (1u << 31)) {
            gbl.va[0x704 / 4] = dctl0 & ~(1u << 31);
            barrier();
            for (unsigned i = 0; i < 1000 && !(gbl.va[0x70c / 4] & (1u << 22)); ++i) IODelay(100);
        }

        // Clear device VBUS override bits in QSCRATCH
        qs[0x30 / 4] = qs[0x30 / 4] & ~(1u << 24);
        qs[0x10 / 4] = qs[0x10 / 4] & ~((1u << 20) | (1u << 28));
        barrier();
    }
    const int usb3Mode = host ? __atomic_load_n(&gUsb3Requested, __ATOMIC_ACQUIRE) : 0;
    // Cold-boot CNR recovery: strictly outside the usb3Mode>0 && !dpOnly4Lane
    // branch. CNR and RS must come from xHCI operational registers (USBSTS /
    // USBCMD), never DWC3 global GSTS/GCTL. Without a valid xHCI mapping this
    // degrades to read-only diagnostics with no recovery writes.
    if (host && usb3Mode > 0 && !DpPhy::gPhy.dpOnly4Lane) {
        // Clear UX_EXIT_PX (bit 27) and SUSPHY (bit 17) before PHY init per Linux dwc3_ss_phy_setup.
        gbl.va[0x2c0 / 4] = gbl.va[0x2c0 / 4] & ~((1u << 27) | (1u << 17));
        barrier();
        (void)Usb3Phy::start(qs, usb3Mode == 2, usb3Mode == 5);
    }
    if (!host && Usb3Phy::state.suspendAfterStart) {
        // Undo the host setting while PIPE is still selected, before CDC clock recovery.
        gbl.va[0x2c0 / 4] = gbl.va[0x2c0 / 4] & ~(1u << 17);
        barrier();
        printf("TB710FU OTG: SUSPHY exit pipe=%08x\n", gbl.va[0x2c0 / 4]);
    }
    if (!host && Usb3Phy::state.ready && ip == 0x3331u &&
        !configureHostLink(gbl.va, qs, false, false)) {
        printf("TB710FU OTG: USB31 link readback failed host=0\n");
        unmapMmio(scratch);
        unmapMmio(gbl);
        return false;
    }
    const bool restoreUtmi = host ? !Usb3Phy::state.ready : Usb3Phy::state.ready;
    if (restoreUtmi && !selectPipeClock(qs, false)) {
        unmapMmio(scratch);
        unmapMmio(gbl);
        return false;
    }

    volatile uint32_t *gctl = gbl.va + (0x110 / 4);
    if (host) {
        // UniXNU/QcomDwc3 host entry sequence: reset core together with both PHYs
        // so the eUSB2/PIPE wrappers leave Device state cleanly for hubs & SSDs.
        *gctl = *gctl | (1u << 11);
        gbl.va[0x200 / 4] = gbl.va[0x200 / 4] | (1u << 31);
        if (Usb3Phy::state.ready) gbl.va[0x2c0 / 4] = gbl.va[0x2c0 / 4] | (1u << 31);
        barrier();
        IOSleep(50);
        gbl.va[0x200 / 4] = gbl.va[0x200 / 4] & ~(1u << 31);
        if (Usb3Phy::state.ready) gbl.va[0x2c0 / 4] = gbl.va[0x2c0 / 4] & ~(1u << 31);
        barrier();
        IOSleep(50);
        *gctl = *gctl & ~(1u << 11);
        barrier();

        // Clear SUSPHY/LPM before configuring link & host quirks.
        gbl.va[0x200 / 4] = gbl.va[0x200 / 4] & ~((1u << 6) | (1u << 8));
        gbl.va[0x2c0 / 4] = gbl.va[0x2c0 / 4] & ~((1u << 27) | (1u << 17));
        barrier();

        // Hold 5 Gbps Gen1 in modes 4 and 8 (default); mode 9 enables 10 Gbps Gen2.
        const bool forceGen1 = (usb3Mode == 4 || usb3Mode == 8);
        if (Usb3Phy::state.ready && ip == 0x3331u &&
            !configureHostLink(gbl.va, qs, true, forceGen1)) {
            printf("TB710FU OTG: USB31 link readback failed host=1\n");
            unmapMmio(scratch);
            unmapMmio(gbl);
            return false;
        }
        if (Usb3Phy::state.linkConfigured) {
            printf("TB710FU OTG: USB31 reset mode=%d gen1=%u dctl=%08x ltssm=%08x hw3=%08x\n",
                   usb3Mode, forceGen1 ? 1u : 0u, gbl.va[0x704 / 4], gbl.va[kLinkDebug], gbl.va[0x14c / 4]);
        }
    } else if (needsCoreReset) {
        *gctl = *gctl | (1u << 11);
        barrier();
        IOSleep(100);
        *gctl = *gctl & ~(1u << 11);
        barrier();
    }

    // snps,dis_u2_susphy_quirk, snps,dis_enblslpm_quirk, clear UX_EXIT_PX + SUSPHY
    gbl.va[0x200 / 4] = gbl.va[0x200 / 4] & ~((1u << 6) | (1u << 8));
    gbl.va[0x2c0 / 4] = gbl.va[0x2c0 / 4] & ~((1u << 27) | (1u << 17));
    barrier();

    auto &phy = Usb3Phy::state;
    if (host) {
        phy.guardEnumeration = (usb3Mode == 8 || usb3Mode == 9) && phy.ready && phy.linkConfigured;
        // Mode 7 tests post-start SUSPHY=1; Modes 8/9 keep SUSPHY=0 while host is
        // active so PIPE clock gating never stalls U3->U0 LFPS exit on SCSI/Bulk I/O.
        phy.suspendAfterStart = usb3Mode == 7 && phy.ready && phy.linkConfigured;
        if (!phy.sparseControl) {
            phy.savedSparse = gbl.va[0x12c / 4] & kSparseControl;
            phy.sparseControl = true;
        }
        if (!phy.guctl1Applied) {
            phy.savedGuctl1 = gbl.va[0x11c / 4] & kGuctl1HostMask;
            phy.guctl1Applied = true;
        }
        if (!phy.gfladjApplied) {
            phy.savedGfladj = gbl.va[0x630 / 4] & kGfladj30MhzMask;
            phy.savedGctlU2 = *gctl & kGctlU2RstEcn;
            phy.gfladjApplied = true;
        }
    }
    if (phy.sparseControl) {
        volatile uint32_t &reg = gbl.va[0x12c / 4];
        const uint32_t old = reg;
        const uint32_t wanted = host ? kSparseControl : phy.savedSparse;
        reg = (old & ~kSparseControl) | wanted;
        barrier();
        const uint32_t actual = reg;
        printf("TB710FU OTG: sparse host=%u guctl=%08x->%08x\n", host ? 1u : 0u, old, actual);
        if (host && !(actual & kSparseControl)) {
            unmapMmio(scratch);
            unmapMmio(gbl);
            return false;
        }
        if (!host) phy.sparseControl = false;
    }
    if (phy.guctl1Applied) {
        volatile uint32_t &reg1 = gbl.va[0x11c / 4];
        const uint32_t old1 = reg1;
        const bool applyEl23 = host && (ip == 0x3331u) && (gver >= 0x3137302au) && (gver != UINT32_MAX);
        uint32_t next1 = host ? ((old1 & ~kGuctl1HostBits) | kGuctl1HostBits)
                              : ((old1 & ~kGuctl1HostMask) | phy.savedGuctl1);
        if (applyEl23) next1 = (next1 & ~kGuctl1El23Mask) | kGuctl1El23Val;
        reg1 = next1;
        barrier();
        printf("TB710FU OTG: host quirks host=%u guctl1=%08x->%08x\n", host ? 1u : 0u, old1, reg1);
        if (!host) phy.guctl1Applied = false;
    }
    if (phy.gfladjApplied) {
        volatile uint32_t &gfl = gbl.va[0x630 / 4];
        const uint32_t oldGfl = gfl;
        gfl = (oldGfl & ~kGfladj30MhzMask) | (host ? kGfladj30MhzVal : phy.savedGfladj);
        *gctl = (*gctl & ~kGctlU2RstEcn) | (host ? kGctlU2RstEcn : phy.savedGctlU2);
        barrier();
        printf("TB710FU OTG: gfladj host=%u gfladj=%08x->%08x gctl=%08x\n", host ? 1u : 0u, oldGfl, gfl, *gctl);
        if (!host) phy.gfladjApplied = false;
    }

    // Set PRTCAPDIR (1=Host, 2=Device) per mainline Linux dwc3 on SM8650
    // Set GSBUSCFG0[31:16] = 0xbbbb (cacheable AXI reqinfo for dma-coherent Host DMA).
    if (host) {
        *gctl = (*gctl & ~((3u << 12) | (3u << 4))) | (1u << 12) | 1u;
        barrier();
        gbl.va[0x100 / 4] = (gbl.va[0x100 / 4] & 0x0000ffffu) | 0xbbbb0000u; // GSBUSCFG0: coherent AXI reqinfo
        gbl.va[0x12c / 4] = gbl.va[0x12c / 4] | (1u << 14); // GUCTL: HSTINAUTORETRY
        barrier();
        for (unsigned i = 0; i < 100 && (gbl.va[0x118 / 4] & 3u) != 1u; ++i) IODelay(100);
        IOSleep(20);
    } else {
        *gctl = (*gctl & ~(3u << 12)) | (2u << 12);
        barrier();
        for (unsigned poll = 0; poll < 100 && (gbl.va[0x118 / 4] & 3u); ++poll)
            IODelay(100);
    }

    printf("TB710FU OTG: dwc3 role=%s id=%08x ver=%08x gctl=%08x guctl=%08x guctl1=%08x gsts=%08x pipe=%08x u2=%08x qs=%08x/%08x/%08x\n",
           host ? "host" : "device", gsnpsid, gver, *gctl, gbl.va[0x12c / 4], gbl.va[0x11c / 4],
           gbl.va[0x118 / 4], gbl.va[0x2c0 / 4], gbl.va[0x200 / 4],
           qs[0x8 / 4], qs[0x10 / 4], qs[0x30 / 4]);

    const bool switched = ((*gctl >> 12) & 3u) == (host ? 1u : 2u) &&
                          (gbl.va[0x118 / 4] & 3u) == (host ? 1u : 0u);
    unmapMmio(scratch);
    unmapMmio(gbl);
    return switched;
}

// ---------------------------------------------------------------------------
// Runtime AppleUSBXHCI subclass (PAC-verified 427-slot vtable cloning)
// ---------------------------------------------------------------------------
class Tb710fuXhciMetaClass;
static Tb710fuXhciMetaClass *gXhciMeta = nullptr;
static void *gXhciVtable[tb710fu_otg_abi::kXhciSlotCount] __attribute__((aligned(16)));
static bool gXhciVtableReady = false;
static uint32_t gXhciDboff = 0;
static uint64_t gXhciLastDbAbs = 0;
static uint32_t gDb1Count = 0;
static uint32_t gSsResetRequests = 0;
static uint32_t gSsResetBefore = 0;
static uint32_t gSsResetWrite = 0;
static uint32_t gSsWriteCount = 0;
static uint32_t gSsWrites[8] = {};
static uint32_t gSsGuard = 0;
static uint32_t gSsBlocked = 0;

// Slot 7: getMetaClass()
static const OSMetaClass *tb710fu_xhci_getMetaClass(const void *)
{
    return reinterpret_cast<const OSMetaClass *>(gXhciMeta);
}

// Slot 292: defaultPowerState() -> always kPowerStateOn (3) while host nub exists
static unsigned long tb710fu_xhci_defaultPowerState(const void *)
{
    return 3ul;
}

// Slot 419: regRead64(uint64_t base, uint32_t offset) -> 2x32-bit low first
static uint64_t tb710fu_xhci_regRead64(void *, uint64_t base, uint32_t offset)
{
    volatile uint32_t *at = reinterpret_cast<volatile uint32_t *>(base + offset);
    const uint32_t low = at[0];
    const uint32_t high = at[1];
    return static_cast<uint64_t>(low) | (static_cast<uint64_t>(high) << 32);
}

// Slot 420: regWrite32(uint64_t base, uint32_t offset, uint32_t value)
// Enforce snps,usb2-lpm-disable (clear PORTPMSC1.HLE) and prevent USB2 Port 1 from
// entering U3 suspend (PLS=3) during enumeration.
static void tb710fu_xhci_regWrite32(void *, uint64_t base, uint32_t offset, uint32_t value)
{
    // Timestamp every doorbell ring (doorbell array is 0x400 bytes wide) so the
    // ISO timer can switch to a 100 us fast-poll window around recent transfers.
    if (gXhciDboff != 0u && offset >= gXhciDboff && offset < gXhciDboff + 0x400u) {
        __atomic_store_n(&gXhciLastDbAbs, mach_absolute_time(), __ATOMIC_RELEASE);
    }
    const uint32_t pageOff = static_cast<uint32_t>((base + offset) & 0xfffu);
    if (gXhciDboff != 0u && pageOff == ((gXhciDboff + 4u) & 0xfffu)) {
        __atomic_fetch_add(&gDb1Count, 1u, __ATOMIC_RELAXED);
    }
    if (pageOff == 0x430u) {
        const uint32_t idx = __atomic_fetch_add(&gSsWriteCount, 1u, __ATOMIC_RELAXED);
        if (idx < 8u) __atomic_store_n(&gSsWrites[idx], value, __ATOMIC_RELAXED);
        // Without ArmDTPlatform's USB power tree, prevent Port 2 from suspending an active
        // connected SuperSpeed link to U3. With the power tree, defer to IOUSBHostFamily
        // (matches UniXNU/QcomDwc3 commit 61dec8a7).
        if (!platformPowerTree()) {
            const uint32_t oldVal = *reinterpret_cast<volatile uint32_t *>(base + offset);
            const bool activeConn = (oldVal & 3u) == 3u;
            const bool reqSuspendU3 = ((value & (1u << 9)) != 0u) && ((value & (1u << 16)) != 0u) &&
                                      (((value >> 5) & 0xfu) == 3u);
            if ((activeConn && reqSuspendU3) ||
                ((value & 0x800101f2u) == 0x00010060u && __atomic_load_n(&gSsGuard, __ATOMIC_ACQUIRE))) {
                value &= ~0x000101e0u;
                __atomic_fetch_add(&gSsBlocked, 1u, __ATOMIC_RELAXED);
            }
        }
    }
    if (pageOff == 0x430u && (value & ((1u << 31) | (1u << 4)))) {
        // Capture the first Port 2 reset request without changing the write.
        if (__atomic_fetch_add(&gSsResetRequests, 1u, __ATOMIC_RELAXED) == 0) {
            const uint32_t before = *reinterpret_cast<volatile uint32_t *>(base + offset);
            __atomic_store_n(&gSsResetBefore, before, __ATOMIC_RELAXED);
            __atomic_store_n(&gSsResetWrite, value, __ATOMIC_RELAXED);
        }
    } else if (pageOff == 0x434u) {
        // PORTPMSC2: enforce snps,dis-u1-entry-quirk / snps,dis-u2-entry-quirk (clear U1/U2 timeouts & FLA)
        value &= ~0x0001ffffu;
    } else if (pageOff == 0x424u) {
        // PORTPMSC1: disable USB2 Hardware LPM (HLE bit 3) per SM8650 DTB snps,usb2-lpm-disable
        value &= ~(1u << 3);
    } else if (pageOff == 0x420u && !platformPowerTree()) {
        // PORTSC1 fallback when platform-pm-tree=0: block U3 suspend transitions (LWS=1, PLS=3)
        if ((value & (1u << 16)) && (((value >> 5) & 0xfu) == 3u)) {
            value &= ~((1u << 16) | (0xfu << 5));
        }
    }
    volatile uint32_t *at = reinterpret_cast<volatile uint32_t *>(base + offset);
    *at = value;
    barrier();
}

// Slot 421: regWrite64(uint64_t base, uint32_t offset, uint64_t value) -> hi-lo quirk
static void tb710fu_xhci_regWrite64(void *, uint64_t base, uint32_t offset, uint64_t value)
{
    volatile uint32_t *at = reinterpret_cast<volatile uint32_t *>(base + offset);
    at[1] = static_cast<uint32_t>(value >> 32);
    barrier();
    at[0] = static_cast<uint32_t>(value);
    barrier();
}

// Placement-new helper: invokes IOService(const OSMetaClass *) only (AppleUSBHostController
// and AppleUSBXHCI ctors do nothing else except set their vtable pointer).
struct Tb710fuXhciCtorHelper : public IOService {
    explicit Tb710fuXhciCtorHelper(const OSMetaClass *m) : IOService(m) {}
    static void *operator new(size_t, void *p) noexcept { return p; }
};

static constexpr char kXhciBundle[] = "com.apple.driver.usb.AppleUSBXHCI";

static kalloc_type_view_t xhciAllocationType()
{
    auto *collection = static_cast<kernel_mach_header_t *>(PE_get_kc_header(KCKindPrimary));
    if (!collection || collection->magic != MH_MAGIC_64 || collection->filetype != MH_FILESET)
        return nullptr;
    const auto *cursor = reinterpret_cast<const uint8_t *>(collection + 1);
    size_t remaining = collection->sizeofcmds;
    for (uint32_t index = 0; index < collection->ncmds; ++index) {
        if (remaining < sizeof(load_command)) return nullptr;
        const auto *command = reinterpret_cast<const load_command *>(cursor);
        const size_t length = command->cmdsize;
        if (length < sizeof(load_command) || length > remaining || (length & 7u)) return nullptr;
        cursor += length;
        remaining -= length;
        if (command->cmd != LC_FILESET_ENTRY) continue;
        if (length < sizeof(fileset_entry_command)) return nullptr;
        const auto *entry = reinterpret_cast<const fileset_entry_command *>(command);
        const size_t offset = entry->entry_id.offset;
        if (offset < sizeof(*entry) || offset >= length) return nullptr;
        const auto *name = reinterpret_cast<const char *>(entry) + offset;
        if (length - offset < sizeof(kXhciBundle) ||
            memcmp(name, kXhciBundle, sizeof(kXhciBundle)) != 0) continue;
        auto *header = reinterpret_cast<kernel_mach_header_t *>(entry->vmaddr);
        if (!header || header->magic != MH_MAGIC_64) return nullptr;
        const auto *section = getsectbynamefromheader(header, KALLOC_TYPE_SEGMENT, "__kalloc_type");
        if (!section || !section->addr || section->size % sizeof(kalloc_type_view)) return nullptr;
        auto *views = reinterpret_cast<kalloc_type_view_t>(section->addr);
        kalloc_type_view_t match = nullptr;
        for (size_t slot = 0; slot < section->size / sizeof(*views); ++slot) {
            auto *view = &views[slot];
            if (!view->kt_zv.zv_name || strcmp(view->kt_zv.zv_name, "site.AppleUSBXHCI")) continue;
            if (match || kalloc_type_size(view) != tb710fu_otg_abi::kXhciInstanceSize) return nullptr;
            match = view;
        }
        return match;
    }
    return nullptr;
}

class Tb710fuXhciMetaClass : public OSMetaClass {
    kalloc_type_view_t const allocationType;
public:
    Tb710fuXhciMetaClass(const OSMetaClass *superMeta, kalloc_type_view_t type)
        : OSMetaClass("Tb710fuXhci", superMeta, tb710fu_otg_abi::kXhciInstanceSize),
          allocationType(type) {}
    static void *operator new(size_t, void *p) noexcept { return p; }

    OSObject *alloc() const override
    {
        if (!gXhciVtableReady || !allocationType) return nullptr;
        void *mem = OSObject_typed_operator_new(allocationType, tb710fu_otg_abi::kXhciInstanceSize);
        if (!mem) return nullptr;
        bzero(mem, tb710fu_otg_abi::kXhciInstanceSize);
        new (mem) Tb710fuXhciCtorHelper(this);
        void *signedVt = ptrauth_sign_unauthenticated(
            &gXhciVtable[0],
            ptrauth_key_cxx_vtable_pointer,
            ptrauth_blend_discriminator(mem, tb710fu_otg_abi::kXhciVtablePtrDiv));
        *reinterpret_cast<void **>(mem) = signedVt;
        instanceConstructed();
        printf("TB710FU OTG: xhci constructed instances=%u\n", getInstanceCount());
        return reinterpret_cast<OSObject *>(mem);
    }
};

static bool buildXhciVtable(const OSMetaClass *appleXhciMeta)
{
    using namespace tb710fu_otg_abi;
    constexpr uint32_t kSlotReleaseInt = tb710fu_otg_abi::kSlotReleaseInt;
    constexpr uint32_t kSlotGetMetaClass = tb710fu_otg_abi::kSlotGetMetaClass;
    constexpr uint32_t kSlotDefaultPowerState = tb710fu_otg_abi::kSlotDefaultPowerState;
    constexpr uint32_t kSlotRegRead64 = tb710fu_otg_abi::kSlotRegRead64;
    constexpr uint32_t kSlotRegWrite32 = tb710fu_otg_abi::kSlotRegWrite32;
    constexpr uint32_t kSlotRegWrite64 = tb710fu_otg_abi::kSlotRegWrite64;
    if (!appleXhciMeta) return false;
    if (appleXhciMeta->getClassSize() != kXhciInstanceSize) {
        printf("TB710FU OTG: AppleUSBXHCI size mismatch got=0x%x want=0x%x\n",
               appleXhciMeta->getClassSize(), kXhciInstanceSize);
        return false;
    }

    const intptr_t origAddr = reinterpret_cast<intptr_t>(appleXhciMeta) + kXhciVtableDelta;
    void *const *origVtable = reinterpret_cast<void *const *>(origAddr);

    // Self-check: verify slot 2 (OSObject::release(int)) authenticates cleanly against our own IOService vtable!
    IOService *plat = IOService::getPlatform();
    void *platVtRaw = *reinterpret_cast<void **>(plat);
    void **ioSvcVtable = reinterpret_cast<void **>(
        ptrauth_auth_data(platVtRaw,
                          ptrauth_key_cxx_vtable_pointer,
                          ptrauth_blend_discriminator(plat, kXhciVtablePtrDiv)));
    void *expectRelease = ptrauth_auth_function(
        ioSvcVtable[kSlotReleaseInt],
        ptrauth_key_function_pointer,
        ptrauth_blend_discriminator(&ioSvcVtable[kSlotReleaseInt], kXhciSlotDiversity[kSlotReleaseInt]));
    void *gotRelease = ptrauth_auth_function(
        const_cast<void *>(origVtable[kSlotReleaseInt]),
        ptrauth_key_function_pointer,
        ptrauth_blend_discriminator(const_cast<void *>(static_cast<const void *>(&origVtable[kSlotReleaseInt])),
                                    kXhciSlotDiversity[kSlotReleaseInt]));
    if (expectRelease != gotRelease) {
        printf("TB710FU OTG: vtable self-check failed expect=%p got=%p\n", expectRelease, gotRelease);
        return false;
    }

    // Re-sign all 427 slots into gXhciVtable
    for (uint32_t i = 0; i < kXhciSlotCount; ++i) {
        const uint16_t div = kXhciSlotDiversity[i];
        void *src = const_cast<void *>(origVtable[i]);
        if (!src) {
            gXhciVtable[i] = nullptr;
            continue;
        }
        gXhciVtable[i] = ptrauth_auth_and_resign(
            src,
            ptrauth_key_function_pointer,
            ptrauth_blend_discriminator(const_cast<void *>(static_cast<const void *>(&origVtable[i])), div),
            ptrauth_key_function_pointer,
            ptrauth_blend_discriminator(&gXhciVtable[i], div));
    }

    // Override slots 7, 292, 419, 420, 421
    auto installOverride = [](uint32_t slot, void *fn) {
        const uint16_t div = kXhciSlotDiversity[slot];
        gXhciVtable[slot] = ptrauth_auth_and_resign(
            fn,
            ptrauth_key_function_pointer,
            0,
            ptrauth_key_function_pointer,
            ptrauth_blend_discriminator(&gXhciVtable[slot], div));
    };
    installOverride(kSlotGetMetaClass, reinterpret_cast<void *>(&tb710fu_xhci_getMetaClass));
    installOverride(kSlotDefaultPowerState, reinterpret_cast<void *>(&tb710fu_xhci_defaultPowerState));
    installOverride(kSlotRegRead64, reinterpret_cast<void *>(&tb710fu_xhci_regRead64));
    installOverride(kSlotRegWrite32, reinterpret_cast<void *>(&tb710fu_xhci_regWrite32));
    installOverride(kSlotRegWrite64, reinterpret_cast<void *>(&tb710fu_xhci_regWrite64));

    // Self-check the WorkLoop accessor against the 26C5035r diversity table:
    // slot 215 is AppleUSBHostController::getWorkLoop() (diversity 0x638e).
    constexpr uint32_t kSlotGetWorkLoop = tb710fu_otg_abi::kSlotGetWorkLoop;
    static const uint32_t kRequiredSlots[] = { kSlotGetWorkLoop };
    for (unsigned index = 0; index < sizeof(kRequiredSlots) / sizeof(kRequiredSlots[0]); ++index) {
        const uint32_t slot = kRequiredSlots[index];
        if (!gXhciVtable[slot]) {
            printf("TB710FU OTG: AppleUSBXHCI vtable slot %u missing, keeping CDC\n", slot);
            return false;
        }
        void *fn = ptrauth_auth_function(
            gXhciVtable[slot],
            ptrauth_key_function_pointer,
            ptrauth_blend_discriminator(&gXhciVtable[slot], kXhciSlotDiversity[slot]));
        if (!fn) {
            printf("TB710FU OTG: AppleUSBXHCI vtable slot %u failed PAC auth\n", slot);
            return false;
        }
    }

    gXhciVtableReady = true;
    printf("TB710FU OTG: cloned AppleUSBXHCI vtable (427 slots verified, 5 overrides installed)\n");
    return true;
}

} // namespace

// ---------------------------------------------------------------------------
// USB Host Nub (device memory [0x0a600000, 0x8000) + GIC SPI 165)
// ---------------------------------------------------------------------------
static volatile uint32_t gOtgIrqCount = 0;
static volatile uint32_t gSecondaryKicks = 0;
static IOSimpleLock *gOtgIrqLock = nullptr;
// AppleUSBXHCI registers three logical interrupters (sources 0..2) on this nub.
// All three share physical level SPI 165; pending IMAN state drives the dispatch.
constexpr unsigned kXhciIrCount = 3;
constexpr uint32_t kImanPendingEnabled = 3u;

class Tb710fuUsbHostNub : public IOService {
    OSDeclareDefaultStructors(Tb710fuUsbHostNub)
    struct Source {
        IOInterruptAction handler;
        OSObject *target;
        void *refCon;
        uint32_t delivered;
        bool running;
    };
    static Tb710fuUsbHostNub *gActive;
    static bool gSpiAttached;
    static bool gSpiMasked;
    Source sources[kXhciIrCount] = {};
    uint32_t enabledMask = 0;
    uint32_t registeredMask = 0;
    const volatile uint32_t *runtime = nullptr;

    // SPI 165 is level-sensitive: mask it whenever any of the three interrupters
    // is disabled while its IMAN still reports pending+enabled, to prevent a storm.
    static void updateSpiMask()
    {
        bool blocked = false;
        if (gActive && gActive->runtime) {
            for (unsigned i = 0; i < kXhciIrCount; ++i) {
                if (!(gActive->enabledMask & (1u << i)) &&
                    (gActive->runtime[8u * (i + 1u)] & kImanPendingEnabled) == kImanPendingEnabled) {
                    blocked = true;
                    break;
                }
            }
        }
        const bool masked = !gActive || !gActive->enabledMask || blocked;
        if (gSpiAttached && masked != gSpiMasked && !armcpu_spi_mask(kUsbIrq, masked)) {
            gSpiMasked = masked;
        }
    }

    static void spiIsr(void *)
    {
        __atomic_fetch_add(&gOtgIrqCount, 1u, __ATOMIC_RELAXED);
        bool dispatched = false;
        for (unsigned i = 0; i < kXhciIrCount; ++i) {
            Tb710fuUsbHostNub *nub = nullptr;
            IOInterruptAction handler = nullptr;
            OSObject *target = nullptr;
            void *refCon = nullptr;
            {
                const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
                nub = gActive;
                // IMAN[i] at runtime + 0x20 * (i + 1): IP&IE == 3.
                if (nub && nub->runtime && (nub->enabledMask & (1u << i)) &&
                    !nub->sources[i].running && nub->sources[i].handler &&
                    (nub->runtime[8u * (i + 1u)] & kImanPendingEnabled) == kImanPendingEnabled) {
                    Source &entry = nub->sources[i];
                    handler = entry.handler;
                    target = entry.target;
                    refCon = entry.refCon;
                    entry.running = true;
                    ++entry.delivered;
                    dispatched = true;
                }
                IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
            }
            if (handler) {
                handler(target, refCon, nub, static_cast<int>(i));
                const auto st2 = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
                nub->sources[i].running = false;
                IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, st2);
            }
        }
        if (!dispatched) {
            const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
            updateSpiMask();
            IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
        }
    }

    void drain(unsigned source)
    {
        if (source >= kXhciIrCount) return;
        for (;;) {
            const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
            const bool running = sources[source].running;
            IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
            if (!running) return;
            IOSleep(1);
        }
    }

    IOReturn setSourceEnabled(int source, bool enabled)
    {
        const unsigned idx = static_cast<unsigned>(source);
        if (idx >= kXhciIrCount) return kIOReturnBadArgument;
        const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
        if (enabled && sources[idx].handler) enabledMask |= 1u << idx;
        else enabledMask &= ~(1u << idx);
        updateSpiMask();
        IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
        return kIOReturnSuccess;
    }

public:
    static void route(Tb710fuUsbHostNub *nub,
                      const volatile uint32_t *rtRegs = nullptr)
    {
        const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
        Tb710fuUsbHostNub *old = gActive;
        if (nub) {
            nub->runtime = rtRegs;
        }
        gActive = nub;
        if (!nub) {
            gSpiMasked = false; // force updateSpiMask() to mask the physical line below
            (void)armcpu_spi_mask(kUsbIrq, true);
            gSpiMasked = true;
        } else {
            updateSpiMask();
        }
        IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
        if (old && !nub) {
            for (unsigned i = 0; i < kXhciIrCount; ++i) old->drain(i);
            const auto st2 = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
            old->enabledMask = 0;
            old->registeredMask = 0;
            for (unsigned i = 0; i < kXhciIrCount; ++i) old->sources[i] = {};
            old->runtime = nullptr;
            IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, st2);
        }
    }

    IOReturn getInterruptType(int source, int *interruptType) override
    {
        if (static_cast<unsigned>(source) >= kXhciIrCount || !interruptType) return kIOReturnBadArgument;
        *interruptType = kIOInterruptTypeLevel;
        return kIOReturnSuccess;
    }

    IOReturn registerInterrupt(int source, OSObject *t, IOInterruptAction h, void *r) override
    {
        const unsigned idx = static_cast<unsigned>(source);
        if (idx >= kXhciIrCount || !h || !runtime) return kIOReturnBadArgument;
        if (!gSpiAttached) {
            if (!armcpu_spi_attach || !armcpu_spi_mask) return kIOReturnUnsupported;
            uint32_t flags = 0;
            uint64_t token = 0;
            const int rc = armcpu_spi_attach(kUsbIrq, false, &Tb710fuUsbHostNub::spiIsr, nullptr, &flags, &token);
            if (rc != 0) return kIOReturnError;
            const auto st = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
            gSpiAttached = true;
            gSpiMasked = true; // armcpu_spi_attach leaves the line masked until a source is enabled
            updateSpiMask();
            IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, st);
        }
        const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
        sources[idx].target = t;
        sources[idx].refCon = r;
        sources[idx].handler = h;
        registeredMask |= 1u << idx;
        updateSpiMask();
        IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
        return kIOReturnSuccess;
    }

    IOReturn unregisterInterrupt(int source) override
    {
        const unsigned idx = static_cast<unsigned>(source);
        if (idx >= kXhciIrCount) return kIOReturnBadArgument;
        const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
        enabledMask &= ~(1u << idx);
        registeredMask &= ~(1u << idx);
        sources[idx].handler = nullptr;
        updateSpiMask();
        IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
        drain(idx);
        printf("TB710FU OTG: interrupt %d unregistered\n", source);
        return kIOReturnSuccess;
    }

    IOReturn enableInterrupt(int source) override
    {
        return setSourceEnabled(source, true);
    }

    IOReturn disableInterrupt(int source) override
    {
        return setSourceEnabled(source, false);
    }

    static bool dispatchSecondary()
    {
        bool any = false;
        for (unsigned i = 1; i < kXhciIrCount; ++i) {
            Tb710fuUsbHostNub *nub = nullptr;
            IOInterruptAction handler = nullptr;
            OSObject *target = nullptr;
            void *refCon = nullptr;
            {
                const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
                nub = gActive;
                if (nub && nub->runtime && (nub->enabledMask & (1u << i)) &&
                    !nub->sources[i].running && nub->sources[i].handler &&
                    (nub->runtime[8u * (i + 1u)] & kImanPendingEnabled) == kImanPendingEnabled) {
                    Source &entry = nub->sources[i];
                    handler = entry.handler;
                    target = entry.target;
                    refCon = entry.refCon;
                    entry.running = true;
                    ++entry.delivered;
                    any = true;
                    __atomic_fetch_add(&gSecondaryKicks, 1u, __ATOMIC_RELAXED);
                }
                IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
            }
            if (!handler) continue;
            handler(target, refCon, nub, static_cast<int>(i));
            const auto st2 = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
            nub->sources[i].running = false;
            updateSpiMask();
            IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, st2);
        }
        return any;
    }

    void snapshotInterrupts(uint32_t (&delivered)[kXhciIrCount], uint32_t &enabled)
    {
        const auto state = IOSimpleLockLockDisableInterrupt(gOtgIrqLock);
        enabled = enabledMask;
        for (unsigned i = 0; i < kXhciIrCount; ++i) delivered[i] = sources[i].delivered;
        IOSimpleLockUnlockEnableInterrupt(gOtgIrqLock, state);
    }
};
OSDefineMetaClassAndStructors(Tb710fuUsbHostNub, IOService)
Tb710fuUsbHostNub *Tb710fuUsbHostNub::gActive = nullptr;
bool Tb710fuUsbHostNub::gSpiAttached = false;
bool Tb710fuUsbHostNub::gSpiMasked = false;

// Cold-boot CNR / xHCI force-start diagnostics published by Tb710fuOtgStatus.
// Declared before the status service so publishState() can read them.
static uint32_t gXhciUsbcmdBefore = 0;
static uint32_t gXhciUsbstsBefore = 0;
static uint32_t gXhciUsbcmdAfter = 0;
static uint32_t gXhciUsbstsAfter = 0;
static uint32_t gXhciCnrForceStart = 0;
static uint32_t gColdBootClocksBefore = 0;
static uint32_t gColdBootPhyBefore = 0;
static uint32_t gColdBootEusb2Step = 0;

// ---------------------------------------------------------------------------
// IORegistry Status Service (visible via `ioreg -r -c Tb710fuOtgStatus`)
// ---------------------------------------------------------------------------
class Tb710fuOtgStatus : public IOService {
    OSDeclareDefaultStructors(Tb710fuOtgStatus)
public:
    void publishState(int mode, int role, int stage, uint32_t ucsiStatus,
                      uint32_t usbcmd, uint32_t usbsts, uint32_t portsc1, uint32_t portsc2,
                      uint32_t devCount, uint32_t lastVidPid,
                      const uint32_t (&irqDelivered)[kXhciIrCount], uint32_t irqEnabledMask)
    {
        setProperty("Tb710fuOtgMode", static_cast<uint64_t>(mode), 32);
        setProperty("Tb710fuOtgRole", role == kRoleHost ? "host" :
                    role == kRoleDevice ? "device" : "blocked");
        setProperty("Tb710fuOtgStage", static_cast<uint64_t>(stage), 32);
        setProperty("Tb710fuOtgUcsiStatus", static_cast<uint64_t>(ucsiStatus), 32);
        setProperty("Tb710fuOtgXhciUsbcmd", static_cast<uint64_t>(usbcmd), 32);
        setProperty("Tb710fuOtgXhciUsbsts", static_cast<uint64_t>(usbsts), 32);
        setProperty("Tb710fuOtgXhciUsbcmdBefore", static_cast<uint64_t>(gXhciUsbcmdBefore), 32);
        setProperty("Tb710fuOtgXhciUsbstsBefore", static_cast<uint64_t>(gXhciUsbstsBefore), 32);
        setProperty("Tb710fuOtgXhciUsbcmdAfter", static_cast<uint64_t>(gXhciUsbcmdAfter), 32);
        setProperty("Tb710fuOtgXhciUsbstsAfter", static_cast<uint64_t>(gXhciUsbstsAfter), 32);
        setProperty("Tb710fuOtgXhciCnrForceStart", static_cast<uint64_t>(gXhciCnrForceStart), 32);
        setProperty("Tb710fuOtgColdBootCnrDiag", static_cast<uint64_t>(
            static_cast<uint32_t>(Usb3Phy::gColdBootCnrDiag)), 32);
        setProperty("Tb710fuOtgColdBootCnrStep", static_cast<uint64_t>(Usb3Phy::gColdBootCnrStep), 32);
        setProperty("Tb710fuOtgColdBootClocksBefore", static_cast<uint64_t>(gColdBootClocksBefore), 32);
        setProperty("Tb710fuOtgColdBootPhyBefore", static_cast<uint64_t>(gColdBootPhyBefore), 32);
        setProperty("Tb710fuOtgColdBootEusb2Step", static_cast<uint64_t>(gColdBootEusb2Step), 32);
        setProperty("Tb710fuOtgXhciPortsc1", static_cast<uint64_t>(portsc1), 32);
        setProperty("Tb710fuOtgXhciPortsc2", static_cast<uint64_t>(portsc2), 32);
        setProperty("Tb710fuOtgDevices", static_cast<uint64_t>(devCount), 32);
        setProperty("Tb710fuOtgUsb3PhyReady", Usb3Phy::state.ready);
        setProperty("Tb710fuOtgUsb3Reverse", Usb3Phy::state.reverse);
        setProperty("Tb710fuOtgPlatformPmTree", platformPowerTree());
        setProperty("Tb710fuOtgUsb3ResetRequests", static_cast<uint64_t>(__atomic_load_n(&gSsResetRequests, __ATOMIC_RELAXED)), 32);
        setProperty("Tb710fuOtgUsb3ResetBefore", static_cast<uint64_t>(__atomic_load_n(&gSsResetBefore, __ATOMIC_RELAXED)), 32);
        setProperty("Tb710fuOtgUsb3ResetWrite", static_cast<uint64_t>(__atomic_load_n(&gSsResetWrite, __ATOMIC_RELAXED)), 32);
        setProperty("Tb710fuOtgLastVidPid", static_cast<uint64_t>(lastVidPid), 32);
        setProperty("Tb710fuOtgIrqCount", static_cast<uint64_t>(__atomic_load_n(&gOtgIrqCount, __ATOMIC_RELAXED)), 32);
        setProperty("Tb710fuOtgSecondaryKicks", static_cast<uint64_t>(__atomic_load_n(&gSecondaryKicks, __ATOMIC_RELAXED)), 32);
        setProperty("Tb710fuOtgDb1Count", static_cast<uint64_t>(__atomic_load_n(&gDb1Count, __ATOMIC_RELAXED)), 32);
        uint32_t irqStats[kXhciIrCount + 1u] = { irqDelivered[0], irqDelivered[1], irqDelivered[2], irqEnabledMask };
        (void)irqStats;
        if (OSData *d = OSData::withBytes(irqStats, sizeof(irqStats))) {
            setProperty("Tb710fuOtgIrqStats", d);
            d->release();
        }
    }
};
OSDefineMetaClassAndStructors(Tb710fuOtgStatus, IOService)

namespace {

// ---------------------------------------------------------------------------
// Role Manager
// ---------------------------------------------------------------------------
static uint32_t gOtgMode = 0;
static IOLock *gRoleLock = nullptr;
static int gRoleWanted = kRoleDevice;
static int gRoleApplied = kRoleDevice;
// Only valid UCSI reports set this, under gRoleLock. A missing report or a
// peripheral that has not enumerated yet is not a cable disconnect.
static bool gCableDetached = false;
static int gOtgStage = 0;
static uint32_t gLastUcsiStatus = 0;
static Tb710fuUsbHostNub *gHostNub = nullptr;
static IOService *gHostCtrl = nullptr;
static Tb710fuOtgStatus *gStatusSvc = nullptr;
static MmioRegion gXhciRegs = {};

// ---------------------------------------------------------------------------
// Host ISO Services: Interrupter 1/2 dispatch on AppleUSBXHCI's WorkLoop
// (mirrors UniXNU/QcomDwc3). The timer calls AppleUSBXHCI's own registered
// sources[1..2] handlers; the physical SPI ISR handles all sources by IMAN state.
// No GIC ISPENDR and no independent polling kernel thread.
// ---------------------------------------------------------------------------
static IOTimerEventSource *gSecondaryTimer = nullptr;
static uint64_t gHostIsoLastActivity = 0;
static bool gHostIsoServicesUp = false;
static volatile bool gHostRoleActive = false;
static uint64_t gIdleWindowAbs = 0; // 20 ms converted to mach_absolute_time ticks
static void stopHostIsoServices();
static bool terminateAndWaitForDetach(IOService *service, const char *label);

static bool hostIsoRunnable()
{
    return __atomic_load_n(&gHostIsoServicesUp, __ATOMIC_ACQUIRE) &&
           __atomic_load_n(&gHostRoleActive, __ATOMIC_ACQUIRE) && gHostCtrl &&
           !gHostCtrl->isInactive() && gHostCtrl->getPowerState() == 3ul;
}

static void tb710fu_secondaryTimerAction(OSObject *, IOTimerEventSource *timer)
{
    // Only a live service/controller aborts; a controller that is not at power
    // state 3 yet (or transiently) must still re-arm the timer below.
    if (!__atomic_load_n(&gHostIsoServicesUp, __ATOMIC_ACQUIRE) || !gHostCtrl ||
        gHostCtrl->isInactive() || !timer) return;
    bool progress = false;
    if (hostIsoRunnable()) progress = Tb710fuUsbHostNub::dispatchSecondary();
    const uint64_t now = mach_absolute_time();
    if (progress) gHostIsoLastActivity = now;
    const uint64_t dbAbs = __atomic_load_n(&gXhciLastDbAbs, __ATOMIC_ACQUIRE);
    const uint64_t latest = dbAbs > gHostIsoLastActivity ? dbAbs : gHostIsoLastActivity;
    const bool fast = latest != 0ull && now >= latest &&
                      (now - latest) < __atomic_load_n(&gIdleWindowAbs, __ATOMIC_ACQUIRE);
    // 1 ms idle poll: AppleUSBAudio runs 1 ms service intervals, so a longer
    // timeout after the fast window drains underruns the first isoch frame.
    if (__atomic_load_n(&gHostIsoServicesUp, __ATOMIC_ACQUIRE) && gHostCtrl &&
        !gHostCtrl->isInactive())
        timer->setTimeoutUS(fast ? 100u : 1000u);
}

static bool startHostIsoServices(IOService *host)
{
    stopHostIsoServices();
    if (!host) return false;
    IOWorkLoop *loop = host->getWorkLoop();
    gSecondaryTimer = IOTimerEventSource::timerEventSource(host, &tb710fu_secondaryTimerAction);
    const bool ok = loop && gSecondaryTimer &&
                    loop->addEventSource(gSecondaryTimer) == kIOReturnSuccess;
    if (!ok) {
        printf("TB710FU OTG: host ISO services failed loop=%p timer=%p\n",
               loop, gSecondaryTimer);
        stopHostIsoServices();
        return false;
    }
    __atomic_store_n(&gXhciLastDbAbs, 0ull, __ATOMIC_RELEASE);
    gHostIsoLastActivity = mach_absolute_time();
    nanoseconds_to_absolutetime(20ull * 1000 * 1000, &gIdleWindowAbs);
    __atomic_store_n(&gHostRoleActive, true, __ATOMIC_RELEASE);
    __atomic_store_n(&gHostIsoServicesUp, true, __ATOMIC_RELEASE);
    gSecondaryTimer->setTimeoutMS(1);
    return true;
}


static constexpr const char *kTbPmForcedKey = "tb710fu-usb-pm-forced";

static void attachNubPower(Tb710fuUsbHostNub *nub)
{
    static IOPMPowerState kStates[2] = {
        {1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0},
        {1, kIOPMDeviceUsable, kIOPMPowerOn, 0, 0, 0, 0, 0, 0, 0, 0, 0},
    };
    IOService *platform = IOService::getPlatform();
    if (!nub || !platform) return;
    nub->PMinit();
    platform->joinPMtree(nub);
    if (nub->registerPowerDriver(nub, kStates, 2) == kIOReturnSuccess) {
        nub->makeUsable();
        (void)nub->changePowerStateTo(1);
        (void)nub->changePowerStateToPriv(1);
    }
}

// Recursively hold the entire xHCI host subtree (root ports, hubs, hub ports,
// downstream devices, and USB class drivers) powered on (UniXNU/QcomDwc3 + caihong).
static void walkHostTreePower(IOService *parent, unsigned depth)
{
    if (!parent || depth > 16u) return;
    OSIterator *it = parent->getChildIterator(gIOServicePlane);
    if (!it) return;
    while (OSObject *obj = it->getNextObject()) {
        IOService *svc = OSDynamicCast(IOService, obj);
        if (!svc || svc->isInactive() || svc->metaCast("IOUserClient")) continue;
        const bool hasPm = (svc->getProperty("IOPowerManagement") != nullptr);
        if (svc->metaCast("AppleUSBHostPort")) {
            (void)svc->setIdleTimerPeriod(0);
            if (hasPm) {
                const bool first = !svc->getProperty(kTbPmForcedKey);
                if (svc->getPowerState() < 3ul) {
                    svc->makeUsable();
                    (void)svc->changePowerStateTo(3);
                    (void)svc->changePowerStateToPriv(3);
                    if (first && svc->getPowerState() < 3ul) {
                        (void)svc->powerStateWillChangeTo(kIOPMPowerOn, 3, svc);
                        (void)svc->setPowerState(3, svc);
                        (void)svc->powerStateDidChangeTo(kIOPMPowerOn, 3, svc);
                    }
                }
                if (first) svc->setProperty(kTbPmForcedKey, kOSBooleanTrue);
            }
        } else if (svc->metaCast("IOUSBHostDevice")) {
            if (hasPm && svc->getPowerState() < 2ul) {
                svc->makeUsable();
                (void)svc->changePowerStateTo(2);
                (void)svc->changePowerStateToPriv(2);
                if (!svc->getProperty(kTbPmForcedKey)) {
                    (void)svc->powerStateDidChangeTo(kIOPMPowerOn, 3, parent);
                    (void)svc->setPowerState(2, svc);
                    svc->setProperty(kTbPmForcedKey, kOSBooleanTrue);
                }
            }
        } else if (svc->metaCast("AppleUSBHub") || svc->metaCast("AppleUSBHostHub")) {
            if (hasPm) {
                const unsigned long targetPs = svc->maxCapabilityForDomainState(kIOPMPowerOn);
                if (targetPs > 0 && svc->getPowerState() < targetPs) {
                    svc->makeUsable();
                    (void)svc->changePowerStateTo(targetPs);
                    (void)svc->changePowerStateToPriv(targetPs);
                    if (!svc->getProperty(kTbPmForcedKey)) {
                        (void)svc->powerStateWillChangeTo(kIOPMPowerOn, targetPs, svc);
                        (void)svc->setPowerState(targetPs, svc);
                        (void)svc->powerStateDidChangeTo(kIOPMPowerOn, targetPs, svc);
                        svc->setProperty(kTbPmForcedKey, kOSBooleanTrue);
                    }
                }
            }
        } else if (hasPm && !svc->getProperty(kTbPmForcedKey)) {
            const unsigned long targetPs = svc->maxCapabilityForDomainState(kIOPMPowerOn);
            if (targetPs > 0 && svc->getPowerState() < targetPs) {
                svc->makeUsable();
                (void)svc->changePowerStateTo(targetPs);
                (void)svc->changePowerStateToPriv(targetPs);
                (void)svc->powerStateWillChangeTo(kIOPMPowerOn, targetPs, svc);
                (void)svc->setPowerState(targetPs, svc);
                (void)svc->powerStateDidChangeTo(kIOPMPowerOn, targetPs, svc);
            }
            svc->setProperty(kTbPmForcedKey, kOSBooleanTrue);
        }
        walkHostTreePower(svc, depth + 1u);
    }
    it->release();
}

static void pinUsbPortsOn()
{
    // When ArmDTPlatform provides the hardware USB power tree (UniXNU/ArmDTPlatform PR #4),
    // defer port/hub/device power management to IOUSBHostFamily (UniXNU/QcomDwc3 61dec8a7).
    if (!gHostCtrl || gHostCtrl->isInactive() || platformPowerTree()) return;
    walkHostTreePower(gHostCtrl, 0);
}

static void updateHostTelemetry()
{
    uint32_t usbcmd = 0, usbsts = 0, p1 = 0, p2 = 0, devCount = 0, lastVidPid = 0;
    uint32_t irqDelivered[kXhciIrCount] = {};
    uint32_t irqEnabledMask = 0;
    if (gRoleApplied == kRoleHost && gXhciRegs.va) {
        const uint32_t capLen = gXhciRegs.va[0] & 0xffu;
        const volatile uint32_t *op = gXhciRegs.va + (capLen / 4u);
        usbcmd = op[0];
        usbsts = op[1];
        p1 = op[0x400 / 4];
        p2 = op[0x410 / 4];
        if (gHostNub) gHostNub->snapshotInterrupts(irqDelivered, irqEnabledMask);

        OSDictionary *match = IOService::serviceMatching("IOUSBHostDevice");
        OSIterator *it = match ? IOService::getMatchingServices(match) : nullptr;
        while (OSObject *obj = it ? it->getNextObject() : nullptr) {
            ++devCount;
            IORegistryEntry *e = OSDynamicCast(IORegistryEntry, obj);
            OSNumber *vid = e ? OSDynamicCast(OSNumber, e->getProperty("idVendor")) : nullptr;
            OSNumber *pid = e ? OSDynamicCast(OSNumber, e->getProperty("idProduct")) : nullptr;
            if (vid && pid) {
                lastVidPid = (vid->unsigned32BitValue() << 16) | (pid->unsigned32BitValue() & 0xffffu);
            }
        }
        OSSafeReleaseNULL(it);
        OSSafeReleaseNULL(match);
    }
    if (gStatusSvc) {
        gStatusSvc->publishState(static_cast<int>(gOtgMode), gRoleApplied, gOtgStage,
                                 __atomic_load_n(&gLastUcsiStatus, __ATOMIC_ACQUIRE),
                                 usbcmd, usbsts, p1, p2, devCount, lastVidPid,
                                 irqDelivered, irqEnabledMask);
    }
}

static bool hostNubIdle()
{
    return !gHostNub->isInactive() && !gHostNub->getClient() && !gHostNub->isOpen();
}

static bool prepareHostNub()
{
    if (gHostNub) {
        if (!hostNubIdle()) return false;
        printf("TB710FU OTG: reusing usb-host0\n");
        return true;
    }

    Tb710fuUsbHostNub *nub = OSTypeAlloc(Tb710fuUsbHostNub);
    IODeviceMemory *range = IODeviceMemory::withRange(kDwc3Base, 0x8000);
    const OSObject *rangeObj = range;
    OSArray *ranges = rangeObj ? OSArray::withObjects(&rangeObj, 1) : nullptr;
    OSData *zero = OSData::withBytes("\0\0\0\0", 4);
    if (nub && nub->init() && ranges && zero) {
        nub->setDeviceMemory(ranges);
        nub->setName("usb-host0");
        nub->setProperty("bus-number", zero);
        nub->setProperty("kUSBWakeExtraCurrentLimit", 1000ULL, 32);
        if (nub->attach(IOService::getPlatform())) {
            attachNubPower(nub);
            gHostNub = nub;
            nub->registerService();
            printf("TB710FU OTG: registered persistent usb-host0\n");
        }
    }
    OSSafeReleaseNULL(ranges);
    OSSafeReleaseNULL(range);
    OSSafeReleaseNULL(zero);
    if (!gHostNub) OSSafeReleaseNULL(nub);
    return gHostNub != nullptr;
}

static bool haltXhci(volatile uint32_t *op);

static void stopHostIsoServices()
{
    __atomic_store_n(&gHostRoleActive, false, __ATOMIC_RELEASE);
    __atomic_store_n(&gHostIsoServicesUp, false, __ATOMIC_RELEASE);
    if (gSecondaryTimer) {
        gSecondaryTimer->disable();
        gSecondaryTimer->cancelTimeout();
        if (IOWorkLoop *loop = gSecondaryTimer->getWorkLoop())
            loop->removeEventSource(gSecondaryTimer);
        OSSafeReleaseNULL(gSecondaryTimer);
    }
}

static int restoreDevice(bool restoreRepeater, bool restoreController)
{
    stopHostIsoServices();
    if (restoreRepeater && !repeaterSetHostMode(false)) return -34;
    if (restoreController && !switchDwc3Role(false)) return -35;
    if (Usb3Phy::state.ready) Usb3Phy::stop();
    if (gSmmuRestorePending && !ensureSmmuCoherent(false)) return -36;
    printf("TB710FU OTG: CDC mapping restored bank=%u cbar=%08x sctlr=%08x\n",
           gSmmuBank, gSmmuSavedCbar, gSmmuSavedSctlr);
    if (tb710fu_cdc_reclaim_from_host) tb710fu_cdc_reclaim_from_host();
    return 5;
}

static OtgRole hostStartFailed(int failure, bool restoreRepeater, bool restoreController)
{
    const int restored = restoreDevice(restoreRepeater, restoreController);
    printf("TB710FU OTG: host start failed stage=%d restore=%d\n", failure, restored);
    gOtgStage = restored == 5 ? failure : restored;
    return restored == 5 ? kRoleDevice : kRoleBlocked;
}

static OtgRole enterHostMode()
{
    gOtgStage = 10;
    if (!gXhciVtableReady || !gXhciMeta) {
        gOtgStage = -10;
        printf("TB710FU OTG: AppleUSBXHCI runtime subclass not ready\n");
        return kRoleDevice;
    }

    if (gHostNub && !hostNubIdle()) {
        gOtgStage = -37;
        printf("TB710FU OTG: usb-host0 unavailable, keeping CDC\n");
        return kRoleDevice;
    }

    // Wait for CDC hardware bring-up if CDC is active
    if (tb710fu_cdc_hw_ready) {
        for (unsigned i = 0; i < 100 && !tb710fu_cdc_hw_ready(); ++i) {
            IOSleep(50);
        }
    }

    // Yield CDC device driver cleanly
    if (tb710fu_cdc_yield_to_host) {
        const int yielded = tb710fu_cdc_yield_to_host();
        printf("TB710FU OTG: cdc yield=%d\n", yielded);
        if (!yielded) {
            if (tb710fu_cdc_reclaim_from_host) tb710fu_cdc_reclaim_from_host();
            gOtgStage = -12;
            return kRoleDevice;
        }
    }
    gOtgStage = 11;

    // Coherent Stage-1 WB-ISH SMMU map for SID 0x40
    if (!ensureSmmuCoherent(true)) {
        return hostStartFailed(-11, false, false);
    }
    gOtgStage = 12;

    // PM8550B eUSB2 repeater -> Host mode
    if (!repeaterSetHostMode(true)) {
        return hostStartFailed(-14, true, false);
    }
    gOtgStage = 13;

    // DWC3 core soft reset + Host mode
    if (!switchDwc3Role(true)) {
        return hostStartFailed(-13, true, true);
    }
    gOtgStage = 14;

    if (!gXhciRegs.va) {
        mapMmio(gXhciRegs, kDwc3Base, 0x4000);
    }
    const uint32_t capLen = gXhciRegs.va ? (gXhciRegs.va[0] & 0xffu) : 0u;
    const uint32_t runtimeOffset = gXhciRegs.va ? (gXhciRegs.va[0x18 / 4] & ~0x1fu) : 0u;
    if (gXhciRegs.va) gXhciDboff = gXhciRegs.va[0x14 / 4] & ~3u;

    bool started = false;

    // Cold-boot CNR recovery: CNR and RS are read from xHCI operational
    // registers (preOp[1] USBSTS, preOp[0] USBCMD), strictly outside the
    // usb3Mode>0 && !dpOnly4Lane branch and never when tb710fu-cdc still
    // owns the USB/DWC3 hardware. gSmmuSettled/tb710fu_cdc_hw_ready() is set
    // unconditionally by tb710fu_cdc_start() and must not gate recovery.
    // It must run before AppleUSBXHCI::start() so CNR is already clear before
    // the driver programs DCBAA/CRCR/USBCMD.
    constexpr uint32_t kUsbStsCnr = 1u << 11;
    constexpr unsigned kColdBootCnrWaitMs = 200u;
    const bool cdcActive = tb710fu_cdc_owns_usb && tb710fu_cdc_owns_usb();
    if (!gXhciRegs.va) {
        Usb3Phy::gColdBootCnrDiag = Usb3Phy::ColdBootCnrDiag::kNoXhciMapping;
        printf("TB710FU OTG: cold-boot CNR skipped (no xHCI mapping, diagnostic only)\n");
    }

    if (capLen >= 0x20u && !(capLen & 3u) &&
        runtimeOffset && runtimeOffset <= 0x4000u - 0x20u * (kXhciIrCount + 1u) &&
        prepareHostNub()) {
        __atomic_store_n(&gSsResetRequests, 0u, __ATOMIC_RELAXED);
        __atomic_store_n(&gSsResetBefore, 0u, __ATOMIC_RELAXED);
        __atomic_store_n(&gSsResetWrite, 0u, __ATOMIC_RELAXED);
        __atomic_store_n(&gSsWriteCount, 0u, __ATOMIC_RELAXED);
        for (unsigned i = 0; i < 8u; ++i) __atomic_store_n(&gSsWrites[i], 0u, __ATOMIC_RELAXED);
        const volatile uint32_t *preOp = gXhciRegs.va + capLen / 4u;
        for (unsigned cnr = 0; cnr < 200u && (preOp[1] & (1u << 11)); ++cnr) IOSleep(5);
        const uint32_t cmdBefore = preOp[0];
        const uint32_t stsBefore = preOp[1];
        if ((stsBefore & kUsbStsCnr) && !(cmdBefore & 1u)) {
            if (cdcActive) {
                // Never contend for the same GCC window with an active tb710fu-cdc.
                Usb3Phy::gColdBootCnrDiag = Usb3Phy::ColdBootCnrDiag::kCdcActive;
                printf("TB710FU OTG: cold-boot CNR skipped (tb710fu-cdc active) sts=%08x\n", stsBefore);
            } else {
                for (unsigned waited = 0; waited < kColdBootCnrWaitMs &&
                                           (preOp[1] & kUsbStsCnr); ++waited) {
                    IOSleep(1);
                }
                const uint32_t stsAfterWait = preOp[1];
                const uint32_t cmdAfterWait = preOp[0];
                if ((stsAfterWait & kUsbStsCnr) && !(cmdAfterWait & 1u)) {
                    MmioRegion cnrGcc = {};
                    ColdBootClockState clk = {};
                    ColdBootPhyState phy = {};
                    const bool gccMapped = mapMmio(cnrGcc, Usb3Phy::kGccUsb, 0x1000);
                    if (gccMapped) {
                        // GCC USB30_PRIM window: 0x4/0x8 GDSC, 0x18/0x24/0x28/0x88/0x8c branches.
                        clk.power_status = Usb3Phy::read(cnrGcc, Usb3Phy::kGdscStatus);
                        clk.master = Usb3Phy::read(cnrGcc, 0x18);
                        clk.sleep = Usb3Phy::read(cnrGcc, 0x24);
                        clk.mock_utmi = Usb3Phy::read(cnrGcc, 0x28);
                        clk.config = Usb3Phy::read(cnrGcc, 0x88);
                        clk.aggregate = Usb3Phy::read(cnrGcc, 0x8c);
                        clk.reset = Usb3Phy::read(cnrGcc, Usb3Phy::kGdscCfg) & 1u;
                        phy.reset = Usb3Phy::read(cnrGcc, 0x38);
                        phy.reference = Usb3Phy::read(cnrGcc, 0x3c);
                        phy.control0 = Usb3Phy::read(cnrGcc, 0x40);
                        phy.control5 = Usb3Phy::read(cnrGcc, 0x44);
                        phy.common0 = Usb3Phy::read(cnrGcc, 0x48);
                        phy.control2 = Usb3Phy::read(cnrGcc, 0x4c);
                        unmapMmio(cnrGcc);
                    }
                    if (!gccMapped) {
                        // R2: GCC map failure downgrades to read-only diagnostics;
                        // never enter the GCC/eUSB2 write paths.
                        Usb3Phy::gColdBootCnrDiag = Usb3Phy::ColdBootCnrDiag::kGccMapFailed;
                        printf("TB710FU OTG: cold-boot CNR GCC map failed (diagnostic only) sts=%08x cmd=%08x\n",
                               stsAfterWait, cmdAfterWait);
                    } else {
                        const bool clocksBefore = coldBootClocksActive(&clk);
                        const bool phyBefore = coldBootPhyAdoptable(&phy);
                        gColdBootClocksBefore = clocksBefore ? 1u : 0u;
                        gColdBootPhyBefore = phyBefore ? 1u : 0u;
                        const bool coldBootUnadopted = (stsAfterWait & kUsbStsCnr) != 0u &&
                                                       !(cmdAfterWait & 1u) &&
                                                       (!clocksBefore || !phyBefore);
                        if (coldBootUnadopted) {
                            Usb3Phy::gColdBootCnrDiag = Usb3Phy::ColdBootCnrDiag::kNotNeeded;
                            Usb3Phy::gColdBootCnrStep = 0;
                            gColdBootEusb2Step = 0;
                            printf("TB710FU OTG: cold-boot CNR detected sts=%08x cmd=%08x clk=%u phy=%u\n",
                                   stsAfterWait, cmdAfterWait,
                                   clocksBefore ? 1u : 0u,
                                   phyBefore ? 1u : 0u);
                            if (!Usb3Phy::recoverGccUsb30Prim()) {
                                Usb3Phy::gColdBootCnrDiag = Usb3Phy::ColdBootCnrDiag::kGccWriteFailed;
                            } else if (!Usb3Phy::recoverEusb2Phy()) {
                                Usb3Phy::gColdBootCnrDiag = Usb3Phy::ColdBootCnrDiag::kEusb2WriteFailed;
                            }
                            // eUSB2 self-healing progress compacted into 3 bits:
                            // bit0 rails enabled, bit1 28 masked init writes,
                            // bit2 PM8550B repeater ready.
                            gColdBootEusb2Step =
                                ((Usb3Phy::gColdBootCnrDiag != Usb3Phy::ColdBootCnrDiag::kRailsUnavailable) ? 1u : 0u) |
                                ((Usb3Phy::gColdBootCnrDiag != Usb3Phy::ColdBootCnrDiag::kEusb2WriteFailed &&
                                  Usb3Phy::gColdBootCnrDiag != Usb3Phy::ColdBootCnrDiag::kRailsUnavailable) ? 2u : 0u) |
                                ((Usb3Phy::gColdBootCnrDiag != Usb3Phy::ColdBootCnrDiag::kRepeaterNotReady &&
                                  Usb3Phy::gColdBootCnrDiag != Usb3Phy::ColdBootCnrDiag::kEusb2WriteFailed &&
                                  Usb3Phy::gColdBootCnrDiag != Usb3Phy::ColdBootCnrDiag::kRailsUnavailable) ? 4u : 0u);
                            printf("TB710FU OTG: cold-boot CNR recovery diag=%u step=%08x eusb2=%u\n",
                                   static_cast<uint32_t>(Usb3Phy::gColdBootCnrDiag), Usb3Phy::gColdBootCnrStep,
                                   gColdBootEusb2Step);
                        }
                    }
                    // Wait once more for CNR to clear before AppleUSBXHCI::start().
                    for (unsigned waited = 0; waited < kColdBootCnrWaitMs &&
                                               (preOp[1] & kUsbStsCnr); ++waited) {
                        IOSleep(1);
                    }
                    printf("TB710FU OTG: cold-boot CNR pre-start sts=%08x cmd=%08x diag=%u\n",
                           preOp[1], preOp[0],
                           static_cast<uint32_t>(Usb3Phy::gColdBootCnrDiag));
                }
            }
        }
        printf("TB710FU OTG: pre-xhci ports=%08x/%08x cmd=%08x sts=%08x\n",
               preOp[0x400 / 4], preOp[0x410 / 4], preOp[0], preOp[1]);
        Tb710fuUsbHostNub::route(gHostNub, gXhciRegs.va + runtimeOffset / 4u);
        OSObject *object = gXhciMeta->alloc();
        IOService *host = OSDynamicCast(IOService, object);
        if (host && host->init() && host->attach(gHostNub)) {
            started = host->start(gHostNub);
            if (!started) {
                host->detach(gHostNub);
            } else {
                gHostCtrl = host;
            }
        }
        if (started) __atomic_store_n(&gHostRoleActive, true, __ATOMIC_RELEASE);
        if (started && !startHostIsoServices(host)) {
            printf("TB710FU OTG: host ISO WorkLoop services failed, rolling back\n");
            (void)terminateAndWaitForDetach(host, "xhci-iso-fail");
            started = false;
            OSSafeReleaseNULL(gHostCtrl);
        }
        if (!started) {
            stopHostIsoServices();
            Tb710fuUsbHostNub::route(nullptr);
            if (!hostNubIdle() || !haltXhci(gXhciRegs.va + capLen / 4u)) {
                gHostCtrl = host;
                if (!host) OSSafeReleaseNULL(object);
                gOtgStage = -33;
                printf("TB710FU OTG: failed host still busy, blocking handoff\n");
                return kRoleBlocked;
            }
            OSSafeReleaseNULL(object);
        }
    }

    if (started) {
        __atomic_store_n(&gSecondaryKicks, 0u, __ATOMIC_RELAXED);
        gOtgStage = 20;
        // Re-verify DWC3 global/PHY registers after AppleUSBXHCI's USBCMD.HCRST:
        // HCRST can reset GUSB3PIPECTL/GUSB2PHYCFG/GSBUSCFG0/GUCTL back to defaults.
        MmioRegion gbl = {}, scratch = {};
        if (mapMmio(gbl, kDwc3GlobalBase, 0x2000) && mapMmio(scratch, kQscratchBase & ~0xfffULL, 0x1000)) {
            volatile uint32_t *gctl = gbl.va + (0x110 / 4);
            volatile uint32_t *qs = scratch.va + ((kQscratchBase & 0xfffULL) / 4);
            const uint32_t pipeBefore = gbl.va[0x2c0 / 4];
            const uint32_t u2Before = gbl.va[0x200 / 4];
            const uint32_t gctlBefore = gbl.va[0x110 / 4];
            const uint32_t gsbusBefore = gbl.va[0x100 / 4];
            const uint32_t guctlBefore = gbl.va[0x12c / 4];
            gbl.va[0x200 / 4] = u2Before & ~((1u << 6) | (1u << 8));
            // Keep SUSPHY clear unless mode 7 explicitly tests post-start SUSPHY,
            // and re-apply LU3LFPSRXTIM (300 ns U3 exit handshake) after HCRST.
            const uint32_t suspend = Usb3Phy::state.suspendAfterStart ? (1u << 17) : 0u;
            gbl.va[0x2c0 / 4] = (pipeBefore & ~((1u << 27) | (1u << 17))) | suspend;
            if (Usb3Phy::state.linkConfigured) {
                gbl.va[kLinkLfpsRxTim] = (gbl.va[kLinkLfpsRxTim] & ~kLfpsU3ExitMask) | kLfpsU3Exit300ns;
                const int usb3Mode = __atomic_load_n(&gUsb3Requested, __ATOMIC_ACQUIRE);
                if (usb3Mode == 4 || usb3Mode == 8) {
                    gbl.va[kLinkControl] = gbl.va[kLinkControl] | (1u << 10); // FORCE_GEN1 (5 Gbps)
                }
            }
            gbl.va[0x100 / 4] = (gsbusBefore & 0x0000ffffu) | 0xbbbb0000u;
            gbl.va[0x12c / 4] = guctlBefore | (1u << 14) |
                (Usb3Phy::state.sparseControl ? kSparseControl : 0u);
            if (Usb3Phy::state.guctl1Applied) {
                uint32_t g1 = gbl.va[0x11c / 4] | kGuctl1HostBits;
                const uint32_t gver = gbl.va[0x1a0 / 4];
                if ((gbl.va[0x120 / 4] >> 16) == 0x3331u && gver >= 0x3137302au && gver != UINT32_MAX) {
                    g1 = (g1 & ~kGuctl1El23Mask) | kGuctl1El23Val;
                }
                gbl.va[0x11c / 4] = g1;
            }
            if (Usb3Phy::state.gfladjApplied) {
                gbl.va[0x630 / 4] = (gbl.va[0x630 / 4] & ~kGfladj30MhzMask) | kGfladj30MhzVal;
                gbl.va[0x110 / 4] = gbl.va[0x110 / 4] | 1u | kGctlU2RstEcn;
            }
            // R3: AppleUSBXHCI's HCRST clears GCTL.DISABLE_CLK_GATING(bit0) and
            // sets GUCTL1.FORCE_20_CLK_FOR_30_CLK(bit26). Replay both in host
            // mode and confirm the read-back before any USBCMD write.
            constexpr uint32_t kHcrst = 1u << 21; // USBCMD.HCRST
            const bool hcrstSeen = (gXhciRegs.va) &&
                                   (gXhciRegs.va[capLen / 4u] & kHcrst) != 0u;
            bool gctlOk = (*gctl & 1u) != 0u;
            bool guctl1Ok = (gbl.va[0x11c / 4] & (1u << 26)) == 0u;
            if (!gctlOk) *gctl = *gctl | 1u;
            if (!guctl1Ok) gbl.va[0x11c / 4] = gbl.va[0x11c / 4] & ~(1u << 26);
            barrier();
            gctlOk = (*gctl & 1u) != 0u;
            guctl1Ok = (gbl.va[0x11c / 4] & (1u << 26)) == 0u;
            if (!gctlOk || !guctl1Ok) {
                printf("TB710FU OTG: R3 host clock gate replay failed gctl=%08x guctl1=%08x\n",
                       *gctl, gbl.va[0x11c / 4]);
            }
            printf("TB710FU OTG: R3 host clock gate hcrst=%u gctl=%08x guctl1=%08x ok=%u/%u\n",
                   hcrstSeen ? 1u : 0u, *gctl, gbl.va[0x11c / 4],
                   gctlOk ? 1u : 0u, guctl1Ok ? 1u : 0u);
            barrier();
            if (Usb3Phy::state.sparseControl)
                printf("TB710FU OTG: sparse post-xhci guctl=%08x guctl1=%08x gfladj=%08x\n",
                       gbl.va[0x12c / 4], gbl.va[0x11c / 4], gbl.va[0x630 / 4]);
            volatile uint32_t *op = gXhciRegs.va + capLen / 4u;
            if (Usb3Phy::state.linkConfigured) {
                // Clear U1/U2 LPM timeouts on SS Port 2 per SM8650 snps,dis-u1/u2-entry-quirk.
                op[0x414 / 4] = op[0x414 / 4] & ~0x0001ffffu;
                barrier();
            }
            const uint32_t p1a = op[0x400 / 4], p2a = op[0x410 / 4];
            if (Usb3Phy::state.linkConfigured) {
                // Sample the controller's own LTSSM during port power-up.
                // Never echo PORTSC.PR/PED or issue a second reset behind xHCI.
                const uint32_t first = gbl.va[kLinkDebug];
                uint32_t states = 1u << ((first >> 22) & 15u), delta = 0;
                uint32_t portStates = 1u << ((p2a >> 5) & 15u), events = 0;
                for (unsigned i = 0; i < 100; ++i) {
                    if (i < 50) IODelay(50); else IOSleep(1);
                    const uint32_t link = gbl.va[kLinkDebug], port = op[0x410 / 4];
                    states |= 1u << ((link >> 22) & 15u);
                    delta |= link ^ first;
                    portStates |= 1u << ((port >> 5) & 15u);
                    events |= port & 0x00fe0013u;
                }
                printf("TB710FU OTG: USB31 ltssm=%08x->%08x changed=%08x ls=%04x pls=%04x evt=%08x pcs=%08x pwr=%08x clk=%08x extra=%08x ll=%08x\n",
                       first, gbl.va[kLinkDebug], delta, states, portStates, events,
                       Usb3Phy::read(Usb3Phy::state.phy, Usb3Phy::kPcsStatus), qs[0x58 / 4],
                       gbl.va[0x11c / 4], qs[kExtraInput], gbl.va[kLinkControl]);
            } else {
                IOSleep(50);
            }
            const uint32_t p2b = op[0x410 / 4];
            printf("TB710FU OTG: post-xhci pipe=%08x->%08x u2=%08x->%08x gctl=%08x gsbus=%08x guctl=%08x qs=%08x ports=%08x/%08x->%08x/%08x\n",
                   pipeBefore, gbl.va[0x2c0 / 4], u2Before, gbl.va[0x200 / 4],
                   gctlBefore, gsbusBefore, guctlBefore, qs[0x8 / 4],
                   p1a, p2a, op[0x400 / 4], p2b);
        }
        unmapMmio(scratch);
        unmapMmio(gbl);
        if (gHostCtrl) {
            gHostCtrl->makeUsable();
            (void)gHostCtrl->changePowerStateTo(3);
            (void)gHostCtrl->changePowerStateToPriv(3);
            for (unsigned w = 0; w < 15 && gHostCtrl->getPowerState() < 3ul; ++w) IOSleep(10);
            if (gHostCtrl->getPowerState() < 3ul) {
                (void)gHostCtrl->powerStateWillChangeTo(kIOPMPowerOn, 3, gHostCtrl);
                (void)gHostCtrl->setPowerState(3, gHostCtrl);
                (void)gHostCtrl->powerStateDidChangeTo(kIOPMPowerOn, 3, gHostCtrl);
            }
        }
        // R1: CNR timeout is diagnostic-only. Never write USBCMD while CNR=1,
        // and never kill the started host or block the role.
        if (gHostCtrl && gXhciRegs.va) {
            volatile uint32_t *op = gXhciRegs.va + capLen / 4u;
            gXhciUsbcmdBefore = op[0];
            gXhciUsbstsBefore = op[1];
            gXhciUsbcmdAfter = gXhciUsbcmdBefore;
            gXhciUsbstsAfter = gXhciUsbstsBefore;
            gXhciCnrForceStart = 0;
            if (gXhciUsbstsBefore & (1u << 11)) {
                printf("TB710FU OTG: xhci CNR timeout (diagnostic only) cmd=%08x sts=%08x diag=%u\n",
                       gXhciUsbcmdBefore, gXhciUsbstsBefore,
                       static_cast<uint32_t>(Usb3Phy::gColdBootCnrDiag));
            } else if (!(gXhciUsbcmdBefore & 1u) && op[0x18 / 4] != 0u &&
                       op[0x30 / 4] != 0u) {
                // CNR==0 and AppleUSBXHCI left RS clear: start the controller
                // without ever writing USBCMD while CNR==1.
                gXhciCnrForceStart = 1;
                gXhciUsbcmdAfter = gXhciUsbcmdBefore | 1u | (1u << 2);
                op[0] = gXhciUsbcmdAfter;
                barrier();
                gXhciUsbstsAfter = op[1];
                printf("TB710FU OTG: xhci CNR-clear force-start cmd=%08x->%08x sts=%08x->%08x\n",
                       gXhciUsbcmdBefore, gXhciUsbcmdAfter,
                       gXhciUsbstsBefore, gXhciUsbstsAfter);
            }
        }
        pinUsbPortsOn();
        printf("TB710FU OTG: AppleUSBXHCI host controller STARTED on usb-host0! (pmTree=%u)\n",
               platformPowerTree() ? 1u : 0u);
        return kRoleHost;
    }
    return hostStartFailed(-20, true, true);
}

static bool waitForPortDisconnect(volatile uint32_t *op)
{
    constexpr uint32_t connectedOrReset = 1u | (1u << 4) | (1u << 31);
    unsigned quiet = 0;
    for (unsigned poll = 0; poll < 150; ++poll) {
        const uint32_t usb2 = op[0x400 / 4];
        const uint32_t usb3 = op[0x410 / 4];
        if ((usb2 & connectedOrReset) || (usb3 & 1u)) quiet = 0;
        else if (++quiet >= 11) return true;
        IOSleep(10);
    }
    return false;
}

static bool haltXhci(volatile uint32_t *op)
{
    constexpr uint32_t runAndInterrupts = 1u | (1u << 2) | (1u << 3) | (1u << 10);
    constexpr uint32_t reset = 1u << 1;
    constexpr uint32_t notReady = 1u << 11;
    const uint32_t command = op[0];
    if (command == 0xffffffffu || (command & reset) || (op[1] & notReady)) return false;
    op[0] = command & ~runAndInterrupts;
    barrier();
    for (unsigned poll = 0; poll < 100; ++poll) {
        const uint32_t status = op[1];
        if ((status & (notReady | 1u)) == 1u && !(op[0] & (reset | runAndInterrupts)))
            return true;
        IOSleep(1);
    }
    return false;
}

static bool terminateAndWaitForDetach(IOService *service, const char *label)
{
    printf("TB710FU OTG: %s terminate begin busy=%u\n", label,
           static_cast<unsigned>(service->getBusyState()));
    if (!service->isInactive() && !service->terminate()) {
        printf("TB710FU OTG: %s termination rejected\n", label);
        return false;
    }
    printf("TB710FU OTG: %s termination requested\n", label);
    for (unsigned poll = 0; poll < 500; ++poll) {
        if (service->isInactive() && !service->getBusyState() && !service->getProvider()) {
            printf("TB710FU OTG: %s detached\n", label);
            return true;
        }
        IOSleep(10);
    }
    printf("TB710FU OTG: %s detach timeout inactive=%d busy=%u attached=%d\n",
           label, service->isInactive(), static_cast<unsigned>(service->getBusyState()),
           service->getProvider() != nullptr);
    return false;
}

static int leaveHostMode()
{
    if (!gHostNub || !gHostCtrl || !gXhciRegs.va) return -30;
    const unsigned capLen = gXhciRegs.va[0] & 0xffu;
    if (capLen < 0x20 || (capLen & 3u)) return -30;
    volatile uint32_t *op = gXhciRegs.va + capLen / 4;
    printf("TB710FU OTG: leave begin cmd=%08x sts=%08x ports=%08x/%08x\n",
           op[0], op[1], op[0x400 / 4], op[0x410 / 4]);
    const bool disconnected = waitForPortDisconnect(op);
    IOLockLock(gRoleLock);
    const bool stillWanted = gRoleWanted == kRoleDevice;
    IOLockUnlock(gRoleLock);
    if (!stillWanted) return 20;
    if (!disconnected) return -31;
    // Stop WorkLoop ISO services before termination, then detach the physical
    // SPI route and wait for all source handlers to exit before terminating xHCI.
    stopHostIsoServices();
    Tb710fuUsbHostNub::route(nullptr);
    printf("TB710FU OTG: IRQ route drained\n");
    if (!terminateAndWaitForDetach(gHostCtrl, "xhci")) return -32;
    if (!hostNubIdle()) return -37;
    printf("TB710FU OTG: usb-host0 idle, halting xhci\n");
    const bool halted = haltXhci(op);
    printf("TB710FU OTG: host detached halt=%u cmd=%08x sts=%08x\n",
           halted ? 1u : 0u, op[0], op[1]);
    if (!halted) return -33;
    printf("TB710FU OTG: xhci releasing instances=%u refs=%d\n",
           gXhciMeta->getInstanceCount(), gHostCtrl->getRetainCount());
    IOSleep(250);
    OSSafeReleaseNULL(gHostCtrl);
    printf("TB710FU OTG: xhci released, usb-host0 retained instances=%u\n",
           gXhciMeta->getInstanceCount());
    IOSleep(250);
    return restoreDevice(true, true);
}

// Keep the USB2 hot-swap path. A running QMP, however, has latched a specific
// Type-C lane selection. Release it during a confirmed idle interval so the
// next attachment goes through orientation() before PHY start.
static bool idleSuperSpeedHost(bool detached, uint32_t p1, uint32_t p2)
{
    constexpr uint32_t busy = 1u | (1u << 4) | (1u << 31); // CCS, PR, WPR
    // Both v8 and v9 report 0x0e0002b0 (RxDetect with PR) on the
    // disconnected SS companion. Require UCSI unplug and CCS=PED=0.
    const bool emptyRxDetect = (p2 & 0x800001e3u) == (5u << 5);
    return detached && !(p1 & (busy | 2u)) && emptyRxDetect;
}

// v19 hardware: U3 entry before the first EP0 doorbell bypasses regWrite32
// (guard writes=0). Request U0 if we observe a suspended, enabled SS port.
// Carry forward only PP/PIC/wake enables, never PED, resets or W1C flags.
static bool resumeEarlySs(volatile uint32_t *port)
{
    const uint32_t live = *port;
    if ((live & 0x800003fbu) != 0x263u) return false;
    *port = (live & 0x0e00c200u) | (1u << 16);
    barrier();
    return true;
}

// Mode 8 enumeration window, in ~1 ms worker ticks. AppleUSBHostPort retries a
// failed SS attempt roughly every 1.4 s (v18: 8 attempts), so cover all of them.
static constexpr uint32_t kSsEnumTraceTicks = 500;
static constexpr uint32_t kSsEnumBudgetTicks = 15000;
// A failed attempt rings slot 1 once; a successful one >= 10 times (v19).
static constexpr uint32_t kSsEnumDoneDb = 4;
static constexpr uint32_t kSsMaxResumes = 16;
static constexpr uint32_t kSsResumeGapTicks = 20;

static void otgWorker(void *, wait_result_t)
{
    if (gOtgMode == 2) {
        // Force host mode after short settle so boot & Wi-Fi come up cleanly first
        IOSleep(8000);
        IOLockLock(gRoleLock);
        gRoleWanted = kRoleHost;
        IOLockUnlock(gRoleLock);
    }

    for (;;) {
        IOLockLock(gRoleLock);
        uint32_t telemetryTicks = 0;
        unsigned idleSamples = 0;
        unsigned samples = 0;
        unsigned enumerationTicks = 0;
        uint32_t enumerationStates = 0, enumerationChanges = 0, maxErrors = 0;
        uint32_t initialDb = 0, initialIrq = 0;
        uint32_t firstDbPort = 0, firstDbTick = 0, firstSuspendTick = 0;
        uint32_t resumeTick = 0, lastResumeTick = 0, resumeCount = 0;
        uint32_t enumerationTick = 0, prevPls = 0;
        bool ssEnumerated = false;
        uint32_t states = 0;
        uint32_t events = 0;
        while (gRoleWanted == gRoleApplied) {
            uint64_t deadline;
            const bool host = gRoleApplied == kRoleHost;
            // Capture short Polling/Recovery states missed by 2 s snapshots.
            // No register writes or logging from the interrupt handler.
            const bool trace = host && Usb3Phy::state.ready && !gCableDetached && samples < 200;
            const bool enumerating = host && enumerationTicks && !gCableDetached;
            const uint32_t intervalMs = enumerating ? 1u : (trace ? 10u : (host ? 500u : 2000u));
            clock_interval_to_deadline(intervalMs, kMillisecondScale, &deadline);
            IOLockSleepDeadline(gRoleLock, &gRoleWanted, deadline, THREAD_UNINT);
            if (gRoleWanted == gRoleApplied) {
                if (host && Usb3Phy::state.ready && gXhciRegs.va) {
                    const uint32_t cap = gXhciRegs.va[0] & 0xffu;
                    const volatile uint32_t *op = gXhciRegs.va + cap / 4;
                    const uint32_t p1 = op[0x400 / 4], p2 = op[0x410 / 4];
                    if (idleSuperSpeedHost(gCableDetached, p1, p2)) {
                        if (++idleSamples >= 2) {
                            printf("TB710FU OTG: unplugged, releasing USB3 lane selection\n");
                            gRoleWanted = kRoleDevice;
                            break;
                        }
                    } else {
                        idleSamples = 0;
                    }
                    // v16 saw the first descriptor fail ~200 ms after CCS. Sample the
                    // next 500 ticks (mode 8: until enumerated, at most kSsEnumBudgetTicks)
                    // without touching interrupt or transfer rings.
                    if (gCableDetached) {
                        __atomic_store_n(&gSsGuard, 0u, __ATOMIC_RELEASE);
                        enumerationTicks = 0;
                        ssEnumerated = false;
                    } else if (!platformPowerTree() && Usb3Phy::state.guardEnumeration && ssEnumerated &&
                               !enumerating && ((p2 >> 5) & 15u) == 3u) {
                        // Fallback when platform-pm-tree=0: keep an enumerated SS device in U0.
                        (void)resumeEarlySs(gXhciRegs.va + (cap + 0x410u) / 4u);
                    }
                    if (enumerating && !gCableDetached) {
                        enumerationStates |= 1u << ((p2 >> 5) & 15u);
                        enumerationChanges |= p2 & 0x00fe0000u;
                        const uint32_t errors = op[0x418 / 4] & 0xffffu;
                        if (errors > maxErrors) maxErrors = errors;
                        const uint32_t db = __atomic_load_n(&gDb1Count, __ATOMIC_RELAXED);
                        const uint32_t dbDelta = db - initialDb;
                        const uint32_t tick = ++enumerationTick;
                        const uint32_t pls = (p2 >> 5) & 15u;
                        const bool suspendEdge = pls == 3u && prevPls != 3u;
                        prevPls = pls;
                        if (db != initialDb && firstDbTick == 0) {
                            firstDbTick = tick;
                            firstDbPort = p2;
                        }
                        if (!firstSuspendTick && ((p2 >> 5) & 15u) == 3u)
                            firstSuspendTick = tick;
                        // A failed attempt is retried by AppleUSBHostPort (new Address
                        // Device) and hits the same early U3. Keep resuming until the
                        // device has enumerated (several EP0 doorbells), rate-limited.
                        // Edge-triggered so a port Apple keeps suspended between attempts
                        // does not consume the budget.
                        if (!platformPowerTree() && Usb3Phy::state.guardEnumeration && dbDelta < kSsEnumDoneDb &&
                            resumeCount < kSsMaxResumes && suspendEdge &&
                            (!resumeCount || tick - lastResumeTick >= kSsResumeGapTicks) &&
                            resumeEarlySs(gXhciRegs.va + (cap + 0x410u) / 4u)) {
                            if (!resumeCount) resumeTick = tick;
                            lastResumeTick = tick;
                            ++resumeCount;
                        }
                        // Enumerated: stop 1 ms sampling and arm steady-state U0 keep-awake.
                        if (dbDelta >= kSsEnumDoneDb) {
                            ssEnumerated = true;
                            if (tick >= kSsEnumTraceTicks) enumerationTicks = 1;
                        }
                        --enumerationTicks;
                        const bool report = !enumerationTicks ||
                            (tick <= kSsEnumTraceTicks ? tick % 100u == 0u : tick % 1000u == 0u);
                        if (report) {
                            if (!enumerationTicks) __atomic_store_n(&gSsGuard, 0u, __ATOMIC_RELEASE);
                            const uint32_t irq = __atomic_load_n(&gOtgIrqCount, __ATOMIC_RELAXED);
                            const uint32_t pm = op[0x414 / 4], status = op[1];
                            IOLockUnlock(gRoleLock);
                            printf("TB710FU OTG: SS enum tick=%u p2=%08x pm=%08x pls=%04x changes=%08x maxLEC=%u sts=%08x dbDelta=%u irqDelta=%u firstDb=%u/%08x firstU3=%u\n",
                                   tick, p2, pm, enumerationStates, enumerationChanges, maxErrors, status,
                                   db - initialDb, irq - initialIrq, firstDbTick, firstDbPort, firstSuspendTick);
                            if (Usb3Phy::state.guardEnumeration && !enumerationTicks)
                                printf("TB710FU OTG: SS guard blocked=%u resumeTick=%u resumes=%u lastResume=%u writes=%u tick=%u dbDelta=%u\n",
                                       __atomic_load_n(&gSsBlocked, __ATOMIC_RELAXED), resumeTick,
                                       resumeCount, lastResumeTick,
                                       __atomic_load_n(&gSsWriteCount, __ATOMIC_RELAXED), tick, dbDelta);
                            IOLockLock(gRoleLock);
                        }
                        if (enumerationTicks || gRoleWanted != gRoleApplied) continue;
                    }
                    if (trace && !gCableDetached) {
                        states |= 1u << ((p2 >> 5) & 15u);
                        events |= p2 & 0x00fe0003u;
                        if (++samples == 200 || ((p1 | p2) & 1u)) {
                            const uint32_t wc = __atomic_load_n(&gSsWriteCount, __ATOMIC_RELAXED);
                            printf("TB710FU OTG: USB3 training samples=%u plsMask=%04x events=%08x ports=%08x/%08x p2w=%u(%08x,%08x,%08x,%08x)\n",
                                   samples, states, events, p1, p2, wc,
                                   gSsWrites[0], gSsWrites[1], gSsWrites[2], gSsWrites[3]);
                            if (p2 & 1u) {
                                initialDb = __atomic_load_n(&gDb1Count, __ATOMIC_RELAXED);
                                initialIrq = __atomic_load_n(&gOtgIrqCount, __ATOMIC_RELAXED);
                                __atomic_store_n(&gSsBlocked, 0u, __ATOMIC_RELAXED);
                                __atomic_store_n(&gSsGuard, Usb3Phy::state.guardEnumeration ? 1u : 0u, __ATOMIC_RELEASE);
                                enumerationTicks = Usb3Phy::state.guardEnumeration ? kSsEnumBudgetTicks
                                                                                   : kSsEnumTraceTicks;
                                enumerationTick = prevPls = 0;
                                resumeTick = lastResumeTick = resumeCount = 0;
                                ssEnumerated = false;
                            }
                            samples = 200;
                        } else if (samples % 50u) {
                            continue;
                        }
                    }
                }
                IOLockUnlock(gRoleLock);
                if (host) {
                    pinUsbPortsOn();
                    if ((++telemetryTicks % 4u) == 0u) {
                        updateHostTelemetry();
                    }
                } else {
                    updateHostTelemetry();
                }
                IOLockLock(gRoleLock);
            }
        }
        const int targetRole = gRoleWanted;
        __atomic_store_n(&gSsGuard, 0u, __ATOMIC_RELEASE);
        IOLockUnlock(gRoleLock);

        if (targetRole == kRoleHost && gRoleApplied != kRoleHost) {
            gRoleApplied = enterHostMode();
            if (gRoleApplied != kRoleHost) {
                IOLockLock(gRoleLock);
                gRoleWanted = gRoleApplied;
                IOLockUnlock(gRoleLock);
            }
        } else if (targetRole == kRoleDevice && gRoleApplied == kRoleHost) {
            gOtgStage = leaveHostMode();
            if (gOtgStage == 5) {
                gRoleApplied = kRoleDevice;
                printf("TB710FU OTG: device role ready, CDC reclaim requested\n");
            } else if (gOtgStage < 0) {
                printf("TB710FU OTG: handoff stopped stage=%d\n", gOtgStage);
                IOLockLock(gRoleLock);
                gRoleApplied = gRoleWanted = kRoleBlocked;
                IOLockUnlock(gRoleLock);
            }
        }
        updateHostTelemetry();
    }
}

} // namespace

extern "C" void tb710fu_otg_meta_init(void) __asm__("__GLOBAL__sub_I_Tb710fuOtg.cpp");

extern "C" void tb710fu_otg_ucsi_update(int connected, int usb, int partner, uint32_t status)
{
    __atomic_store_n(&gLastUcsiStatus, status, __ATOMIC_RELEASE);
    if (gOtgMode != 1 || !gRoleLock) return;
    // partner: 1=DFP (PC/charger), 2=UFP (peripheral), 4=Cable+UFP
    // The worker debounces unplug and checks both ports before releasing QMP.
    IOLockLock(gRoleLock);
    if (gRoleWanted == kRoleBlocked) {
        IOLockUnlock(gRoleLock);
        return;
    }
    int nextRole = gRoleWanted;
    gCableDetached = connected == 0;
    if (connected != 0 && (partner == 2 || partner == 4)) {
        nextRole = kRoleHost;
    } else if (connected != 0 && partner == 1) {
        nextRole = kRoleDevice;
    }
    if (gRoleWanted != nextRole) {
        printf("TB710FU OTG: UCSI conn=%d usb=%d partner=%d status=%08x -> role=%s\n",
               connected, usb, partner, status, nextRole == kRoleHost ? "host" : "device");
        gRoleWanted = nextRole;
        IOLockWakeup(gRoleLock, &gRoleWanted, false);
    }
    IOLockUnlock(gRoleLock);
}

extern "C" void tb710fu_dp_altmode_update(uint8_t port, uint8_t orientation, uint8_t mux_ctrl,
                                          uint16_t svid, uint8_t pin_assignment,
                                          uint8_t hpd_state, uint8_t hpd_irq)
{
    if (!DpCtrl::gDp.started || !DpCtrl::gDp.lock) {
        DpCtrl::gDp.port = port;
        DpCtrl::gDp.orientation = orientation;
        DpCtrl::gDp.muxCtrl = mux_ctrl;
        DpCtrl::gDp.svid = svid;
        DpCtrl::gDp.pinAssignment = pin_assignment;
        DpCtrl::gDp.hpdState = hpd_state;
        DpCtrl::gDp.hpdIrq = hpd_irq;
        DpCtrl::gDp.altNotifyCount++;
        DpCtrl::gDp.workPending = true;
        return;
    }
    IOLockLock(DpCtrl::gDp.lock);
    const bool changed = (DpCtrl::gDp.port != port) ||
                         (DpCtrl::gDp.orientation != orientation) ||
                         (DpCtrl::gDp.muxCtrl != mux_ctrl) ||
                         (DpCtrl::gDp.svid != svid) ||
                         (DpCtrl::gDp.pinAssignment != pin_assignment) ||
                         (DpCtrl::gDp.hpdState != hpd_state) ||
                         (hpd_irq != 0u);
    DpCtrl::gDp.port = port;
    DpCtrl::gDp.orientation = orientation;
    DpCtrl::gDp.muxCtrl = mux_ctrl;
    DpCtrl::gDp.svid = svid;
    DpCtrl::gDp.pinAssignment = pin_assignment;
    DpCtrl::gDp.hpdState = hpd_state;
    DpCtrl::gDp.hpdIrq = hpd_irq;
    DpCtrl::gDp.altNotifyCount++;
    if (changed) {
        if (hpd_irq != 0u) {
            DpCtrl::gDp.retrainReq = true;
        }
        DpCtrl::gDp.workPending = true;
        IOLockWakeup(DpCtrl::gDp.lock, &DpCtrl::gDp.workPending, false);
    }
    IOLockUnlock(DpCtrl::gDp.lock);
}

extern "C" void tb710fu_otg_start(void)
{
    uint32_t mode = 1;
    (void)PE_parse_boot_argn("tb710fu-otg", &mode, sizeof(mode));
    if (!mode) {
        return;
    }
    gOtgMode = mode;
    gOtgStage = 1;

    // Load AppleUSBXHCI kext so its OSMetaClass is registered
    const OSReturn loadRc = OSKextLoadKextWithIdentifier(kXhciBundle);
    const OSSymbol *sym = OSSymbol::withCString("AppleUSBXHCI");
    const OSMetaClass *xhciMeta = sym ? OSMetaClass::getMetaClassWithName(sym) : nullptr;
    OSSafeReleaseNULL(sym);
    printf("TB710FU OTG: mode=%u AppleUSBXHCI load=%x meta=%p size=0x%x\n",
           mode, loadRc, xhciMeta, xhciMeta ? xhciMeta->getClassSize() : 0u);

    const auto allocationType = xhciAllocationType();
    if (!allocationType) {
        printf("TB710FU OTG: AppleUSBXHCI allocation type unavailable, keeping CDC\n");
        gOtgStage = -4;
        return;
    }
    printf("TB710FU OTG: allocation type=%s size=%u\n",
           allocationType->kt_zv.zv_name, kalloc_type_size(allocationType));
    if (!xhciMeta || !buildXhciVtable(xhciMeta)) {
        gOtgStage = -2;
        return;
    }

    // Register dynamic Tb710fuXhciMetaClass
    static uint8_t gXhciMetaStorage[sizeof(Tb710fuXhciMetaClass)] __attribute__((aligned(16)));
    extern kmod_info_t g_kernel_kmod_info;
    void *h = OSMetaClass::preModLoad(g_kernel_kmod_info.name);
    if (h) {
        gXhciMeta = new (gXhciMetaStorage) Tb710fuXhciMetaClass(xhciMeta, allocationType);
        const OSReturn postRc = OSMetaClass::postModLoad(h);
        if (postRc != kOSReturnSuccess) {
            printf("TB710FU OTG: postModLoad failed %x\n", postRc);
            gOtgStage = -3;
            return;
        }
    }

    // Publish status IOService on IOResources
    if (IOService *res = IOService::getResourceService()) {
        gStatusSvc = OSTypeAlloc(Tb710fuOtgStatus);
        if (gStatusSvc && gStatusSvc->init() && gStatusSvc->attach(res)) {
            gStatusSvc->setName("Tb710fuOtgStatus");
            gStatusSvc->registerService();
        } else {
            OSSafeReleaseNULL(gStatusSvc);
        }
    }

    gOtgIrqLock = IOSimpleLockAlloc();
    gRoleLock = IOLockAlloc();
    registerUsb3Control();
    DpCtrl::start();
    gOtgStage = 5;
    updateHostTelemetry();

    thread_t th = nullptr;
    if (gRoleLock && gOtgIrqLock && kernel_thread_start(otgWorker, nullptr, &th) == KERN_SUCCESS) {
        thread_deallocate(th);
        printf("TB710FU OTG: role manager started (mode=%u)\n", mode);
    }
}
