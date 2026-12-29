// SPDX-License-Identifier: BSD-2-Clause-Patent
// Release display/SMMU startup coordinator + lightweight RPMh USB3/DP PHY rail
// provider (USB CDC debug console, log ring, command shell, and panic drain removed).
#include <stddef.h>
#include <stdint.h>

#include <kern/clock.h>
#include <kern/misc_protos.h>
#include <kern/sched_prim.h>
#include <kern/thread.h>
#include <mach/kern_return.h>
#include <mach/vm_types.h>
#include <machine/machine_routines.h>
#include <pexpert/pexpert.h>
#include <vm/pmap.h>
#include <IOKit/IOLib.h>

#include "CdcHardware.h"
#include "CdcBoardPower.h"
#include "CdcQcomRpmh.h"

extern void native_tb710fu_gop_display_start(void) __attribute__((weak_import));
extern void tb710fu_a750_start(void) __attribute__((weak_import));
extern IOLock *tb710fu_rpmh_tcs2_lock(void) __attribute__((weak_import));
extern uint32_t tb710fu_rpmh_irq_update(uintptr_t, uint32_t, uint32_t) __attribute__((weak_import));
// Optional eUSB2 rail provider in the host kext; unresolved at boot means the
// cold-boot eUSB2 recovery simply skips the rails and keeps read-only diagnostics.
extern int tb710fu_eusb2_rails_enable(void) __attribute__((weak_import));

static uint32_t gAttempted;
static uint32_t gSmmuSettled;
static int gDisplayThreadStarted;
static uint64_t gDisplaySafeStart;

static IOLock *gUsb3TcsLock;
static vm_offset_t gUsb3Rsc;
static uint32_t gUsb3LdoAddress;
static uint32_t gUsb3CoreLdoAddress;
static uint32_t gUsb3XoAddress;
static uint32_t gUsb3XoIndex;
static int gUsb3RpmhInitialized;

static uint32_t usb3_mmio_read(vm_offset_t base, unsigned offset)
{
    const uint32_t value = *(volatile uint32_t *)(base + offset);
    __asm__ volatile("dmb oshld" ::: "memory");
    return value;
}

static void usb3_mmio_write(vm_offset_t base, unsigned offset, uint32_t value)
{
    *(volatile uint32_t *)(base + offset) = value;
    __asm__ volatile("dsb sy" ::: "memory");
}

static void usb3_delay_us(unsigned microseconds)
{
    uint64_t deadline = 0;
    clock_interval_to_deadline(microseconds, NSEC_PER_USEC, &deadline);
    while (mach_absolute_time() < deadline) {
        __asm__ volatile("yield");
    }
}

