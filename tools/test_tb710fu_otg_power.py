"""Host regression gate for the TB710FU Slot B cold-boot CNR recovery.

Static checks over the OTG driver, the shared eUSB2 rail provider and the
release boot-args. They pin the patch contract and its redlines:

  * Cold-boot recovery is gated on xHCI operational USBSTS.CNR=1 after >=200 ms,
    USBCMD.RS=0, (!coldBootClocksActive || !coldBootPhyAdoptable) and
    !tb710fu_cdc_owns_usb(), and lives strictly outside the
    usb3Mode>0 && !dpOnly4Lane branch (never reads DWC3 GSTS/GCTL as USBSTS/USBCMD).
  * tb710fu_eusb2_rails_enable() acquires the shared USB3 RPMh TCS2 lock,
    initializes the RSC global and returns 0 when uninitialized.
  * GCC USB30_PRIM recovery reads GDSC (0x4/0x8 bit16) and the five branch
    clocks (+0x18/0x24/0x28/0x88/0x8c) before writing, and never pulses BCR +0x0.
  * eUSB2 PHY (0x088e3000) uses the exact 28 masked init entries from
    CdcBoardPower.h, weak-import rails (ldoi1/ldob15/ldob5) with safe skip,
    and repeater 0x46 enable / 0x08 bit7 ready diagnostics.
  * R1: no USBCMD write while CNR=1, no -40/-41 hard-fail becoming kRoleBlocked;
    CNR timeout only publishes ioreg diagnostic properties.
  * R2: GCC/eUSB2 writes are conditional on cold-boot evidence and read-back;
    failure downgrades to diagnostics without changing Role/Stage semantics.
  * R3: host mode asserts GCTL.bit0==1 and GUCTL1.bit26==0, replays both and
    reads back; boot-args stay strictly below 1020 bytes.
"""
import importlib.util
import re
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import tb710fu_bootargs

OTG_SOURCE = ROOT / 'package/Tb710fuOtg/Tb710fuOtg.cpp'
OTG_ABI = ROOT / 'package/Tb710fuOtg/Tb710fuOtgAbi.h'
OTG_DP = ROOT / 'package/Tb710fuOtg/Tb710fuDp.h'
OTG_PHY = ROOT / 'package/Tb710fuOtg/Tb710fuUsb3Phy.h'
CDC_BOARD = ROOT / 'package/Tb710fuUsbCdc/CdcBoardPower.h'
CDC_XNU = ROOT / 'package/Tb710fuUsbCdc/CdcXnu.c'
OTG_BUILD = ROOT / 'scripts/build-tb710fu-otg.py'
PACK_IMAGE = ROOT / 'tools/tb520fu/pack_image.py'
RELEASE_TOML = ROOT / 'release/release01/unixnu.toml'
BOOT_ARGS_TOML = ROOT / 'board.toml'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def match_brace(text, open_index):
    """Return the index of the '}' matching text[open_index], skipping comments/literals."""
    depth = 0
    i = open_index
    n = len(text)
    while i < n:
        c = text[i]
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            i = n if j < 0 else j + 1
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            if j < 0:
                raise AssertionError('unterminated block comment')
            i = j + 2
            continue
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == '\\' else 1
            i += 1
            continue
        if c == "'":
            i += 1
            while i < n and text[i] != "'":
                i += 2 if text[i] == '\\' else 1
            i += 1
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise AssertionError('unbalanced braces')


def unique_body(text, marker):
    start = text.find(marker)
    if start < 0:
        raise AssertionError('missing marker: ' + marker)
    if text.find(marker, start + 1) >= 0:
        raise AssertionError('marker is not unique: ' + marker)
    brace = text.index('{', start + len(marker))
    end = match_brace(text, brace)
    return text[brace + 1:end]


def block_after(text, marker):
    """Body of the first {...} block following marker (marker excludes '{')."""
    start = text.index(marker)
    brace = text.index('{', start + len(marker))
    end = match_brace(text, brace)
    return text[brace + 1:end]


