"""Exercise the lapis battery publisher across a charger connection and removal."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
package = root / "package/Tb710fuPower"
source = (package / "Tb710fuBattery.cpp").read_text()
start = source.index("        if (s.external_known)", source.index("    void publish()"))
properties = source[start:source.index("        setVoltage(", start)]

test = r"""
#include "Tb710fuBattmgr.h"
#include <cassert>
#include <cstdio>
#include <cstring>

int external = -1, raw = -1, charging = -1;
unsigned capacity, maximum;
void setExternalConnected(bool value) { external = value; }
void flag(const char *key, bool value) {
    if (!strcmp(key, "AppleRawExternalConnected")) raw = value;
}
void setExternalChargeCapable(bool) {}
void setIsCharging(bool value) { charging = value; }
void setAtCriticalLevel(bool) {}
void setCurrentCapacity(unsigned value) { capacity = value; }
void setMaxCapacity(unsigned value) { maximum = value; }

void publish(const Tb710fuBatterySnapshot &s) {
""" + properties + r"""
}

int main() {
    Tb710fuBatterySnapshot s{};
    s.percent = 20;
    publish(s);
    assert(external == -1 && raw == -1 && charging == -1);

    s.external_known = s.status_known = s.external = s.charging = 1;
    // Model only the settled discharge clamp in Apple's BatteryTimeRemaining.m.
    unsigned shown = 20;
    for (int percent = 20; percent <= 78; ++percent) {
        const bool wasPlugged = raw == 1;
        s.percent = percent;
        publish(s);
        assert(maximum == 100 && capacity == unsigned(percent));
        if (wasPlugged || raw == 1 || capacity < shown) shown = capacity;
    }
    printf("Charging 20 -> 78, settled display model: %u\n", shown);
    assert(shown == 78 && charging == 1 && raw == 1 && external == 1);

    s.charging = 0; // USB attached with net discharge
    publish(s);
    assert(raw == 1 && external == 1 && charging == 0);
    s.external_known = s.external = 0;
    publish(s);
    assert(raw == 1 && external == 1);
    s.external_known = 1;
    publish(s);
    assert(raw == 0 && external == 0);
}
"""
(root / "build").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=root / "build") as directory:
    binary = Path(directory) / "battery"
    subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", package,
                    "-x", "c++", "-", "-o", binary], input=test, text=True, check=True)
    subprocess.run([binary], check=True)