static IOLock *usb3_acquire_tcs_lock(void)
{
    IOLock *lock = NULL;
    if (tb710fu_rpmh_tcs2_lock) {
        lock = tb710fu_rpmh_tcs2_lock();
    } else {
        lock = __atomic_load_n(&gUsb3TcsLock, __ATOMIC_ACQUIRE);
        if (!lock) {
            IOLock *created = IOLockAlloc();
            if (!created) return NULL;
            IOLock *expected = NULL;
            if (__atomic_compare_exchange_n(&gUsb3TcsLock, &expected, created, 0,
                                            __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) {
                lock = created;
            } else {
                IOLockFree(created);
                lock = expected;
            }
        }
    }
    if (lock) IOLockLock(lock);
    return lock;
}

static int usb3_rpmh_init_locked(void)
{
    if (gUsb3RpmhInitialized) {
        return gUsb3Rsc != 0 && gUsb3LdoAddress != 0;
    }
    gUsb3RpmhInitialized = 1;

    const vm_offset_t cmd_db = ml_io_map(TB710FU_USB_CMD_DB_BASE, TB710FU_USB_CMD_DB_BYTES);
    const vm_offset_t rsc = ml_io_map(TB710FU_USB_RSC_DRV2_BASE, TB710FU_USB_RSC_BYTES);
    if (!cmd_db || !rsc) return 0;

    uint8_t *db = (uint8_t *)IOMallocData(TB710FU_USB_CMD_DB_BYTES);
    if (!db) return 0;

    volatile uint32_t *db_words = (volatile uint32_t *)cmd_db;
    for (unsigned offset = 0; offset < TB710FU_USB_CMD_DB_BYTES; offset += 4u) {
        const uint32_t word = db_words[offset / 4u];
        db[offset] = (uint8_t)word;
        db[offset + 1u] = (uint8_t)(word >> 8);
        db[offset + 2u] = (uint8_t)(word >> 16);
        db[offset + 3u] = (uint8_t)(word >> 24);
    }
    __asm__ volatile("dmb oshld" ::: "memory");

    // SM8650 (Pineapple / TB520FU lapis) /soc/ssphy@88e8000:
    //   vdd-supply  = ldog3 (880 mV)
    //   core-supply = ldoi3 (1200 mV, shared with eUSB2/DSI/CSI; never disabled on USB3 stop)
    //   ref_clk_src = RPMH_CXO_CLK (xo.lvl = 3; never disabled on USB3 stop)
    struct tb710fu_cdc_rpmh_resource rail = {0u, {0u}, 0u};
    struct tb710fu_cdc_rpmh_resource core_rail = {0u, {0u}, 0u};
    struct tb710fu_cdc_rpmh_resource xo_rail = {0u, {0u}, 0u};
    (void)tb710fu_cdc_cmd_db_find(db, TB710FU_USB_CMD_DB_BYTES, "ldog3", &rail);
    (void)tb710fu_cdc_cmd_db_find(db, TB710FU_USB_CMD_DB_BYTES, "ldoi3", &core_rail);
    (void)tb710fu_cdc_cmd_db_find(db, TB710FU_USB_CMD_DB_BYTES, "xo.lvl", &xo_rail);
    IOFreeData(db, TB710FU_USB_CMD_DB_BYTES);

    uint32_t xo_idx = 1u;
    if (xo_rail.address && xo_rail.level_count) {
        (void)tb710fu_cdc_rpmh_level_index(&xo_rail, 3u, &xo_idx);
    }

    printf("TB710FU CDC: usb3 rails ldog3=0x%x ldoi3=0x%x xo=0x%x(idx=%u,cnt=%u)\n",
           rail.address, core_rail.address, xo_rail.address, xo_idx, xo_rail.level_count);

    if (!rail.address) return 0;
    gUsb3Rsc = rsc;
    gUsb3LdoAddress = rail.address;
    gUsb3CoreLdoAddress = core_rail.address;
    gUsb3XoAddress = xo_rail.address;
    gUsb3XoIndex = xo_idx;
    return 1;
}

static int usb3_rpmh_issue_locked(const struct tb710fu_cdc_rsc_layout *layout,
                                  const uint32_t *addresses, const uint32_t *values,
                                  unsigned count)
{
    struct tb710fu_cdc_rpmh_write writes[18];
    unsigned n = tb710fu_cdc_rpmh_active_request(layout, 2u, addresses,
                                                 values, count, writes,
                                                 sizeof(writes) / sizeof(writes[0]));
    if (!n) return 0;
    for (unsigned i = 0; i < n; ++i) {
        usb3_mmio_write(gUsb3Rsc, 0xd00u + writes[i].offset, writes[i].value);
    }
    usb3_delay_us(2000u);
    n = tb710fu_cdc_rpmh_finish(layout, 2u, writes,
                                sizeof(writes) / sizeof(writes[0]));
    if (!n) return 0;
    for (unsigned i = 0; i < n; ++i) {
        usb3_mmio_write(gUsb3Rsc, 0xd00u + writes[i].offset, writes[i].value);
    }
    return 1;
}

static void cdc_display_thread(void *argument, wait_result_t wait_result)
{
    (void)argument;
    (void)wait_result;
    if (gDisplaySafeStart != 0) {
        const uint64_t now = mach_absolute_time();
        if (now < gDisplaySafeStart) {
            (void)assert_wait_deadline((event_t)&gDisplaySafeStart, THREAD_UNINT, gDisplaySafeStart);
            thread_block(THREAD_CONTINUE_NULL);
        }
    }
    if (tb710fu_a750_start) {
        tb710fu_a750_start();
    }
    if (native_tb710fu_gop_display_start) {
        native_tb710fu_gop_display_start();
    }
    (void)thread_terminate(current_thread());
    thread_block(THREAD_CONTINUE_NULL);
}

void tb710fu_cdc_start(void)
{
    if (__atomic_exchange_n(&gAttempted, 1u, __ATOMIC_ACQ_REL)) return;
    uint32_t settle_ms = 4000u;
    PE_parse_boot_argn("tb710fu-gop-settle", &settle_ms, sizeof(settle_ms));
    clock_interval_to_deadline(settle_ms, NSEC_PER_MSEC, &gDisplaySafeStart);
    __atomic_store_n(&gSmmuSettled, 1u, __ATOMIC_RELEASE);
    if (!gDisplayThreadStarted && native_tb710fu_gop_display_start) {
        thread_t worker = THREAD_NULL;
        if (kernel_thread_start(cdc_display_thread, NULL, &worker) == KERN_SUCCESS) {
            gDisplayThreadStarted = 1;
            thread_deallocate(worker);
        }
    }
}

int tb710fu_cdc_owns_display(void)
{
    return 1;
}

int tb710fu_cdc_hw_ready(void)
{
    return __atomic_load_n(&gSmmuSettled, __ATOMIC_ACQUIRE) != 0;
}

// True only while tb710fu-cdc actually owns the USB/DWC3 hardware and has not
// yielded to the host. The current stub never adopts DWC3/GCC, so cold-boot
// USBSTS.CNR recovery must not treat gSmmuSettled as an ownership conflict.
int tb710fu_cdc_owns_usb(void)
{
    return 0;
}

int tb710fu_cdc_smmu_settled(void)
{
    return __atomic_load_n(&gSmmuSettled, __ATOMIC_ACQUIRE) != 0;
}

vm_offset_t tb710fu_cdc_smmu_va(void)
{
    return 0;
}

int tb710fu_cdc_smmu_info(uint32_t *slot, uint32_t *bank)
{
    (void)slot;
    (void)bank;
    return 0;
}

// Deprecated shim: retained for existing weak-import callers.
int tb710fu_cdc_yield_to_host(void)
{
    return 1;
}

void tb710fu_cdc_reclaim_from_host(void)
{
}

int tb710fu_cdc_usb3_supply(int enable)
{
    IOLock *lock = usb3_acquire_tcs_lock();
    if (!lock) return 0;

    int ok = usb3_rpmh_init_locked();
    if (ok) {
        const struct tb710fu_cdc_rsc_layout layout =
            tb710fu_cdc_rsc_layout(usb3_mmio_read(gUsb3Rsc, 0));
        ok = layout.tcs_stride != 0;
        if (ok) {
            const unsigned irq_offset = 0xd00u + layout.irq_enable;
            const uint32_t mask = 1u << 2;
            const uint32_t previous = usb3_mmio_read(gUsb3Rsc, irq_offset);
            ok = previous != UINT32_MAX;
            if (ok) {
                if (tb710fu_rpmh_irq_update) {
                    ok = tb710fu_rpmh_irq_update(gUsb3Rsc + irq_offset, mask, mask) != UINT32_MAX;
                } else {
                    usb3_mmio_write(gUsb3Rsc, irq_offset, previous | mask);
                }
            }
            const uint32_t addresses[] = {
                gUsb3LdoAddress + 8u, gUsb3LdoAddress, gUsb3LdoAddress + 4u
            };
            const uint32_t values[] = {
                7u, 880u, enable ? 1u : 0u
            };
            if (ok) {
                if (enable && gUsb3CoreLdoAddress) {
                    const uint32_t core_addr[] = {
                        gUsb3CoreLdoAddress + 8u, gUsb3CoreLdoAddress, gUsb3CoreLdoAddress + 4u
                    };
                    const uint32_t core_val[] = { 7u, 1200u, 1u };
                    (void)usb3_rpmh_issue_locked(&layout, core_addr, core_val, 3u);
                }
                if (enable && gUsb3XoAddress) {
                    const uint32_t xo_addr = gUsb3XoAddress;
                    const uint32_t xo_val = gUsb3XoIndex;
                    (void)usb3_rpmh_issue_locked(&layout, &xo_addr, &xo_val, 1u);
                }
                const unsigned first = enable ? 0u : 2u;
                ok = usb3_rpmh_issue_locked(&layout, addresses + first, values + first,
                                            3u - first);
                if (tb710fu_rpmh_irq_update) {
                    (void)tb710fu_rpmh_irq_update(gUsb3Rsc + irq_offset, mask, previous & mask);
                } else {
                    usb3_mmio_write(gUsb3Rsc, irq_offset, (usb3_mmio_read(gUsb3Rsc, irq_offset) & ~mask) | (previous & mask));
                }
            }
        }
    }

    IOLockUnlock(lock);
    return ok;
}

// Cold-boot eUSB2 (0x088e3000) power-rail recovery.
// Uses CdcBoardPower.h's four board rails; ldoi1/ldob15/ldob5 are optional
// (weak_import provider), and ldoi3 is always shared with the USB3 PHY and never
// disabled. Returns 0 when any requested rail is unavailable or cannot be enabled.
int tb710fu_eusb2_rails_enable(void)
{
    IOLock *lock = usb3_acquire_tcs_lock();
    if (!lock) return 0;

    int ok = usb3_rpmh_init_locked();
    if (!ok || !gUsb3Rsc) {
        IOLockUnlock(lock);
        return 0;
    }
    const vm_offset_t rsc = gUsb3Rsc;
    const vm_offset_t cmd_db = ml_io_map(TB710FU_USB_CMD_DB_BASE, TB710FU_USB_CMD_DB_BYTES);
    if (!cmd_db) {
        IOLockUnlock(lock);
        return 0;
    }

    uint8_t *db = (uint8_t *)IOMallocData(TB710FU_USB_CMD_DB_BYTES);
    if (!db) {
        ml_io_unmap(cmd_db, TB710FU_USB_CMD_DB_BYTES);
        IOLockUnlock(lock);
        return 0;
    }
    volatile uint32_t *db_words = (volatile uint32_t *)cmd_db;
    for (unsigned offset = 0; offset < TB710FU_USB_CMD_DB_BYTES; offset += 4u) {
        const uint32_t word = db_words[offset / 4u];
        db[offset] = (uint8_t)word;
        db[offset + 1u] = (uint8_t)(word >> 8);
        db[offset + 2u] = (uint8_t)(word >> 16);
        db[offset + 3u] = (uint8_t)(word >> 24);
    }
    __asm__ volatile("dmb oshld" ::: "memory");

    const struct tb710fu_cdc_rsc_layout layout =
        tb710fu_cdc_rsc_layout(usb3_mmio_read(rsc, 0));
    ok = layout.tcs_stride != 0;
    if (ok) {
        const unsigned irq_offset = 0xd00u + layout.irq_enable;
        const uint32_t mask = 1u << 2;
        const uint32_t previous = usb3_mmio_read(rsc, irq_offset);
        ok = previous != UINT32_MAX;
        if (ok) {
            if (tb710fu_rpmh_irq_update) {
                ok = tb710fu_rpmh_irq_update(rsc + irq_offset, mask, mask) != UINT32_MAX;
            } else {
                usb3_mmio_write(rsc, irq_offset, previous | mask);
            }
        }
        for (unsigned i = 0; ok && i < TB710FU_CDC_PHY_RAIL_COUNT; ++i) {
            const struct tb710fu_cdc_board_rail *rail = &tb710fu_cdc_phy_rails[i];
            struct tb710fu_cdc_rpmh_resource res = {0u, {0u}, 0u};
            if (tb710fu_cdc_cmd_db_find(db, TB710FU_USB_CMD_DB_BYTES, rail->resource, &res) !=
                    TB710FU_CDC_RPMH_OK || !res.address) {
                printf("TB710FU CDC: eUSB2 rail %s missing from cmd-db\n", rail->resource);
                ok = 0;
                break;
            }
            const uint32_t addresses[] = {
                res.address + 8u, res.address, res.address + 4u
            };
            const uint32_t values[] = { 7u, rail->millivolts, 1u };
            ok = usb3_rpmh_issue_locked(&layout, addresses, values, 3u);
            if (!ok) printf("TB710FU CDC: eUSB2 rail %s rpmh failed\n", rail->resource);
        }
        if (tb710fu_rpmh_irq_update) {
            (void)tb710fu_rpmh_irq_update(rsc + irq_offset, mask, previous & mask);
        } else {
            usb3_mmio_write(rsc, irq_offset,
                            (usb3_mmio_read(rsc, irq_offset) & ~mask) | (previous & mask));
        }
    }

    IOFreeData(db, TB710FU_USB_CMD_DB_BYTES);
    ml_io_unmap(cmd_db, TB710FU_USB_CMD_DB_BYTES);
    IOLockUnlock(lock);
    return ok;
}
