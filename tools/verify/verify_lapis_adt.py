#!/usr/bin/env python3
"""Offline TB520FU early-boot ADT candidate. Does not sign, package or deploy."""
import argparse
import hashlib
import json
import struct
import sys
import tarfile
from pathlib import Path

from verify_adt import inspect_adt, node_name, parse_adt

DUMP_SHA = "474951528304ed69b375896cfd14910288ba62c5efa77c69c0ec273d7014b7e4"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def child(node, name):
    result, = [n for n in node[1] if node_name(n) == name]
    return result


def verify(blob, dump):
    report = inspect_adt(blob, require_model="Mac17,11")
    check(report["passed"], report["failures"])
    check("qcom,lapis" in report["compatible"], "wrong board")
    root = parse_adt(blob)
    cpus = child(root, "cpus")[1]
    check(len(cpus) == 8, "expected all eight CPU affinities")
    freq = int.from_bytes(dump["soc/timer/clock-frequency"], "big")
    for i, (props, _) in enumerate(cpus):
        name = f"cpus/cpu@{i*256:x}/"
        capacity = int.from_bytes(dump[name + "capacity-dmips-mhz"], "big")
        check(capacity == (1024, 1024, 1792, 1792, 1792, 1792, 1792, 1894)[i], name + "capacity")
        kind = "E" if capacity == 1024 else "P"
        check(props.get("cluster-type") == struct.pack("<I", ord(kind)), name + "cluster-type")
        affinity = int.from_bytes(dump[name + "reg"], "big")
        check(props["reg"] == struct.pack("<I", affinity), name + "reg")
        check(props["compatible"] == dump[name + "compatible"], name + "compatible")
        check(props["timebase-frequency"] == struct.pack("<I", freq), "timer")
        check(props["state"] == (b"waiting\0" if i else b"running\0"), "CPU state")
    check(child(root, "psci")[0]["method"] == dump["soc/psci/method"], "PSCI")
    bus = child(root, "arm-io")
    offset, base, span = struct.unpack("<QQQ", bus[0]["ranges"])
    check(offset == 0 and base == 0x17000000, "GIC window")
    gic = child(bus, "intc")[0]
    src = "soc/interrupt-controller@17100000/"
    regs = list(struct.iter_unpack("<QQ", gic["reg"]))
    check(all(n and a+n <= span for a, n in regs), "GIC range overflow")
    check([(base+a, n) for a, n in regs] == list(struct.iter_unpack(">II", dump[src+"reg"])), "GIC registers")
    for key in ("redistributor-stride", "#interrupt-cells"):
        check(gic[key] == dump[src + key][::-1], key)
    chosen = child(root, "chosen")[0]
    addr, size = (struct.unpack("<Q", chosen[k])[0] for k in ("dram-base", "dram-size"))
    window = struct.unpack("<Q", chosen["darwinboot-memory-size"])[0]
    # dram-base/dram-size come from lapis.dts memory@80000000 (Bank 0 through
    # the top of Bank 1); darwinboot-memory-size is the 12 GiB Bank 1 window.
    check((addr, size, window) == (0x80000000, 0xA6F800000, 0x26F800000),
          "DRAM span and owned Bank 1 window")
    check(addr < addr+size and addr+window <= addr+size, "window inside DRAM span")
    check(addr+size == 0xAEF800000, "outside UEFI Bank 1 top")
    banks = sorted(struct.iter_unpack(">QQ", dump["memory/reg"]))
    check(all(addr <= a and a+n <= addr+size for a, n in banks), "live banks inside DRAM span")
    check(max(a+n for a, n in banks) == addr+size, "DRAM span ends at Bank 1 top")
    report.update(cpu_count=len(cpus), timer_hz=freq, dump_sha256=DUMP_SHA,
                  stage="offline-candidate", hardware_boot_verified=False)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("unixnu", "device", "dump", "output"):
        p.add_argument("--"+key, required=True, type=Path)
    args = p.parse_args()
    check(hashlib.sha256(args.dump.read_bytes()).hexdigest() == DUMP_SHA, "DT dump SHA mismatch")
    with tarfile.open(args.dump, mode="r|gz") as tar:
        dump = {m.name[5:]: tar.extractfile(m).read() for m in tar if m.isfile() and m.name.startswith("base/")}
    sys.path.insert(0, str(args.unixnu.resolve() / "scripts"))
    from unixnu.cli import parser
    from unixnu.config import Context
    from unixnu.devicetree import compile_hardware, generate
    ctx = Context(parser().parse_args(["status", "-D", str(args.device.resolve()), "--os", "macos-27.3-26C5035r"]))
    dts = Path(__file__).resolve().parent / "tb520fu/lapis.dts"
    ctx.board["device_tree"] = {"source": str(dts)}
    blob = generate(compile_hardware(ctx), ctx.board)
    report = verify(blob, dump)
    report["source_sha256"] = hashlib.sha256(dts.read_bytes()).hexdigest()
    report["virtual_timebase_args"] = [s for s in ctx.board["payload"]["kernel_args"] if s.startswith("timebase-hz=")]
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "lapis.adt").write_bytes(blob)
    (args.output / "lapis.json").write_text(json.dumps(report, indent=2)+"\n")
    print("PASS offline ADT", report["cpu_count"], report["timer_hz"], report["virtual_timebase_args"])


if __name__ == "__main__":
    main()