def body_with_brace(text, marker):
    """Body of the {...} block whose opening '{' is the last char of marker."""
    start = text.find(marker)
    if start < 0:
        raise AssertionError('missing marker: ' + marker)
    if text.find(marker, start + 1) >= 0:
        raise AssertionError('marker is not unique: ' + marker)
    brace = start + len(marker) - 1
    assert text[brace] == '{'
    return text[brace + 1:match_brace(text, brace)]


def parse_masked_entries(text, marker):
    body = block_after(text, marker)
    rows = re.findall(r'\{(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+)\}', body)
    return [(int(o, 16), int(m, 16), int(v, 16)) for o, m, v in rows]


class ColdBootCnrGateTests(unittest.TestCase):
    def setUp(self):
        self.source = OTG_SOURCE.read_text(encoding='utf-8')
        self.phy = OTG_PHY.read_text(encoding='utf-8')
        self.switch = unique_body(self.source, 'bool switchDwc3Role(bool host)')
        self.enter = unique_body(self.source, 'static OtgRole enterHostMode()')
        self.start = self.enter.index('// Cold-boot CNR recovery: CNR and RS are read from xHCI operational')
        self.host_start = self.enter.index('started = host->start(gHostNub);')
        self.after_start = self.enter.index('gOtgStage = 20;')
        self.gate = self.enter[self.start:self.after_start]
        self.branch = self.switch.index('if (host && usb3Mode > 0 && !DpPhy::gPhy.dpOnly4Lane)')

    def test_cold_boot_recovery_runs_before_apple_xhci_start(self):
        self.assertLess(self.start, self.host_start,
                        'cold-boot CNR recovery must precede AppleUSBXHCI::start()')
        recovery = self.enter[self.start:self.host_start]
        self.assertIn('recoverGccUsb30Prim()', recovery)
        self.assertIn('recoverEusb2Phy()', recovery)
        self.assertIn('cold-boot CNR pre-start sts=', recovery)
        post = self.enter[self.host_start:self.after_start]
        self.assertNotIn('recoverGccUsb30Prim', post)
        self.assertNotIn('recoverEusb2Phy', post)
        self.assertNotIn('const uint32_t capLen = gXhciRegs.va[0] & 0xffu;', self.enter)

    def test_cnr_predicate_reads_xhci_op_registers_and_outside_usb3_branch(self):
        self.assertNotIn('0x118 / 4', self.switch[:self.branch + 120],
                         'DWC3 GSTS must never be treated as xHCI USBSTS')
        self.assertNotIn('0x110 / 4', self.switch[:self.branch + 120],
                         'DWC3 GCTL must never be treated as xHCI USBCMD.RS')
        gate = self.gate
        self.assertIn('constexpr uint32_t kUsbStsCnr = 1u << 11;', gate)
        self.assertIn('constexpr unsigned kColdBootCnrWaitMs = 200u;', gate)
        self.assertIn('const volatile uint32_t *preOp = gXhciRegs.va + capLen / 4u;', gate)
        self.assertIn('const uint32_t cmdBefore = preOp[0];', gate)
        self.assertIn('const uint32_t stsBefore = preOp[1];', gate)
        self.assertIn('(stsBefore & kUsbStsCnr) && !(cmdBefore & 1u)', gate)
        self.assertIn('(preOp[1] & kUsbStsCnr); ++waited', gate)
        self.assertIn('const uint32_t stsAfterWait = preOp[1];', gate)
        self.assertIn('const uint32_t cmdAfterWait = preOp[0];', gate)
        self.assertIn('(stsAfterWait & kUsbStsCnr) && !(cmdAfterWait & 1u)', gate)
        self.assertIn('const bool cdcActive = tb710fu_cdc_owns_usb && tb710fu_cdc_owns_usb();',
                      self.enter)
        self.assertNotIn('cdcActive = tb710fu_cdc_hw_ready', self.enter)
        self.assertIn('coldBootClocksActive(&clk)', gate)
        self.assertIn('coldBootPhyAdoptable(&phy)', gate)
        self.assertIn('const bool clocksBefore = coldBootClocksActive(&clk);', gate)
        self.assertIn('const bool phyBefore = coldBootPhyAdoptable(&phy);', gate)
        self.assertIn('(!clocksBefore || !phyBefore)', gate)
        self.assertNotIn('gbl.va[0x118 / 4]', gate)
        self.assertNotIn('gbl.va[0x110 / 4]', gate)
        self.assertIn('kCdcActive', gate)
        self.assertNotIn('recoverGccUsb30Prim', gate[gate.index('if (cdcActive) {'):gate.index('} else {')])
        self.assertLess(gate.index('recoverGccUsb30Prim()'),
                        gate.index('// Wait once more for CNR to clear before AppleUSBXHCI::start().'))
        self.assertLess(gate.index('// Wait once more for CNR to clear before AppleUSBXHCI::start().'),
                        gate.index('started = host->start(gHostNub);'))

    def test_no_xhci_mapping_stays_diagnostic_only(self):
        no_map = body_with_brace(self.gate, 'if (!gXhciRegs.va) {')
        self.assertIn('ColdBootCnrDiag::kNoXhciMapping', no_map)
        self.assertIn('cold-boot CNR skipped (no xHCI mapping, diagnostic only)', no_map)
        self.assertIn('kNoXhciMapping = 6', self.phy)
        self.assertIn('kGccMapFailed = 7', self.phy)
        self.assertNotIn('recoverGccUsb30Prim', no_map)
        self.assertNotIn('recoverEusb2Phy', no_map)
        self.assertNotIn('mapMmio', no_map)
        self.assertNotIn('op[0] =', no_map)
        self.assertEqual(self.enter.count('ColdBootCnrDiag::kCdcActive'), 1)

    def test_gcc_map_failure_never_enters_write_paths(self):
        self.assertIn('const bool gccMapped = mapMmio(cnrGcc, Usb3Phy::kGccUsb, 0x1000);', self.gate)
        gcc_branch = body_with_brace(self.gate, 'if (!gccMapped) {')
        self.assertIn('ColdBootCnrDiag::kGccMapFailed', gcc_branch)
        self.assertIn('diagnostic only', gcc_branch)
        self.assertNotIn('recoverGccUsb30Prim', gcc_branch)
        self.assertNotIn('recoverEusb2Phy', gcc_branch)
        else_marker = '} else {\n                        const bool clocksBefore = coldBootClocksActive(&clk);'
        self.assertIn(else_marker, self.gate)
        recovery = self.gate[self.gate.index(else_marker):]
        self.assertIn('recoverGccUsb30Prim()', recovery)
        self.assertIn('recoverEusb2Phy()', recovery)
        self.assertNotIn('if (!gccMapped)', recovery)
        self.assertGreater(self.gate.index('if (!gccMapped) {'),
                           self.gate.index('mapMmio(cnrGcc, Usb3Phy::kGccUsb, 0x1000)'))
        self.assertLess(self.gate.index('if (!gccMapped) {'),
                        self.gate.index('recoverGccUsb30Prim()'))

    def test_cdc_active_never_contends_for_gcc_window(self):
        cdc_branch = body_with_brace(self.gate, 'if (cdcActive) {')
        self.assertIn('ColdBootCnrDiag::kCdcActive', cdc_branch)
        self.assertNotIn('mapMmio', cdc_branch)
        self.assertNotIn('recoverGccUsb30Prim', cdc_branch)
        self.assertNotIn('recoverEusb2Phy', cdc_branch)
        # gSmmuSettled/tb710fu_cdc_hw_ready() must never block cold-boot CNR
        # recovery: only tb710fu_cdc_owns_usb() reports real USB ownership.
        self.assertIn('int tb710fu_cdc_owns_usb(void) __attribute__((weak));', self.source)
        owns = unique_body(CDC_XNU.read_text(encoding='utf-8'), 'int tb710fu_cdc_owns_usb(void)')
        self.assertEqual(owns.strip(), 'return 0;')
        ready = unique_body(CDC_XNU.read_text(encoding='utf-8'), 'int tb710fu_cdc_hw_ready(void)')
        self.assertIn('gSmmuSettled', ready)

    def test_read_only_predicates_match_cdc_hardware(self):
        src = self.source
        self.assertIn('static inline bool coldBootClocksActive(const ColdBootClockState *s)', src)
        self.assertIn('static inline bool coldBootPhyAdoptable(const ColdBootPhyState *s)', src)
        clocks = unique_body(src, 'static inline bool coldBootClocksActive(const ColdBootClockState *s)')
        self.assertIn('!(s->reset & 1u) && (s->power_status & Usb3Phy::kGdscPowerOn)', clocks)
        for name in ('master', 'sleep', 'mock_utmi', 'config', 'aggregate'):
            self.assertIn('coldBootBranchActive(s->' + name, clocks)
        phy = unique_body(src, 'static inline bool coldBootPhyAdoptable(const ColdBootPhyState *s)')
        self.assertIn('!(s->reset & 1u) && (s->reference & 1u)', phy)
        self.assertIn('(s->common0 & 9u) == 9u', phy)
        self.assertIn('!(s->control5 & 2u)', phy)
        self.assertIn('!(s->control0 & (3u << 3))', phy)
        cdc = (ROOT / 'package/Tb710fuUsbCdc/CdcHardware.h').read_text(encoding='utf-8')
        self.assertIn('return !(s->reset & 1u) && (s->power_status & (1u << 16)) &&', cdc)
        self.assertIn('return tb710fu_cdc_phy_clocked(s->reset, s->reference) &&', cdc)


