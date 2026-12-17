import sys
sys.path.insert(0, r"F:\office\main_project\backend")
from shared.toolchain_grid import toolchain_grid
from shared.multi_probe_engine import multi_probe_engine

print("=== 1. MULTI-PROBE ENGINE TEST ===")
probes = multi_probe_engine.scan_all_probes(force_refresh=True)
print(f"Scanned Probes: {len(probes)}")
for p in probes:
    print(f"  [{p.backend.value}] {p.name} (UID: {p.unique_id})")

print("\n=== 2. TOOLCHAIN GRID TEST ===")
for arch, tc in toolchain_grid._toolchains.items():
    if tc:
        print(f"  [{arch.value}] {tc.name} -> {tc.compiler_path}")

code = """
#include <stdint.h>
volatile uint32_t counter = 0;
int main(void) {
    for (int i = 0; i < 100; i++) {
        counter += i;
    }
    return 0;
}
"""

targets = ["STM32F103xE", "Renesas RA6M5", "ESP32", "CH32V003"]
for mcu in targets:
    res = toolchain_grid.compile({"main.c": code}, target_mcu=mcu)
    print(f"\nTarget: {mcu}")
    print(f"  Success: {res.get('success')}")
    print(f"  Compiler: {res.get('compiler')}")
    print(f"  Arch: {res.get('arch')}")
    if res.get("success"):
        print(f"  Flash: {res.get('flash_bytes')} Bytes ({res.get('flash_usage_pct')}%)")
        print(f"  RAM: {res.get('ram_bytes')} Bytes ({res.get('ram_usage_pct')}%)")
        print(f"  HEX lines: {len(res.get('hex_content', '').splitlines())}")
    else:
        print(f"  Errors: {res.get('errors')}")
