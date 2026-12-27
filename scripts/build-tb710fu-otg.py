#!/usr/bin/env python3
"""Build the TB710FU USB OTG / Host archive (runtime AppleUSBXHCI subclass + DWC3 role manager)."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEVICE = Path(os.environ['UNIXNU_DEVICE']).resolve() if os.environ.get('UNIXNU_DEVICE') else ROOT
PACKAGE = DEVICE / 'package/Tb710fuOtg'
OUT = ROOT / 'build/tb710fu-otg'

RECORD_CPP = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json'
CPP_SOURCES = [PACKAGE / 'Tb710fuOtg.cpp']
TARGET = 'arm64e-apple-ios27.0'

# Upstream UniXNU/ArmDTPlatform PR #4 (8491e9868a): give USB host devices their
# hardware power parent so AppleUSB20HubPort / AppleUSB30HubPort stay powered on
# when downstream devices attach behind a hub/dock.
ARM_DT_POWER_TREE_HEADER = '''// SPDX-License-Identifier: BSD-2-Clause-Patent
// The power parent of a device. IOPlatformExpert::PMRegisterDevice makes every device a child of the root domain and leaves anything
// better to the platform. USB needs better: AppleUSBHostPort holds itself on while it is empty and gives that request up once a device
// exists, because the device, its power child, then asks for power. With all of them side by side below the root domain the request
// never reaches the port. It went to sleep right after the first descriptor and every later transfer to the device failed.
#ifndef ARMDT_POWER_TREE_H
#define ARMDT_POWER_TREE_H

// Makes the device a power child of its nearest provider that takes part in power management, when it belongs to an xHCI controller.
// Returns false when the caller has to use the root domain: every other device, and one with no such provider.
template <class Service>
bool
armdt_attach_power_child (Service *nub, Service *device)
{
  bool usbHost = device->metaCast ("AppleUSBXHCI") != nullptr;
  for (Service *s = nub; s != nullptr && !usbHost; s = s->getProvider ()) {
    usbHost = s->metaCast ("AppleUSBXHCI") != nullptr;
  }
  if (!usbHost) {
    return false;
  }
  for (Service *s = nub; s != nullptr; s = s->getProvider ()) {
    if (s->addPowerChild (device) == 0) {           // fails for a service that is not power managed
      return true;
    }
  }
  return false;
}
#endif
'''


def transform_armdt(text):
    if 'armdt_platform_pm_tree' in text:
        return text
    patches = (
        ('#include <pexpert/pexpert.h>\n',
         '#include <pexpert/pexpert.h>\n#include "ArmDTPowerTree.h"\n'),
        ('volatile uint32_t armdt_platform_device_count = 0;\n}',
         'volatile uint32_t armdt_platform_device_count = 0;\n'
         '// 1 when USB host devices get the power parent the hardware gives them. Drivers may read it instead of holding their devices on.\n'
         'volatile uint32_t armdt_platform_pm_tree = 0;\n}'),
        ('  void setGMTTimeOfDay (long secs) override;\nprivate:',
         '  void setGMTTimeOfDay (long secs) override;\n'
         '  void PMRegisterDevice (IOService *nub, IOService *device) override;\nprivate:'),
        ('void\nArmDTPlatform::setGMTTimeOfDay (long secs)\n{\n'
         '  void (*set) (uint64_t) = __atomic_load_n (&gClockSet, __ATOMIC_ACQUIRE);\n'
         '  if (set != nullptr && secs > 0) {\n'
         '    set ((uint64_t) secs);\n'
         '  }\n'
         '}\n',
         'void\nArmDTPlatform::setGMTTimeOfDay (long secs)\n{\n'
         '  void (*set) (uint64_t) = __atomic_load_n (&gClockSet, __ATOMIC_ACQUIRE);\n'
         '  if (set != nullptr && secs > 0) {\n'
         '    set ((uint64_t) secs);\n'
         '  }\n'
         '}\n\n'
         '// platform-pm-tree=0 puts every device back below the root domain.\n'
         'void\n'
         'ArmDTPlatform::PMRegisterDevice (IOService *nub, IOService *device)\n'
         '{\n'
         '  if (armdt_platform_pm_tree != 0 && device != nullptr && armdt_attach_power_child (nub, device)) {\n'
         '    return;\n'
         '  }\n'
         '  IODTPlatformExpert::PMRegisterDevice (nub, device);\n'
         '}\n'),
        ('  unsigned platformStage = 0;\n'
         '  PE_parse_boot_argn ("platform-stage", &platformStage, sizeof (platformStage));',
         '  unsigned powerTree = 1;\n'
         '  PE_parse_boot_argn ("platform-pm-tree", &powerTree, sizeof (powerTree));\n'
         '  armdt_platform_pm_tree = powerTree != 0;\n'
         '  unsigned platformStage = 0;\n'
         '  PE_parse_boot_argn ("platform-stage", &platformStage, sizeof (platformStage));'),
    )
    for before, after in patches:
        if text.count(before) != 1:
            raise SystemExit('ArmDTPlatform.cpp patch anchor changed: ' + before.splitlines()[0])
        text = text.replace(before, after, 1)
    return text


def rebuild_armdt_platform(tree, framework, record, target):
    src = tree / 'drivers/ArmDTPlatform/ArmDTPlatform.cpp'
    if not src.is_file():
        src = framework / 'drivers/ArmDTPlatform/ArmDTPlatform.cpp'
    if not src.is_file():
        raise SystemExit(f'Missing pinned ArmDTPlatform source: {src}')

    out = tree / 'build/armdt-platform'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'ArmDTPowerTree.h').write_text(ARM_DT_POWER_TREE_HEADER)
    gen_src = out / 'ArmDTPlatform.cpp'
    gen_src.write_text(transform_armdt(src.read_text()))

    obj = out / 'ArmDTPlatform.o'
    archive = out / 'libArmDTPlatform.a'
    old_sha = sha(archive) if archive.is_file() else None

    arguments = record['arguments']
    cmd = []
    i = 0
    while i < len(arguments):
        v = arguments[i]
        if v == record['file']:
            cmd.append(str(gen_src))
        elif v == '-o':
            cmd.extend(['-o', str(obj)])
            i += 1
        elif v == '-Xclang' and i + 1 < len(arguments) and arguments[i + 1].startswith('-W'):
            i += 1
        elif not v.startswith('-W'):
            cmd.append(v)
        i += 1

    cmd.extend([
        '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
        '-Wno-c99-designator', '-Wno-reorder-init-list',
        '-Wno-deprecated-enum-enum-conversion', '-Wno-unnecessary-virtual-specifier',
        '-Wno-overriding-option', '-I', str(tree / '.cache/xnu-work/osfmk'), '-I', str(out),
    ])
    cmd = [f'--target={target.TRIPLE}' if v.startswith('--target=') else v for v in cmd]
    (out / 'compile-command.json').write_text(json.dumps(cmd, indent=2) + '\n')

    res = subprocess.run(cmd, cwd=record['directory'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out / 'compile.log').write_text(res.stdout)
    if res.returncode:
        raise SystemExit('ArmDTPlatform.cpp:\n' + res.stdout[-3500:])

    target.check_object(obj.read_bytes(), 'ArmDTPlatform')
    archive.unlink(missing_ok=True)
    subprocess.run(['xcrun', 'ar', 'rcs', str(archive), str(obj)], check=True)
    subprocess.run(['xcrun', 'ranlib', str(archive)], check=True)

    new_sha = sha(archive)
    if old_sha != new_sha:
        records = tree / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837'
        for name in ('kernel.development.bcm2837', 'mach.development.bcm2837.unstripped.noctf'):
            p = records / name
            if p.is_file():
                p.unlink()
    print(f'ArmDTPlatform (USB power parent tree PR #4): -Werror build passed ({new_sha[:12]})')
    return new_sha


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def helper(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def defer_constructor(obj, late, init):
    data = bytearray(obj.read_bytes())
    if struct.unpack_from('<I', data)[0] != 0xfeedfacf:
        raise SystemExit(f'{obj}: not a 64-bit Mach-O object')
    count = struct.unpack_from('<I', data, 16)[0]
    symtab, renamed, offset = None, 0, 32
    for _ in range(count):
        command, size = struct.unpack_from('<II', data, offset)
        if command == 0x19:
            sections = struct.unpack_from('<I', data, offset + 64)[0]
            for index in range(sections):
                section = offset + 72 + index * 80
                if data[section:section + 16].rstrip(b'\0') == b'__mod_init_func':
                    data[section:section + 16] = b'__mod_deferred\0\0'
                    flags = struct.unpack_from('<I', data, section + 64)[0]
                    struct.pack_into('<I', data, section + 64, flags & ~0xff)
                    renamed += 1
        elif command == 0x2:
            symtab = struct.unpack_from('<IIII', data, offset + 8)
        offset += size
    if not renamed:
        raise SystemExit(f'{obj}: expected eager metaclass constructor section missing')
    if symtab is None:
        raise SystemExit(f'{obj}: no symbol table')
    symoff, nsyms, stroff, _ = symtab
    external = 0
    for index in range(nsyms):
        entry = symoff + index * 16
        string, n_type = struct.unpack_from('<IB', data, entry)
        name = bytes(data[stroff + string:]).split(b'\0', 1)[0]
        if name == init.encode():
            struct.pack_into('<B', data, entry + 4, n_type | 0x01)
            external += 1
    if not external:
        raise SystemExit(f'{obj}: expected deferred constructor {init} missing from symbols')
    late.write_bytes(bytes(data))


def invalidate_link(digest, armdt_digest):
    records = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837'
    target = records / 'mach.development.bcm2837.unstripped.noctf'
    stamp = records / '.tb710fu-otg-link-input.json'
    text = json.dumps({'archive_sha256': digest, 'armdt_sha256': armdt_digest}, indent=2) + '\n'
    previous = stamp.read_text() if stamp.is_file() else ''
    if previous == text:
        return False
    target.unlink(missing_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=records, prefix=stamp.name + '.', delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(text)
    os.replace(temporary, stamp)
    return True


def main():
    device = Path(os.environ['UNIXNU_DEVICE']).resolve()
    tree = Path.cwd().resolve()
    catalog = tree / 'components.toml'
    if not catalog.is_symlink():
        raise SystemExit('Expected the fixed framework catalog link in the resolved tree')
    framework = catalog.resolve().parent
    lock = json.loads((device / 'upstream.lock.json').read_text())
    revision = subprocess.check_output(['git', '-C', str(framework), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != lock['unixnu']['commit']:
        raise SystemExit('Framework revision differs from upstream.lock.json')

    if not RECORD_CPP.is_file():
        raise SystemExit(f'{RECORD_CPP} missing; build the minimal XNU kernel first')
    cpp_record = json.loads(RECORD_CPP.read_text().strip().rstrip(','))

    adapter = helper('tb710fu_ufs_adapter', device / 'scripts/build-tb710fu-ufs-adapter.py')
    target = helper('tb710fu_source_target', framework / 'scripts/kernel_target.py')

    # Rebuild libArmDTPlatform.a in-place with upstream ArmDTPlatform PR #4 (USB power parent tree).
    armdt_digest = rebuild_armdt_platform(tree, framework, cpp_record, target)

    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / 'libTb710fuOtg.a'
    archive.unlink(missing_ok=True)
    objects = []
    includes = [PACKAGE, tree / '.cache/xnu-work/osfmk', tree / '.cache/xnu-work/libkern']

    for source in CPP_SOURCES:
        output = OUT / (source.stem + '.o')
        command = adapter.compile_command(cpp_record, source, output, includes, [])
        command = ['--target=' + TARGET if value.startswith('--target=') else value for value in command]
        result = subprocess.run(command, cwd=cpp_record['directory'], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (OUT / (source.stem + '.log')).write_text(result.stdout)
        if result.returncode:
            raise SystemExit(f'{source.name}:\n{result.stdout[-6000:]}')
        target.check_object(output.read_bytes(), source.name)
        late = output.with_suffix('.late.o')
        defer_constructor(output, late, '__GLOBAL__sub_I_' + source.name)
        target.check_object(late.read_bytes(), source.name + ' deferred')
        objects.append(late)

    subprocess.run(['xcrun', 'ar', 'rcs', str(archive), *map(str, objects)], check=True)
    digest = sha(archive)
    if invalidate_link(digest, armdt_digest):
        print('TB710FU OTG archive changed: invalidated the XNU link target')
    print(f'TB710FU OTG archive passed: {archive} ({digest[:12]})')


if __name__ == '__main__':
    sys.exit(main())