class CompileDiagnosticsScopeTests(unittest.TestCase):
    """Guard the CI #261 Tb710fuOtg.cpp compile errors and -Wsign-conversion warnings."""

    def setUp(self):
        self.source = OTG_SOURCE.read_text(encoding='utf-8')
        self.dp = OTG_DP.read_text(encoding='utf-8')

    def test_xhci_diag_globals_declared_before_publish_state(self):
        publish = unique_body(self.source, 'void publishState(int mode, int role, int stage, uint32_t ucsiStatus,')
        decls = ('gXhciUsbcmdBefore', 'gXhciUsbstsBefore', 'gXhciUsbcmdAfter',
                 'gXhciUsbstsAfter', 'gXhciCnrForceStart',
                 'gColdBootClocksBefore', 'gColdBootPhyBefore', 'gColdBootEusb2Step')
        props = ('Tb710fuOtgXhciUsbcmdBefore', 'Tb710fuOtgXhciUsbstsBefore',
                 'Tb710fuOtgXhciUsbcmdAfter', 'Tb710fuOtgXhciUsbstsAfter',
                 'Tb710fuOtgXhciCnrForceStart', 'Tb710fuOtgColdBootClocksBefore',
                 'Tb710fuOtgColdBootPhyBefore', 'Tb710fuOtgColdBootEusb2Step')
        for name, prop in zip(decls, props):
            decl = 'static uint32_t %s = 0;' % name
            self.assertEqual(self.source.count(decl), 1, decl)
            self.assertLess(self.source.index(decl), self.source.index('class Tb710fuOtgStatus'),
                            '%s must be declared before Tb710fuOtgStatus::publishState' % name)
            self.assertIn('setProperty("%s"' % prop, publish)
        # No duplicate declarations inside the later role-manager anonymous namespace.
        role_ns = self.source[self.source.index('// Role Manager'):]
        for name in decls:
            self.assertNotIn('static uint32_t %s = 0;' % name, role_ns)

    def test_cnr_gcc_unmap_uses_anonymous_namespace_unmapMmio(self):
        self.assertNotIn('Usb3Phy::unmapMmio', self.source)
        gate = unique_body(self.source, 'static OtgRole enterHostMode()')
        gcc_mapped = gate[gate.index('if (gccMapped) {'):gate.index('if (!gccMapped) {')]
        self.assertIn('MmioRegion cnrGcc = {};', gate)
        self.assertIn('const bool gccMapped = mapMmio(cnrGcc, Usb3Phy::kGccUsb, 0x1000);', gate)
        self.assertIn('unmapMmio(cnrGcc);', gcc_mapped)
        self.assertEqual(gcc_mapped.count('unmapMmio(cnrGcc);'), 1)

    def test_dp_training_lane_byte_uses_unsigned_shift(self):
        self.assertEqual(self.dp.count('(p << 3)'), 0,
                         'signed uint8_t promotion in (p << 3) triggers -Wsign-conversion')
        self.assertEqual(self.dp.count('(static_cast<uint32_t>(p) << 3)'), 2)

    def test_cold_boot_diagnostic_assignment_pins_clocks_phy_and_eusb2_steps(self):
        gate = unique_body(self.source, 'static OtgRole enterHostMode()')
        self.assertIn('const bool clocksBefore = coldBootClocksActive(&clk);', gate)
        self.assertIn('const bool phyBefore = coldBootPhyAdoptable(&phy);', gate)
        self.assertIn('gColdBootClocksBefore = clocksBefore ? 1u : 0u;', gate)
        self.assertIn('gColdBootPhyBefore = phyBefore ? 1u : 0u;', gate)
        self.assertIn('(!clocksBefore || !phyBefore)', gate)
        self.assertIn('gColdBootEusb2Step = 0;', gate)
        self.assertIn('ColdBootCnrDiag::kRailsUnavailable', gate)
        self.assertIn('ColdBootCnrDiag::kEusb2WriteFailed', gate)
        self.assertIn('ColdBootCnrDiag::kRepeaterNotReady', gate)
        self.assertIn('? 1u : 0u) |', gate)
        self.assertIn('? 2u : 0u) |', gate)
        self.assertIn('? 4u : 0u);', gate)


