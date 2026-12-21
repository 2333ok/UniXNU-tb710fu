"""Exercise the pinned DarwinBoot parser on a generated TB520FU ADT."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import struct


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unixnu", type=Path, default=Path(".work/UniXNU"))
    parser.add_argument("--directory", type=Path, default=Path(".work/lapis"))
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("DarwinBoot test fixtures require assertions enabled")
    tree = (args.directory / "lapis.adt").read_bytes()
    report = json.loads((args.directory / "lapis.json").read_text())
    if not report["passed"] or report["sha256"] != hashlib.sha256(tree).hexdigest():
        raise ValueError("Regenerate the ADT and matching offline report")
    test = args.unixnu / "drivers/DarwinBoot/Test/test-adt-window.py"
    fixture = runpy.run_path(str(test))
    parse = fixture["parse_all"]
    ok, window, offset, capacity, inputs = parse(tree)
    assert ok and window == int(report["window_size"], 0) == 6 << 30
    assert capacity == 64 and inputs == fixture["none"]
    assert tree[offset-36:offset] == struct.pack("<32sI", b"darwinboot-memory-excluded", 16*capacity)
    assert tree[offset:offset+16*capacity] == bytes(16*capacity)
    stale = bytearray(tree)
    stale[offset] = 1
    assert not parse(bytes(stale))[0]
    assert not parse(tree[:-1])[0]
    print(f"PASS lapis: {window >> 30} GiB, {capacity} exclusion slots, stale and truncated trees rejected")


if __name__ == "__main__":
    main()
