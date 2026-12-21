"""Run the actual selector 3 method with a second client scheduled during capture."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
source = root / "package/Tb710fuIris/qcom-iris/kernel/VtParavirt.cpp"
code = source.read_text()
constants = code[code.index("namespace {"):code.index("// The first message of each type")]
start = code.index("IOReturn AppleVideoToolboxParavirtualizationUserClient::message(")
method = code[start:code.index("\n}", start) + 2]

test = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
using IOReturn = int;
constexpr int kIOReturnBadArgument = -1, kIOReturnSuccess = 0;
""" + constants + r"""
struct Buffer {
    uint8_t bytes[HeaderBytes] = {};
    void *getBytesNoCopy() { return bytes; }
};
struct AppleVideoToolboxParavirtualizationUserClient {
    Buffer data, *send = &data;
    uint64_t capacity = HeaderBytes;
    unsigned host;
    IOReturn message(uint64_t, const uint64_t *, unsigned, uint64_t *);
} first, second;

unsigned observed[2], id[2];
void vt_host_message(unsigned host, const uint8_t *, uint32_t, const uint32_t *ids, unsigned count) {
    observed[host - 1] = count;
    id[host - 1] = count ? ids[0] : 0;
}

uint64_t other;
void captureMessage(const uint8_t *bytes, uint32_t, unsigned) {
    if (bytes == first.data.bytes) {
        uint64_t status = 1;
        assert(second.message(HeaderBytes, &other, 1, &status) == 0 && status == 0);
    }
}
""" + method + r"""
int main() {
    first.host = 1;
    second.host = 2;
    uint64_t own = 41, status = 1;
    bool ok = true;
    for (other = 0; other <= 42; other += 42) {
        assert(first.message(HeaderBytes, &own, 1, &status) == 0 && status == 0);
        printf("first count=%u id=%u, second count=%u id=%u\n", observed[0], id[0], observed[1], id[1]);
        ok &= observed[0] == 1 && id[0] == own && observed[1] == (other != 0) && id[1] == other;
    }
    return !(ok && vt_paravirt_messages == 4);
}
"""
binary = root / "out/vt-clients"
binary.parent.mkdir(exist_ok=True)
subprocess.run(["g++", "-std=c++17", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                "-x", "c++", "-", "-o", binary], input=test, text=True, check=True)
sys.exit(subprocess.run([binary]).returncode)