class GccAndEusb2RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.phy = OTG_PHY.read_text(encoding='utf-8')
        self.gcc = unique_body(self.phy, 'static bool recoverGccUsb30Prim()')
        self.eusb2 = unique_body(self.phy, 'static bool recoverEusb2Phy()')
        self.writeback = unique_body(self.phy, 'static bool coldBootCnrWriteBack(')

    def test_gcc_reads_gdsc_and_five_branches_without_bcr_pulse(self):
        gcc = self.gcc
        self.assertIn('mapMmio(gcc, kGccUsb, 0x1000)', gcc)
        self.assertIn('read(gcc, kGdscCfg)', gcc)
        self.assertIn('read(gcc, kGdscStatus)', gcc)
        self.assertIn('kGdscPowerOn', gcc)
        self.assertIn('kUsb30BranchClocks[] = {0x18, 0x24, 0x28, 0x88, 0x8c}', self.phy)
        self.assertIn('for (unsigned offset : kUsb30BranchClocks)', gcc)
        self.assertIn('const uint32_t before = read(gcc, offset);', gcc)
        self.assertIn('coldBootCnrWriteBack(gcc, kGdscCfg, 1u, 1u)', gcc)
        self.assertIn('coldBootCnrWriteBack(gcc, kGdscCfg, kGdscPowerOn, kGdscPowerOn)', gcc)
        self.assertIn('coldBootCnrWriteBack(gcc, offset, 1u, 1u)', gcc)
        self.assertIn('read(gcc, kGdscStatus) & kGdscPowerOn', gcc)
        self.assertIn('never pulse GCC +0x0 (BCR)', gcc)
        self.assertNotIn('write(gcc, 0x0', gcc)
        self.assertNotIn('write(gcc, 0u', gcc)
        self.assertNotIn('change(gcc, 0x0', gcc)

    def test_writeback_verifies_every_write(self):
        wb = self.writeback
        self.assertIn('write(region, offset, (read(region, offset) & ~mask) | (value & mask));', wb)
        self.assertIn('return (read(region, offset) & mask) == (value & mask);', wb)

    def test_eusb2_uses_28_board_init_entries_and_weak_rails(self):
        eusb2 = self.eusb2
        self.assertIn('tb710fu_eusb2_rails_enable', eusb2)
        self.assertIn('ColdBootCnrDiag::kRailsUnavailable', eusb2)
        self.assertIn('mapMmio(eusb2, kEusb2Base, 0x1000)', eusb2)
        self.assertIn('for (const auto &entry : kEusb2Init)', eusb2)
        self.assertIn('coldBootCnrWriteBack(eusb2, entry.offset, entry.mask, entry.value)', eusb2)
        self.assertIn('repeaterSetHostMode(true)', eusb2)
        self.assertIn('lapis_qup1_i2c_read8', eusb2)
        self.assertIn('kRepeaterStatus', eusb2)
        self.assertIn('kRepeaterReady', eusb2)
        self.assertIn('ColdBootCnrDiag::kRepeaterNotReady', eusb2)
        self.assertNotIn('kRepeaterEnable', self.phy)
        self.assertIn('kRepeaterStatus = 0x08u', self.phy)
        self.assertIn('kRepeaterReady = 1u << 7', self.phy)
        board = CDC_BOARD.read_text(encoding='utf-8')
        board_entries = parse_masked_entries(board, 'static const struct tb710fu_cdc_masked_write tb710fu_cdc_phy_init[]')
        phy_entries = parse_masked_entries(self.phy, 'static constexpr MaskedWrite kEusb2Init[]')
        self.assertEqual(len(board_entries), 28)
        self.assertEqual(phy_entries, board_entries)
        self.assertIn('kEusb2Base = 0x088e3000', self.phy)
        xnu = CDC_XNU.read_text(encoding='utf-8')
        self.assertIn('tb710fu_eusb2_rails_enable', xnu)
        self.assertIn('__attribute__((weak_import))', xnu)
        self.assertIn('CdcBoardPower.h', xnu)
        self.assertIn('i < TB710FU_CDC_PHY_RAIL_COUNT', xnu)
        for rail in ('ldoi1', 'ldoi3', 'ldob15', 'ldob5'):
            self.assertIn('"' + rail + '"', board)
        self.assertIn('rail->resource', xnu)
        self.assertIn('rail->millivolts', xnu)
        self.assertIn('TB710FU_CDC_RPMH_OK', xnu)
        rails = body_with_brace(xnu, 'int tb710fu_eusb2_rails_enable(void)\n{')
        self.assertIn('IOLock *lock = usb3_acquire_tcs_lock();', rails)
        self.assertIn('if (!lock) return 0;', rails)
        self.assertIn('int ok = usb3_rpmh_init_locked();', rails)
        self.assertIn('if (!ok || !gUsb3Rsc) {', rails)
        self.assertIn('const vm_offset_t rsc = gUsb3Rsc;', rails)
        self.assertIn('usb3_rpmh_issue_locked(&layout, addresses, values, 3u)', rails)
        self.assertIn('IOLockUnlock(lock);', rails)
        self.assertNotIn('ml_io_unmap(rsc, TB710FU_USB_RSC_BYTES)', rails)
        self.assertLess(rails.index('usb3_rpmh_init_locked()'),
                        rails.index('usb3_rpmh_issue_locked('))
        self.assertLess(rails.index('usb3_acquire_tcs_lock()'),
                        rails.index('usb3_rpmh_issue_locked('))


