"""Check the experimental LLVM patch on the XNU arm64e null-signing case."""
import os
import re
import subprocess
from pathlib import Path

cc = Path(os.environ["UNIXNU_TOOLCHAIN"]) / "llvm/bin/clang"
source = Path(__file__).with_name("test-null.c").read_text()


def body(ir, name):
    match = re.search(r"^define [^\n]*@[^\n]*" + name + r"[^\n]*\{(.*?)^}", ir, re.S | re.M)
    if not match:
        raise ValueError(f"missing IR function {name}")
    return match[1]


def test(lang, opt):
    cmd = [cc, "-target", "arm64e-apple-ios17.0", opt, "-x", lang,
           "-S", "-emit-llvm", "-o", "-", "-"]
    ir = subprocess.check_output(cmd, input=source, text=True)
    if "llvm.ptrauth.sign" not in body(ir, "put") or "llvm.ptrauth.auth" not in body(ir, "get"):
        raise ValueError("signed-null store or load missing")
    if "llvm.ptrauth.sign" in body(ir, "normal"):
        raise ValueError("three-argument qualifier unexpectedly signs null")
    if any("br i1" in body(ir, name) for name in ("get", "copy")):
        raise ValueError("unexpected conditional authentication")
    for bad in ['"unknown"', "0"]:
        proc = subprocess.run(cmd, input=source.replace('"authenticates-null-values"', bad),
                              capture_output=True, text=True)
        if proc.returncode != 1 or "fourth __ptrauth argument" not in proc.stderr:
            raise ValueError(f"invalid policy {bad} did not trigger expected diagnostic")
    print(lang, opt, "PASS")


if __name__ == "__main__":
    for language in ("c", "c++"):
        for optimization in ("-O0", "-O2"):
            test(language, optimization)
