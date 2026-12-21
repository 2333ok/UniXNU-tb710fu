// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <sys/param.h>
#include <sys/errno.h>
#include <sys/sysctl.h>

#include "Tb710fuBacklightControl.h"
#include "Tb710fuInput.h"

static int panel_brightness_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;

    int percent;
    if (req->oldptr) {
        const int error = tb710fu_backlight_panel_get(&percent);
        if (error) return error;
        const int copy_error = SYSCTL_OUT(req, &percent, sizeof(percent));
        if (copy_error) return copy_error;
    } else if (!req->newptr) {
        return SYSCTL_OUT(req, NULL, sizeof(percent));
    }

    if (!req->newptr) return 0;
    if (req->newlen != sizeof(percent)) return EINVAL;
    const int error = SYSCTL_IN(req, &percent, sizeof(percent));
    return error ? error : tb710fu_backlight_panel_set(percent);
}

/* The handler applies normal IOService console/root policy to writes. */
SYSCTL_PROC(_kern, OID_AUTO, tb710fu_brightness,
    CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, panel_brightness_sysctl, "I", "TB710FU panel brightness in percent");

static int auto_brightness_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = tb710fu_backlight_auto_get_enabled();
    int err = sysctl_handle_int(oidp, &val, 0, req);
    if (err || !req->newptr) return err;
    tb710fu_backlight_auto_enable(val != 0);
    return 0;
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_auto_brightness,
    CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, auto_brightness_sysctl, "I", "TB710FU ambient-light auto-brightness enable (0/1)");

static int cover_closed_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = tb710fu_cover_is_closed();
    return SYSCTL_OUT(req, &val, sizeof(val));
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_cover_closed,
    CTLTYPE_INT | CTLFLAG_RD | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, cover_closed_sysctl, "I", "TB710FU flip-cover Hall sensor GPIO66 (1=closed 0=open -1=unmapped)");

static int torch_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = tb710fu_torch_get_ma();
    int err = sysctl_handle_int(oidp, &val, 0, req);
    if (err || !req->newptr) return err;
    return tb710fu_torch_set_ma(val);
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_torch,
    CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, torch_sysctl, "I", "TB710FU PM8550 rear torch LED current in mA (0=off, 1..200)");

static int double_tap_wake_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = tb710fu_double_tap_wake_get();
    int err = sysctl_handle_int(oidp, &val, 0, req);
    if (err || !req->newptr) return err;
    tb710fu_double_tap_wake_set(val != 0);
    return 0;
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_double_tap_wake,
    CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, double_tap_wake_sysctl, "I", "TB710FU double-tap-to-wake enable (0/1)");

static int pen_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = tb710fu_pen_get();
    int err = sysctl_handle_int(oidp, &val, 0, req);
    if (err || !req->newptr) return err;
    tb710fu_pen_set(val != 0);
    return 0;
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_pen,
    CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, pen_sysctl, "I", "TB710FU active stylus (Tab Pen Plus) enable (0/1)");

static int pogo_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = tb710fu_pogo_get();
    int err = sysctl_handle_int(oidp, &val, 0, req);
    if (err || !req->newptr) return err;
    tb710fu_pogo_set(val != 0);
    return 0;
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_pogo,
    CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, pogo_sysctl, "I", "TB710FU 3-pin Pogo keyboard/touchpad enable (0/1)");

static int pogo_attached_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = tb710fu_pogo_attached_get();
    return SYSCTL_OUT(req, &val, sizeof(val));
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_pogo_attached,
    CTLTYPE_INT | CTLFLAG_RD | CTLFLAG_ANYBODY | CTLFLAG_LOCKED,
    NULL, 0, pogo_attached_sysctl, "I", "TB710FU Pogo keyboard plug sensor GPIO81 (1=attached 0=detached -1=unmapped)");


extern vm_offset_t ml_io_map(vm_offset_t phys_addr, vm_size_t size);
extern void delay(int usec);

static inline uint32_t plat_rd32(vm_offset_t base, unsigned offset)
{
    uint32_t v = *(volatile uint32_t *)(base + offset);
    __asm__ volatile("dmb oshld" ::: "memory");
    return v;
}

static inline void plat_wr32(vm_offset_t base, unsigned offset, uint32_t value)
{
    __asm__ volatile("dmb oshst" ::: "memory");
    *(volatile uint32_t *)(base + offset) = value;
    __asm__ volatile("dsb oshst" ::: "memory");
}

static int plat_spmi_wait(vm_offset_t regs)
{
    for (unsigned attempt = 0; attempt < 1000u; ++attempt) {
        const uint32_t status = plat_rd32(regs, 8u);
        if (status & 1u) return !(status & 0xeu);
        delay(10);
    }
    return 0;
}