class GctlScopeTests(unittest.TestCase):
    def setUp(self):
        self.enter = unique_body(OTG_SOURCE.read_text(encoding='utf-8'), 'static OtgRole enterHostMode()')

    def test_gctl_declared_in_enter_host_mode_scope_before_r3_replay(self):
        self.assertIn('volatile uint32_t *gctl = gbl.va + (0x110 / 4);', self.enter)
        decl = self.enter.index('volatile uint32_t *gctl = gbl.va + (0x110 / 4);')
        replay = self.enter.index('if (!gctlOk) *gctl = *gctl | 1u;')
        map_at = self.enter.index('if (mapMmio(gbl, kDwc3GlobalBase, 0x2000)')
        self.assertLess(map_at, decl)
        self.assertLess(decl, replay)
        self.assertEqual(self.enter.count('volatile uint32_t *gctl'), 1)


class RedlineTests(unittest.TestCase):
    def setUp(self):
        self.source = OTG_SOURCE.read_text(encoding='utf-8')
        self.enter = unique_body(self.source, 'static OtgRole enterHostMode()')

    def test_r1_no_usbcmd_write_while_cnr_and_no_hard_kill_gates(self):
        for forbidden in ('-40', '-41', 'failStartedHost', 'teardownFailedHost',
                          'raiseHostControllerPower'):
            self.assertNotIn(forbidden, self.source, forbidden)
        self.assertEqual(self.enter.count('hostStartFailed('), 4)
        # kRoleBlocked remains only for the pre-existing busy-host rollback.
        self.assertEqual(self.source.count('kRoleBlocked'), 5)
        tail = self.enter[self.enter.index('// R1: CNR timeout is diagnostic-only'):
                          self.enter.index('return kRoleHost;')]
        self.assertIn('(gXhciUsbstsBefore & (1u << 11))', tail)
        self.assertIn('CNR timeout (diagnostic only)', tail)
        self.assertNotIn('hostStartFailed', tail)
        self.assertNotIn('return kRoleBlocked', tail)
        # The only USBCMD write is in the CNR==0 branch.
        self.assertEqual(tail.count('op[0] ='), 1)
        self.assertIn('} else if (!(gXhciUsbcmdBefore & 1u) && op[0x18 / 4] != 0u &&', tail)
        self.assertLess(tail.index('(gXhciUsbstsBefore & (1u << 11))'), tail.index('op[0] ='))
        self.assertNotIn('op[1] =', tail, 'USBSTS is read-only')
        for prop in ('Tb710fuOtgXhciUsbstsBefore', 'Tb710fuOtgXhciUsbstsAfter',
                     'Tb710fuOtgXhciCnrForceStart', 'Tb710fuOtgColdBootCnrDiag',
                     'Tb710fuOtgColdBootCnrStep', 'Tb710fuOtgColdBootClocksBefore',
                     'Tb710fuOtgColdBootPhyBefore', 'Tb710fuOtgColdBootEusb2Step'):
            self.assertIn('setProperty("%s"' % prop, self.source, prop)

    def test_r2_publish_state_preserves_role_and_stage(self):
        publish = unique_body(self.source, 'void publishState(int mode, int role, int stage, uint32_t ucsiStatus,')
        self.assertIn('setProperty("Tb710fuOtgRole", role == kRoleHost ? "host" :', publish)
        self.assertIn('setProperty("Tb710fuOtgStage", static_cast<uint64_t>(stage), 32);', publish)
        self.assertIn('setProperty("Tb710fuOtgColdBootCnrDiag"', publish)
        self.assertIn('setProperty("Tb710fuOtgColdBootCnrStep"', publish)
        self.assertIn('setProperty("Tb710fuOtgColdBootClocksBefore"', publish)
        self.assertIn('setProperty("Tb710fuOtgColdBootPhyBefore"', publish)
        self.assertIn('setProperty("Tb710fuOtgColdBootEusb2Step"', publish)

    def test_r3_hcrst_replay_and_readback(self):
        self.assertIn('constexpr uint32_t kHcrst = 1u << 21; // USBCMD.HCRST', self.enter)
        self.assertIn('R3: AppleUSBXHCI\'s HCRST clears GCTL.DISABLE_CLK_GATING(bit0)', self.enter)
        replay = self.enter[self.enter.index('// R3: AppleUSBXHCI'):]
        self.assertIn('if (!gctlOk) *gctl = *gctl | 1u;', replay)
        self.assertIn('if (!guctl1Ok) gbl.va[0x11c / 4] = gbl.va[0x11c / 4] & ~(1u << 26);', replay)
        self.assertIn('gctlOk = (*gctl & 1u) != 0u;', replay)
        self.assertIn('guctl1Ok = (gbl.va[0x11c / 4] & (1u << 26)) == 0u;', replay)
        self.assertLess(replay.index('hcrstSeen'), replay.index('gOtgStage = 20;') if
                        'gOtgStage = 20;' in replay else len(replay))

    def test_platform_power_tree_and_vtable_unchanged(self):
        fn = unique_body(self.source, 'static inline bool platformPowerTree()')
        self.assertIn('return armdt_platform_pm_tree != 0u;', fn)
        build = unique_body(self.source, 'static void tb710fu_xhci_regWrite32(void *, uint64_t base, uint32_t offset, uint32_t value)')
        self.assertIn('if (!platformPowerTree()) {', build)
        self.assertIn('} else if (pageOff == 0x420u && !platformPowerTree()) {', build)
        self.assertIn('value &= ~0x000101e0u;', build)
        self.assertIn('value &= ~0x0001ffffu;', build)
        self.assertIn('value &= ~(1u << 3);', build)
        abi = OTG_ABI.read_text(encoding='utf-8')
        self.assertIn('constexpr uint32_t kXhciSlotCount = 427u;', abi)
        table = block_after(abi, 'kXhciSlotDiversity[kXhciSlotCount]')
        self.assertEqual(len(re.findall(r'0x[0-9a-f]{4}u', table)), 427)
        vtable = unique_body(self.source, 'static bool buildXhciVtable(const OSMetaClass *appleXhciMeta)')
        self.assertEqual(re.findall(r'installOverride\((kSlot\w+),', vtable),
                         ['kSlotGetMetaClass', 'kSlotDefaultPowerState', 'kSlotRegRead64',
                          'kSlotRegWrite32', 'kSlotRegWrite64'])
        otg_build = OTG_BUILD.read_text(encoding='utf-8')
        self.assertIn('unsigned powerTree = 1;', otg_build)
        self.assertIn("'-Wall', '-Wextra', '-Werror'", otg_build)


