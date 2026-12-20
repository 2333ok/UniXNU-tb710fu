"""Check the generated DriverKit fallback signs the exact type used at invocation."""
import os
from pathlib import Path
import re
import subprocess
import sys

prefix = Path(os.environ["UNIXNU_TOOLCHAIN"])
generated = Path(sys.argv[1]).read_text()
macro = next(line for line in generated.splitlines()
             if line.startswith("#define SimpleMemberFunctionCast") and "__builtin" not in line)
sample = macro + """
struct OSMetaClassBase {};
struct OSString;
struct OSDictionary;
struct IOService : OSMetaClassBase {
    int StateNotificationItemCreate_Impl(OSString *, OSDictionary *);
    using Handler = int (*)(OSMetaClassBase *, OSString *, OSDictionary *);
    static Handler resolve(IOService *self) {
        return SimpleMemberFunctionCast(Handler, *self, &IOService::StateNotificationItemCreate_Impl);
    }
};
IOService::Handler resolve(IOService *s) { return IOService::resolve(s); }
int invoke(IOService::Handler fn, OSMetaClassBase *b, OSString *s, OSDictionary *d) {
    return fn(b, s, d);
}
"""
ir = subprocess.run([prefix / "CommandLineTools/usr/bin/clang", "-arch", "arm64e", "-mkernel",
                     "-std=gnu++2b", "-O2", "-x", "c++", "-S", "-emit-llvm", "-", "-o", "-"],
                    input=sample, text=True, capture_output=True, check=True,
                    env=dict(os.environ, CROSS_CLANG=str(prefix / "llvm/bin/clang"))).stdout
signed = re.findall(r'ret ptr ptrauth \(ptr [^,]+, i32 0, i64 (\d+)\)', ir)
called = re.findall(r'"ptrauth"\(i32 0, i64 (\d+)\)', ir)
if len(signed) != 1 or signed != called:
    raise ValueError(f"IIG signing {signed}, invocation {called}")
print(f"DriverKit handler discriminator {int(signed[0]):#x}")
