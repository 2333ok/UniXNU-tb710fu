"""Verify the private Clang driver selects the kernel ABI only for kernel jobs."""
import os
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

prefix = Path(os.environ["UNIXNU_TOOLCHAIN"])
env = dict(os.environ, CROSS_CLANG=str(prefix / "llvm/bin/clang"))
cc = prefix / "CommandLineTools/usr/bin/clang"
with TemporaryDirectory() as tmp:
    obj = Path(tmp) / "abi.o"
    for arch, flags, expected in (
        ("arm64e", ["-mkernel"], 0xc0000002),
        ("arm64e", ["-fapple-kext"], 0xc0000002),
        ("arm64e", [], 0x80000002),
        ("arm64", ["-mkernel"], 0),
    ):
        subprocess.run([cc, "-arch", arch, *flags, "-x", "c++", "-c", "-", "-o", obj],
                       input=b"int f() { return 1; }", env=env, check=True)
        header = struct.unpack_from("<4I", obj.read_bytes())
        if header != (0xfeedfacf, 0x100000c, expected, 1):
            raise ValueError((arch, flags, header))
        print(arch, *flags, hex(expected))