static int plat_spmi_read(vm_offset_t observers, unsigned apid, uint8_t addr, uint8_t *val)
{
    const vm_offset_t obs = observers + (size_t)0x20u * apid;
    plat_wr32(obs, 0u, (1u << 27) | ((uint32_t)addr << 4));
    if (!plat_spmi_wait(obs)) return 0;
    *val = (uint8_t)plat_rd32(obs, 24u);
    return 1;
}

static int plat_spmi_write(vm_offset_t channels, unsigned apid, uint8_t addr, uint8_t val)
{
    const vm_offset_t ch = channels + (size_t)0x1000u * apid;
    plat_wr32(ch, 16u, val);
    plat_wr32(ch, 0u, (0u << 27) | ((uint32_t)addr << 4));
    return plat_spmi_wait(ch);
}

static int plat_set_reboot_mode_sdam(uint8_t mode)
{
    const vm_offset_t core = ml_io_map(0x0c400000ULL, 0x3000u);
    const vm_offset_t config = ml_io_map(0x0c42d000ULL, 0x4000u);
    if (!core || !config) return 0;
    const uint32_t count = plat_rd32(core, 0x04u) & 0x7ffu;
    int apid = -1;
    for (uint32_t i = 0; i < count && i < 1024u; ++i) {
        const uint32_t mapping = plat_rd32(core, 0x2000u + i * 4u);
        const uint32_t owner = plat_rd32(config, i * 4u) & 7u;
        if (((mapping >> 8) & 0xfffu) == 0x071u && owner == 0u) {
            apid = (int)i;
            break;
        }
    }
    if (apid < 0) return 0;
    const vm_offset_t obs = ml_io_map(0x0c440000ULL, (size_t)0x20u * ((size_t)apid + 1u));
    const vm_offset_t ch = ml_io_map(0x0c500000ULL, (size_t)0x1000u * ((size_t)apid + 1u));
    if (!obs || !ch) return 0;
    uint8_t oldv = 0, newv = 0;
    (void)plat_spmi_read(obs, (unsigned)apid, 0x48u, &oldv);
    const uint8_t want = (uint8_t)((oldv & 0x01u) | (uint8_t)((mode & 0x7fu) << 1));
    const int w1 = plat_spmi_write(ch, (unsigned)apid, 0x48u, want);
    (void)plat_spmi_read(obs, (unsigned)apid, 0x48u, &newv);
    return w1;
}

int tb710fu_reboot_bootloader(int do_reset)
{
    const int ok = plat_set_reboot_mode_sdam(0x02u);
    if (do_reset && ok) {
        delay(50000);
        register uint64_t x0 __asm__("x0") = 0x84000009ULL;
        register uint64_t x1 __asm__("x1") = 0;
        register uint64_t x2 __asm__("x2") = 0;
        register uint64_t x3 __asm__("x3") = 0;
        __asm__ volatile("smc #0" : "+r"(x0), "+r"(x1), "+r"(x2), "+r"(x3) :: "memory");
        for (;;) __asm__ volatile("wfi");
    }
    return ok ? 0 : EIO;
}

static int reboot_bootloader_sysctl SYSCTL_HANDLER_ARGS
{
    (void)oidp;
    (void)arg1;
    (void)arg2;
    int val = 0;
    int err = sysctl_handle_int(oidp, &val, 0, req);
    if (err || !req->newptr) return err;
    if (val != 1 && val != 2) return EINVAL;
    return tb710fu_reboot_bootloader(val == 2 ? 1 : 0);
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_reboot_bootloader,
    CTLTYPE_INT | CTLFLAG_RW | CTLFLAG_LOCKED,
    NULL, 0, reboot_bootloader_sysctl, "I",
    "Set PMK8550 SDAM2 bootloader mode (1=arm only, 2=arm and PSCI reset to fastboot)");

extern void tb710fu_cpufreq_report(void) __attribute__((weak_import));
extern void tb710fu_a750_report(void) __attribute__((weak_import));
extern void tb710fu_gop_display_report(void) __attribute__((weak_import));

static int perf_dump_sysctl SYSCTL_HANDLER_ARGS
{
    int val = 0;
    if (tb710fu_cpufreq_report) tb710fu_cpufreq_report();
    if (tb710fu_a750_report) tb710fu_a750_report();
    if (tb710fu_gop_display_report) tb710fu_gop_display_report();
    return SYSCTL_OUT(req, &val, sizeof(val));
}

SYSCTL_PROC(_kern, OID_AUTO, tb710fu_perf_dump,
    CTLTYPE_INT | CTLFLAG_RD | CTLFLAG_LOCKED,
    NULL, 0, perf_dump_sysctl, "I", "On-demand CPU/GPU/Display perf report to dmesg");