class BootArgsRedlineTests(unittest.TestCase):
    def setUp(self):
        self.pack = load_module('pack_image_redline', PACK_IMAGE)

    def release_args(self):
        text = RELEASE_TOML.read_text(encoding='utf-8')
        match = re.search(r'^args = "([^"]*)"$', text, re.M)
        self.assertIsNotNone(match)
        return match.group(1)

    def test_release_boot_args_budget_and_required_flags(self):
        args = self.release_args()
        tokens = args.split()
        self.assertLess(len(args.encode('utf-8')), 1020)
        self.assertIn('tb710fu-cam=0', tokens)
        self.assertIn('platform-sleep=0', tokens)
        self.assertFalse([t for t in tokens if t.startswith('data-reset=')])
        self.assertEqual(self.pack.validate_boot_args(args), len(args.encode('utf-8')))
        self.assertEqual(self.pack.BOOT_ARGS_LIMIT, 1020)
        self.assertEqual(self.pack.REQUIRED_ARG, 'tb710fu-cam=0')

    def test_board_boot_args_budget_and_no_data_reset(self):
        args = tb710fu_bootargs.load_boot_args()
        self.assertLess(len(args.encode('utf-8')), 1020)
        self.assertNotIn('data-reset=1', args.split())
        self.assertNotIn('data-reset=2', args.split())
        self.assertEqual(self.pack.validate_boot_args(args, allow_cam=True), len(args.encode('utf-8')))

    def test_packer_still_rejects_data_reset(self):
        args = self.release_args()
        for bad in ('data-reset=1', 'data-reset=2'):
            with self.subTest(bad=bad), self.assertRaises(self.pack.ImageError):
                self.pack.validate_boot_args(args + ' ' + bad)
        with self.assertRaises(self.pack.ImageError):
            self.pack.validate_boot_args(args + ' padding=' + 'x' * 1020)


if __name__ == '__main__':
    unittest.main()
