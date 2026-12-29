"""Host regression gate for the TB710FU Slot B cold-boot xHCI power fix.

Static checks over package/Tb710fuOtg/Tb710fuOtg.cpp, Tb710fuOtgAbi.h, the OTG build
script, the release boot-args and the packing guard. They pin the patch contract and
its redlines (R1 power-tree/vtable/regWrite32 untouched, R2 boot-args budget, R3/R4
source-only changes verified outside this file):

  * Tb710fuUsbHostNub registers 4 IOPM power states; state 3 is On (kIOPMPowerOn
    capability, kIOPMPowerOn input requirement) and the nub requests state 3.
  * enterHostMode confirms gHostCtrl->getPowerState()==3 before Stage 20, sets the
    power state explicitly and checks the setPowerState() return value.
  * Candidate B fallback writes USBCMD.RS|INTE only when RS is clear after power-on,
    waits for USBSTS.CNR (bit 11) to clear and fails with stage -41 if still stopped.
  * Fast boot (powerState==3, USBCMD.RS already set) never enters the fallback write.
  * platformPowerTree() default=1, regWrite32()'s !platformPowerTree() branches and
    the 427-slot vtable overrides keep their semantics.
  * boot-args stay under 1020 bytes, keep tb710fu-cam=0 and platform-sleep=0, and
    never carry data-reset=1/2.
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
OTG_BUILD = ROOT / 'scripts/build-tb710fu-otg.py'
PACK_IMAGE = ROOT / 'tools/tb520fu/pack_image.py'
RELEASE_TOML = ROOT / 'release/release01/unixnu.toml'
BOOT_ARGS_TOML = ROOT / 'board.toml'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def otg_source():
    return OTG_SOURCE.read_text(encoding='utf-8')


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


def function_body(text, marker):
    start = text.find(marker)
    if start < 0:
        raise AssertionError('missing marker: ' + marker)
    if text.find(marker, start + 1) >= 0:
        raise AssertionError('marker is not unique: ' + marker)
    brace = text.index('{', start + len(marker))
    end = match_brace(text, brace)
    return text[brace + 1:end]


def block_after(text, marker):
    """Body of the first {...} block following marker."""
    start = text.index(marker)
    brace = text.index('{', start + len(marker))
    end = match_brace(text, brace)
    return text[brace + 1:end]


class NubPowerStateTableTests(unittest.TestCase):
    def setUp(self):
        self.body = function_body(otg_source(), 'static void attachNubPower(Tb710fuUsbHostNub *nub)')

    def test_registers_four_states_with_state3_on(self):
        self.assertIn('static IOPMPowerState kStates[4] = {', self.body)
        table = block_after(self.body, 'static IOPMPowerState kStates[4] =')
        rows = [row.strip() for row in table.splitlines() if row.strip().startswith('{')]
        self.assertEqual(len(rows), 4, 'expected exactly 4 IOPM power states')
        parsed = []
        for row in rows:
            row = row.rstrip(',').strip()
            self.assertTrue(row.startswith('{') and row.endswith('}'), row)
            fields = [field.strip() for field in row[1:-1].split(',')]
            self.assertEqual(len(fields), 12, row)
            self.assertEqual(fields[0], '1', 'IOPMPowerState version must be 1')
            parsed.append(fields)
        # State 0 is the off state and must carry no capabilities.
        self.assertEqual(parsed[0][1:], ['0'] * 11)
        # Every powered state is device-usable and requires the parent to be On.
        for index in (1, 2):
            self.assertEqual(parsed[index][1], 'kIOPMDeviceUsable', index)
        for index in (1, 2, 3):
            self.assertEqual(parsed[index][2], 'kIOPMPowerOn', index)
            self.assertEqual(parsed[index][3], 'kIOPMPowerOn', index)
        # State 3 (MaxPowerState=3) must advertise both usable and On capabilities.
        caps = [part.strip() for part in parsed[3][1].split('|')]
        self.assertEqual(set(caps), {'kIOPMDeviceUsable', 'kIOPMPowerOn'})

    def test_driver_requests_state_three_and_keeps_pm_tree(self):
        self.assertIn('nub->PMinit();', self.body)
        self.assertIn('platform->joinPMtree(nub);', self.body)
        self.assertIn('nub->registerPowerDriver(nub, kStates, 4)', self.body)
        self.assertIn('(void)nub->changePowerStateTo(3);', self.body)
        self.assertIn('(void)nub->changePowerStateToPriv(3);', self.body)
        for old in ('kStates[2]', 'registerPowerDriver(nub, kStates, 2)',
                    'changePowerStateTo(1)', 'changePowerStateToPriv(1)'):
            self.assertNotIn(old, self.body)


class HostPowerConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.source = otg_source()
        self.raise_body = function_body(self.source, 'static bool raiseHostControllerPower()')
        self.enter_body = function_body(self.source, 'static OtgRole enterHostMode()')

    def test_raise_host_controller_power_checks_set_power_state_result(self):
        body = self.raise_body
        self.assertIn('gHostCtrl->makeUsable();', body)
        self.assertIn('(void)gHostCtrl->changePowerStateTo(3);', body)
        self.assertIn('(void)gHostCtrl->changePowerStateToPriv(3);', body)
        self.assertIn('for (unsigned w = 0; w < 50u && gHostCtrl->getPowerState() < 3ul; ++w) IOSleep(10);', body)
        self.assertIn('rc = gHostCtrl->setPowerState(3, gHostCtrl);', body)
        self.assertIn('(void)gHostCtrl->powerStateWillChangeTo(kIOPMPowerOn, 3, gHostCtrl);', body)
        self.assertIn('(void)gHostCtrl->powerStateDidChangeTo(kIOPMPowerOn, 3, gHostCtrl);', body)
        self.assertNotIn('(void)gHostCtrl->setPowerState(', body, 'setPowerState() return value must be checked')
        self.assertIn('gXhciPowerSetRc = static_cast<int>(rc);', body)
        self.assertIn('gXhciCurrentPowerState = static_cast<uint32_t>(gHostCtrl->getPowerState());', body)
        self.assertIn('return gXhciCurrentPowerState == 3u;', body)
        self.assertIn('IOSleep(20);', body)

    def test_stage_20_requires_get_power_state_three(self):
        body = self.enter_body
        self.assertIn('powerOk = raiseHostControllerPower();', body)
        self.assertIn('if (!powerOk) {', body)
        self.assertIn('return hostStartFailed(-40, true, true);', body)
        self.assertIn('if (started && powerOk) {', body)
        raise_at = body.index('powerOk = raiseHostControllerPower();')
        fail_at = body.index('return hostStartFailed(-40, true, true);')
        stage_at = body.index('gOtgStage = 20;')
        self.assertLess(raise_at, fail_at)
        self.assertLess(fail_at, stage_at, 'power confirmation must complete before Stage 20')
        # Old ignored-return forced power-up inside Stage 20 must be gone.
        self.assertNotIn('(void)gHostCtrl->setPowerState(3, gHostCtrl);', self.source)

    def test_diagnostics_properties_are_published(self):
        for prop in ('Tb710fuOtgXhciCurrentPowerState', 'Tb710fuOtgXhciPowerSetRc',
                     'Tb710fuOtgXhciPowerCapFlags', 'Tb710fuOtgUsbcmdAttempted',
                     'Tb710fuOtgXhciForceStart', 'Tb710fuOtgXhciUsbcmdBefore',
                     'Tb710fuOtgXhciUsbstsBefore', 'Tb710fuOtgXhciUsbcmdAfter',
                     'Tb710fuOtgXhciUsbstsAfter'):
            self.assertIn('setProperty("%s"' % prop, self.source, prop)
        for existing in ('Tb710fuOtgXhciUsbcmd"', 'Tb710fuOtgXhciUsbsts"'):
            self.assertIn('setProperty("%s' % existing, self.source)


class ForceStartFallbackTests(unittest.TestCase):
    def setUp(self):
        enter = function_body(otg_source(), 'static OtgRole enterHostMode()')
        self.region = enter[enter.index('Slot B candidate B'):enter.index('pinUsbPortsOn();')]

    def test_fallback_waits_for_cnr_and_writes_rs_inte_only_when_stopped(self):
        region = self.region
        self.assertIn('gHostCtrl->getPowerState() == 3ul', region)
        self.assertIn('if (!(gXhciUsbcmdBefore & 1u)) {', region)
        self.assertIn('for (unsigned i = 0; i < 200u && (op[1] & (1u << 11)); ++i) IOSleep(1);', region)
        self.assertIn('if (!(op[0] & 1u)) {', region)
        self.assertIn('gXhciUsbcmdAttempted = op[0] | (1u << 0) | (1u << 2);', region)
        self.assertIn('op[0] = gXhciUsbcmdAttempted;', region)
        self.assertIn('barrier();', region)
        self.assertIn('for (unsigned i = 0; i < 200u && ((op[1] & (1u << 11)) || !(op[0] & 1u)); ++i) IOSleep(1);',
                      region)
        self.assertIn('gXhciUsbcmdAfter = op[0];', region)
        self.assertIn('gXhciUsbstsAfter = op[1];', region)
        self.assertIn('if (!(op[0] & 1u) || (op[1] & (1u << 11))) {', region)
        self.assertIn('return hostStartFailed(-41, true, true);', region)

    def test_fastboot_healthy_path_does_not_write_usbcmd(self):
        region = self.region
        # The fallback write lives only inside the RS==0 branch.
        outer = block_after(region, 'if (!(gXhciUsbcmdBefore & 1u))')
        self.assertIn('op[0] = gXhciUsbcmdAttempted;', outer)
        self.assertEqual(region.count('op[0] ='), 1, 'only the gated op[0] write is allowed')
        self.assertEqual(region.count('op[0] = gXhciUsbcmdAttempted;'), 1)
        self.assertNotIn('op[1] =', region, 'USBSTS is read-only for this fallback')
        self.assertEqual(region.count('barrier();'), 1, 'only the gated RS write is followed by a barrier')
        # The only failure return is inside the RS==0 branch as well.
        self.assertEqual(outer.count('return hostStartFailed(-41, true, true);'), 1)
        self.assertEqual(region.count('hostStartFailed(-41'), 1)
        # RS already set: else branch only copies the read-back diagnostics.
        tail = region[region.index('} else {'):]
        else_open = tail.index('{')
        else_body = tail[else_open + 1:match_brace(tail, else_open)]
        self.assertNotIn('op[0] =', else_body)
        self.assertNotIn('barrier()', else_body)
        self.assertIn('gXhciUsbcmdAfter = gXhciUsbcmdBefore;', else_body)
        self.assertIn('gXhciUsbstsAfter = gXhciUsbstsBefore;', else_body)

    def test_fallback_never_runs_before_power_state_three(self):
        enter = function_body(otg_source(), 'static OtgRole enterHostMode()')
        self.assertIn('if (started && powerOk) {', enter)
        self.assertLess(enter.index('if (started && powerOk) {'), enter.index('Slot B candidate B'))


class PlatformPowerTreeRedlineTests(unittest.TestCase):
    def setUp(self):
        self.source = otg_source()

    def test_platform_power_tree_default_is_still_one(self):
        fn = function_body(self.source, 'static inline bool platformPowerTree()')
        self.assertIn('return armdt_platform_pm_tree != 0u;', fn)
        build = OTG_BUILD.read_text(encoding='utf-8')
        self.assertIn('unsigned powerTree = 1;', build)
        self.assertIn('PE_parse_boot_argn ("platform-pm-tree", &powerTree, sizeof (powerTree));', build)
        self.assertIn('armdt_platform_pm_tree = powerTree != 0;', build)
        self.assertIn("'-Wall', '-Wextra', '-Werror'", build)
        self.assertIn('armdt_attach_power_child (nub, device)', build)

    def test_regwrite32_non_power_tree_branches_are_intact(self):
        body = function_body(self.source, 'static void tb710fu_xhci_regWrite32(void *, uint64_t base, uint32_t offset, uint32_t value)')
        self.assertIn('if (!platformPowerTree()) {', body)
        self.assertIn('} else if (pageOff == 0x420u && !platformPowerTree()) {', body)
        self.assertIn('value &= ~0x000101e0u;', body)
        self.assertIn('value &= ~0x0001ffffu;', body)
        self.assertIn('value &= ~(1u << 3);', body)
        self.assertIn('__atomic_store_n(&gXhciLastDbAbs, mach_absolute_time(), __ATOMIC_RELEASE);', body)
        self.assertIn('*at = value;', body)

    def test_pin_usb_ports_skips_when_power_tree_is_on(self):
        body = function_body(self.source, 'static void pinUsbPortsOn()')
        self.assertIn('if (!gHostCtrl || gHostCtrl->isInactive() || platformPowerTree()) return;', body)
        self.assertIn('walkHostTreePower(gHostCtrl, 0);', body)

    def test_vtable_clone_keeps_427_slots_and_same_five_overrides(self):
        abi = OTG_ABI.read_text(encoding='utf-8')
        self.assertIn('constexpr uint32_t kXhciSlotCount = 427u;', abi)
        self.assertIn('constexpr uint32_t kSlotGetMetaClass = 7u;', abi)
        self.assertIn('constexpr uint32_t kSlotDefaultPowerState = 292u;', abi)
        self.assertIn('constexpr uint32_t kSlotRegRead64 = 419u;', abi)
        self.assertIn('constexpr uint32_t kSlotRegWrite32 = 420u;', abi)
        self.assertIn('constexpr uint32_t kSlotRegWrite64 = 421u;', abi)
        table = block_after(abi, 'kXhciSlotDiversity[kXhciSlotCount]')
        values = re.findall(r'0x[0-9a-f]{4}u', table)
        self.assertEqual(len(values), 427)
        build = function_body(self.source, 'static bool buildXhciVtable(const OSMetaClass *appleXhciMeta)')
        self.assertIn('for (uint32_t i = 0; i < kXhciSlotCount; ++i) {', build)
        overrides = re.findall(r'installOverride\((kSlot\w+),', build)
        self.assertEqual(overrides, ['kSlotGetMetaClass', 'kSlotDefaultPowerState', 'kSlotRegRead64',
                                     'kSlotRegWrite32', 'kSlotRegWrite64'])
        self.assertEqual(build.count('installOverride('), 5)
        self.assertIn('5 overrides installed', build)
        self.assertIn('static void *gXhciVtable[tb710fu_otg_abi::kXhciSlotCount]', self.source)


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
