// SPDX-License-Identifier: BSD-2-Clause-Patent
// Release display/SMMU startup coordinator (USB CDC debug console, log ring,
// command shell, and panic drain removed).
#include <stddef.h>
#include <stdint.h>

#include <kern/clock.h>
#include <kern/sched_prim.h>
#include <kern/thread.h>
#include <mach/kern_return.h>
#include <mach/vm_types.h>
#include <pexpert/pexpert.h>

extern void native_tb710fu_gop_display_start(void) __attribute__((weak_import));
extern void tb710fu_a750_start(void) __attribute__((weak_import));

static uint32_t gAttempted;
static uint32_t gSmmuSettled;
static int gDisplayThreadStarted;
static uint64_t gDisplaySafeStart;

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

int tb710fu_cdc_yield_to_host(void)
{
    return 1;
}

void tb710fu_cdc_reclaim_from_host(void)
{
}

int tb710fu_cdc_usb3_supply(int enable)
{
    (void)enable;
    return 0;
}
