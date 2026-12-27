#!/usr/bin/env python3
"""Run the pinned XnuPrelink with TB710FU FairPlayIOKit + AppleCredentialManager roots.

Origin-Commit: breezeczz/UniXNU-caihong@53670d21 (scripts/prelink_pad_kernel.py)
Upstream-Ref: UniXNU/UniXNU@main (profiles/os/macos-27.3-26C5035r/profile.toml)
"""
from pathlib import Path
import runpy
import sys
import types

EXTRA_ROOTS = (
    "com.apple.driver.AppleCredentialManager",
    "com.apple.driver.FairPlayIOKit",
    "com.apple.driver.AppleHIDALSService",
    "com.apple.driver.AppleUSBAudio",
    "com.apple.iokit.IOAudioFamily",
    "!com.apple.driver.AppleOnboardSerial",
    "!com.apple.driver.AppleSMC",
    "!com.apple.driver.AppleSEPManager",
    "!com.apple.driver.IOSlaveProcessor",
)

# Optional USB dock peripheral class drivers: added only when present with complete
# transitive dependencies in the pinned macOS kernelcache _PrelinkInfoDictionary.
OPTIONAL_USB_ROOTS = (
    "com.apple.driver.AppleUSBCardReader",
    "com.apple.driver.usb.AppleUSBHostBillboardDevice",
    "com.apple.driver.usb.cdc.ncm",
    "com.apple.driver.usb.cdc.ecm",
    "com.apple.driver.usb.ethernet.asix",
    "com.apple.driver.usb.realtek8153patcher",
)

tree = Path(__file__).resolve().parents[1]
kit = tree / "kits/XnuPrelink"
sys.path.insert(0, str(kit))

path = kit / "fileset_segmented.py"
source = path.read_text()

rebind_anchor = "        if native is None:\n            native = self.pairs.get(target)\n"
fairplay_interior = '''        if native is None:
            native = self.pairs.get(target)
        if native is None and self.owner(site) == 'com.apple.driver.FairPlayIOKit':
            # FairPlayIOKit's __DATA_CONST table holds two interior +4 pointers
            # into 8-byte vm_map_t globals (_ipc_kernel_map and _kernel_map).
            # Verify the base symbol name in both original and native kernels.
            base_native = self.pairs.get(target - 4)
            if base_native is not None:
                if not hasattr(self, '_tb_orig_syms'):
                    self._tb_orig_syms = self.old.symbols()
                    self._tb_native_syms = self.native.symbols()
                orig_names = set(self._tb_orig_syms.get(target - 4, ()))
                native_names = set(self._tb_native_syms.get(base_native, ()))
                if (orig_names & native_names) & {'_ipc_kernel_map', '_kernel_map'}:
                    native = base_native + 4
                    self.report['fairplay_interior_pointer_pairs'] = (
                        self.report.get('fairplay_interior_pointer_pairs', 0) + 1
                    )
'''

if source.count(rebind_anchor) != 1:
    raise SystemExit("Review the changed upstream XnuPrelink rebind anchor")

module = types.ModuleType("fileset_segmented")
module.__file__ = str(path)
sys.modules[module.__name__] = module
patched = source.replace(rebind_anchor, fairplay_interior, 1)
exec(compile(patched, str(path), "exec"), module.__dict__)

# Wrap dependency_closure so OPTIONAL_USB_ROOTS are included when present in the
# kernelcache without breaking prelink if a bundle identifier is absent in mac17j.
import fileset_emit as _fileset_emit

_orig_dependency_closure = _fileset_emit.dependency_closure


def _tb710fu_dependency_closure(cache, roots):
    if not roots:
        return _orig_dependency_closure(cache, roots)
    _, metadata = _fileset_emit.prelink_info(cache)
    entries = {e["CFBundleIdentifier"]: e for e in metadata["_PrelinkInfoDictionary"]}
    excluded = {r[1:] for r in roots if r.startswith("!")}
    merged = list(roots)
    for cand in OPTIONAL_USB_ROOTS:
        if cand in merged or cand in excluded:
            continue
        if cand not in entries:
            print(f"tb710fu optional prelink root absent, skipping: {cand}", flush=True)
            continue
        # Verify transitive dependency availability in entries
        seen, stack, ok = set(), [cand], True
        while stack:
            cur = stack.pop()
            if cur in seen or cur in excluded:
                continue
            if cur not in entries:
                ok = False
                break
            seen.add(cur)
            stack.extend(entries[cur].get("OSBundleLibraries") or {})
        if ok:
            merged.append(cand)
            print(f"tb710fu optional prelink root included: {cand}", flush=True)
        else:
            print(f"tb710fu optional prelink root missing dep, skipping: {cand}", flush=True)
    return _orig_dependency_closure(cache, merged)


_fileset_emit.dependency_closure = _tb710fu_dependency_closure

# Inject upstream macOS 27.3 FairPlayIOKit + AppleCredentialManager roots
# (with AppleSEPManager / IOSlaveProcessor excluded) if not already present.
existing_roots = set()
argv = list(sys.argv)
for i in range(1, len(argv) - 1):
    if argv[i] == "--root":
        existing_roots.add(argv[i + 1])

insert_args = []
for root in EXTRA_ROOTS:
    if root not in existing_roots:
        insert_args.extend(["--root", root])

if insert_args:
    # Insert right before --output if present, otherwise append.
    if "--output" in argv:
        idx = argv.index("--output")
        argv[idx:idx] = insert_args
    else:
        argv.extend(insert_args)
    sys.argv = argv

runpy.run_path(str(kit / "emit_prelink.py"), run_name="__main__")
