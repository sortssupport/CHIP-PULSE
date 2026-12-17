import os
import shutil
import subprocess
import tempfile

gcc_bin = shutil.which("arm-none-eabi-gcc") or r"C:\Program Files (x86)\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin\arm-none-eabi-gcc.exe"
objcopy_bin = shutil.which("arm-none-eabi-objcopy") or r"C:\Program Files (x86)\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin\arm-none-eabi-objcopy.exe"

temp_dir = os.path.join(tempfile.gettempdir(), "test_multifile_build")
os.makedirs(temp_dir, exist_ok=True)

files = {
    "data.h": """#ifndef DATA_H
#define DATA_H
#include <stdint.h>
uint32_t compute_crc(const uint8_t *data, uint32_t len);
#endif
""",
    "data.c": """#include "data.h"
uint32_t compute_crc(const uint8_t *data, uint32_t len) {
    uint32_t crc = 0xFFFFFFFF;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= data[i];
    }
    return crc;
}
""",
    "main.c": """#include <stdint.h>
#include "data.h"

int main(void) {
    uint8_t payload[] = "HELLO_MCU";
    uint32_t checksum = compute_crc(payload, 9);
    (void)checksum;
    while (1);
    return 0;
}
"""
}

# Write files
for name, content in files.items():
    with open(os.path.join(temp_dir, name), "w", encoding="utf-8") as f:
        f.write(content)

cflags = ["-mcpu=cortex-m3", "-mthumb", "-std=c99", "-O2", "-Wall", "-Wextra", "-I.", "-ffunction-sections", "-fdata-sections"]
ldflags = ["-mcpu=cortex-m3", "-mthumb", "--specs=nosys.specs", "-Wl,--gc-sections"]

objs = []
compile_success = True
for src in ["data.c", "main.c"]:
    obj = os.path.join(temp_dir, src.replace(".c", ".o"))
    objs.append(obj)
    cmd = [gcc_bin] + cflags + ["-c", src, "-o", obj]
    res = subprocess.run(cmd, cwd=temp_dir, capture_output=True, text=True)
    print(f"Compiling {src}: code={res.returncode}")
    if res.returncode != 0:
        print("STDERR:", res.stderr)
        compile_success = False
        break

if compile_success:
    elf = os.path.join(temp_dir, "firmware.elf")
    hex_f = os.path.join(temp_dir, "firmware.hex")
    bin_f = os.path.join(temp_dir, "firmware.bin")
    
    link_cmd = [gcc_bin] + ldflags + objs + ["-o", elf]
    res = subprocess.run(link_cmd, cwd=temp_dir, capture_output=True, text=True)
    print(f"Linking: code={res.returncode}")
    if res.returncode == 0:
        subprocess.run([objcopy_bin, "-O", "ihex", elf, hex_f])
        subprocess.run([objcopy_bin, "-O", "binary", elf, bin_f])
        print(f"HEX generated: {os.path.exists(hex_f)} size={os.path.getsize(hex_f)} bytes")
        print(f"BIN generated: {os.path.exists(bin_f)} size={os.path.getsize(bin_f)} bytes")
    else:
        print("Linker STDERR:", res.stderr)

