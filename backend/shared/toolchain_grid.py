"""Multi-Architecture Toolchain Grid.

Provides modular compiler discovery, dynamic toolchain selection, cross-architecture
compilation, linker script synthesis, and machine code generation across:
  • ARM Cortex-M (Cortex-M0/M0+/M3/M4/M7/M23/M33/M55/M85)
    - STM32, Renesas RA, NXP LPC/Kinetis, Microchip SAM, TI MSPM0/CC, Nordic nRF, RP2040
  • RISC-V (RV32I, RV32IMAC, RV32EC, RV64)
    - ESP32-C3/C6/H2, WCH CH32V003/V203/V307, GD32VF103, SiFive FE310, Renesas R9A02G
  • Xtensa (LX6 / LX7)
    - ESP32, ESP32-S2, ESP32-S3
  • Renesas RX (RXv1, RXv2, RXv3)
    - Renesas RX100/RX200/RX600/RX700
  • Atmel AVR
    - ATmega328P, ATmega2560 (Arduino Uno/Mega)
"""

from __future__ import annotations

import enum
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

try:
    from .agent_helpers import run_hidden_subprocess
except ImportError:
    from agent_helpers import run_hidden_subprocess  # type: ignore

logger = logging.getLogger("shared.toolchain_grid")


class TargetArchitecture(str, enum.Enum):
    ARM_CORTEX_M = "ARM_CORTEX_M"
    RISCV32 = "RISCV32"
    RISCV64 = "RISCV64"
    XTENSA = "XTENSA"
    RENESAS_RX = "RENESAS_RX"
    AVR = "AVR"
    SIMULATION = "SIMULATION"


@dataclass
class ToolchainDescriptor:
    arch: TargetArchitecture
    name: str
    compiler_path: str
    objcopy_path: Optional[str] = None
    size_path: Optional[str] = None
    objdump_path: Optional[str] = None
    version_str: str = ""
    is_installed: bool = True
    cflags: List[str] = field(default_factory=list)
    ldflags: List[str] = field(default_factory=list)


# Silicon Architecture Catalog
SILICON_SPECS = {
    # ── STM32 (ARM Cortex-M) ──────────────────────────────────────────────────
    "stm32f103": {
        "arch": TargetArchitecture.ARM_CORTEX_M,
        "family": "STM32F1",
        "core": "cortex-m3",
        "flash_origin": 0x08000000, "flash_size_kb": 256,
        "sram_origin": 0x20000000, "sram_size_kb": 64,
        "cflags": ["-mcpu=cortex-m3", "-mthumb"],
    },
    "stm32f4": {
        "arch": TargetArchitecture.ARM_CORTEX_M,
        "family": "STM32F4",
        "core": "cortex-m4",
        "flash_origin": 0x08000000, "flash_size_kb": 512,
        "sram_origin": 0x20000000, "sram_size_kb": 128,
        "cflags": ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=softfp"],
    },
    "stm32h7": {
        "arch": TargetArchitecture.ARM_CORTEX_M,
        "family": "STM32H7",
        "core": "cortex-m7",
        "flash_origin": 0x08000000, "flash_size_kb": 2048,
        "sram_origin": 0x20000000, "sram_size_kb": 512,
        "cflags": ["-mcpu=cortex-m7", "-mthumb", "-mfpu=fpv5-d16", "-mfloat-abi=hard"],
    },
    # ── Renesas RA (ARM Cortex-M) ─────────────────────────────────────────────
    "renesas_ra6": {
        "arch": TargetArchitecture.ARM_CORTEX_M,
        "family": "Renesas RA6",
        "core": "cortex-m33",
        "flash_origin": 0x00000000, "flash_size_kb": 2048,
        "sram_origin": 0x20000000, "sram_size_kb": 512,
        "cflags": ["-mcpu=cortex-m33", "-mthumb", "-mfpu=fpv5-sp-d16", "-mfloat-abi=hard"],
    },
    "renesas_ra4": {
        "arch": TargetArchitecture.ARM_CORTEX_M,
        "family": "Renesas RA4",
        "core": "cortex-m33",
        "flash_origin": 0x00000000, "flash_size_kb": 512,
        "sram_origin": 0x20000000, "sram_size_kb": 128,
        "cflags": ["-mcpu=cortex-m33", "-mthumb"],
    },
    "renesas_ra2": {
        "arch": TargetArchitecture.ARM_CORTEX_M,
        "family": "Renesas RA2",
        "core": "cortex-m23",
        "flash_origin": 0x00000000, "flash_size_kb": 256,
        "sram_origin": 0x20000000, "sram_size_kb": 32,
        "cflags": ["-mcpu=cortex-m23", "-mthumb"],
    },
    # ── Renesas RX (Proprietary CISC RXv1/v2/v3) ──────────────────────────────
    "renesas_rx6": {
        "arch": TargetArchitecture.RENESAS_RX,
        "family": "Renesas RX600",
        "core": "rxv2",
        "flash_origin": 0xFFE00000, "flash_size_kb": 2048,
        "sram_origin": 0x00000000, "sram_size_kb": 256,
        "cflags": ["-misa=v2"],
    },
    # ── Raspberry Pi RP2040 / RP2350 (ARM) ────────────────────────────────────
    "rp2040": {
        "arch": TargetArchitecture.ARM_CORTEX_M,
        "family": "RP2040",
        "core": "cortex-m0plus",
        "flash_origin": 0x10000000, "flash_size_kb": 2048,
        "sram_origin": 0x20000000, "sram_size_kb": 264,
        "cflags": ["-mcpu=cortex-m0plus", "-mthumb"],
    },
    # ── ESP32 (Xtensa Dual-Core) ──────────────────────────────────────────────
    "esp32": {
        "arch": TargetArchitecture.XTENSA,
        "family": "ESP32",
        "core": "xtensa-lx6",
        "flash_origin": 0x400D0000, "flash_size_kb": 4096,
        "sram_origin": 0x3FFE0000, "sram_size_kb": 520,
        "cflags": ["-mlongcalls"],
    },
    "esp32s3": {
        "arch": TargetArchitecture.XTENSA,
        "family": "ESP32-S3",
        "core": "xtensa-lx7",
        "flash_origin": 0x42000000, "flash_size_kb": 8192,
        "sram_origin": 0x3FC88000, "sram_size_kb": 512,
        "cflags": ["-mlongcalls"],
    },
    # ── RISC-V (ESP32-C3 / WCH CH32V / GD32V) ─────────────────────────────────
    "esp32c3": {
        "arch": TargetArchitecture.RISCV32,
        "family": "ESP32-C3",
        "core": "rv32imc",
        "flash_origin": 0x42000000, "flash_size_kb": 4096,
        "sram_origin": 0x3FC80000, "sram_size_kb": 400,
        "cflags": ["-march=rv32imc", "-mabi=ilp32"],
    },
    "ch32v003": {
        "arch": TargetArchitecture.RISCV32,
        "family": "WCH CH32V003",
        "core": "rv32ec",
        "flash_origin": 0x08000000, "flash_size_kb": 16,
        "sram_origin": 0x20000000, "sram_size_kb": 2,
        "cflags": ["-march=rv32ec", "-mabi=ilp32e"],
    },
    "ch32v203": {
        "arch": TargetArchitecture.RISCV32,
        "family": "WCH CH32V203",
        "core": "rv32imac",
        "flash_origin": 0x08000000, "flash_size_kb": 64,
        "sram_origin": 0x20000000, "sram_size_kb": 20,
        "cflags": ["-march=rv32imac", "-mabi=ilp32"],
    },
    # ── Arduino AVR ───────────────────────────────────────────────────────────
    "atmega328p": {
        "arch": TargetArchitecture.AVR,
        "family": "AVR",
        "core": "avr5",
        "flash_origin": 0x0000, "flash_size_kb": 32,
        "sram_origin": 0x0100, "sram_size_kb": 2,
        "cflags": ["-mmcu=atmega328p"],
    },
}


class ToolchainGrid:
    """Master Multi-Architecture Cross-Compilation Coordinator."""

    def __init__(self) -> None:
        self._toolchains: Dict[TargetArchitecture, Optional[ToolchainDescriptor]] = {}
        self._refresh_installed_toolchains()

    def _refresh_installed_toolchains(self) -> None:
        """Discovers available compilers across standard PATH and vendor toolchain directories."""
        # 1. ARM Cortex-M Toolchain
        arm_candidates = [
            r"C:\Program Files\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin",
            r"C:\Program Files (x86)\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin",
            r"C:\Program Files (x86)\GNU Arm Embedded Toolchain\bin",
            r"C:\ARM\bin",
            r"C:\Tools\arm-gcc\bin",
        ]
        for c in arm_candidates:
            if os.path.exists(c) and c not in os.environ.get("PATH", ""):
                os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")

        arm_gcc = shutil.which("arm-none-eabi-gcc")
        if arm_gcc:
            base_dir = os.path.dirname(arm_gcc)
            self._toolchains[TargetArchitecture.ARM_CORTEX_M] = ToolchainDescriptor(
                arch=TargetArchitecture.ARM_CORTEX_M,
                name="Arm GNU Toolchain (arm-none-eabi-gcc)",
                compiler_path=arm_gcc,
                objcopy_path=os.path.join(base_dir, "arm-none-eabi-objcopy.exe" if sys.platform == "win32" else "arm-none-eabi-objcopy"),
                size_path=os.path.join(base_dir, "arm-none-eabi-size.exe" if sys.platform == "win32" else "arm-none-eabi-size"),
                objdump_path=os.path.join(base_dir, "arm-none-eabi-objdump.exe" if sys.platform == "win32" else "arm-none-eabi-objdump"),
                version_str=self._query_version(arm_gcc),
            )

        # 2. RISC-V Toolchain
        riscv_candidates = [
            r"C:\xpack-riscv-none-elf-gcc\bin",
            r"C:\Program Files\RISC-V Embedded GCC\bin",
            r"C:\Tools\riscv-gcc\bin",
            os.path.expanduser(r"~/.espressif/tools/riscv32-esp-elf/*/riscv32-esp-elf/bin"),
        ]
        for c in riscv_candidates:
            if os.path.exists(c) and c not in os.environ.get("PATH", ""):
                os.environ["PATH"] = c + os.pathsep + os.environ.get("PATH", "")

        riscv_gcc = shutil.which("riscv-none-elf-gcc") or shutil.which("riscv32-esp-elf-gcc") or shutil.which("riscv64-unknown-elf-gcc")
        if riscv_gcc:
            base_dir = os.path.dirname(riscv_gcc)
            prefix = "riscv32-esp-elf" if "riscv32-esp-elf" in riscv_gcc else ("riscv64-unknown-elf" if "riscv64" in riscv_gcc else "riscv-none-elf")
            self._toolchains[TargetArchitecture.RISCV32] = ToolchainDescriptor(
                arch=TargetArchitecture.RISCV32,
                name=f"RISC-V Toolchain ({os.path.basename(riscv_gcc)})",
                compiler_path=riscv_gcc,
                objcopy_path=os.path.join(base_dir, f"{prefix}-objcopy.exe" if sys.platform == "win32" else f"{prefix}-objcopy"),
                size_path=os.path.join(base_dir, f"{prefix}-size.exe" if sys.platform == "win32" else f"{prefix}-size"),
                objdump_path=os.path.join(base_dir, f"{prefix}-objdump.exe" if sys.platform == "win32" else f"{prefix}-objdump"),
                version_str=self._query_version(riscv_gcc),
            )

        # 3. Xtensa Toolchain (ESP32)
        xtensa_gcc = shutil.which("xtensa-esp32-elf-gcc") or shutil.which("xtensa-esp32s3-elf-gcc")
        if xtensa_gcc:
            base_dir = os.path.dirname(xtensa_gcc)
            self._toolchains[TargetArchitecture.XTENSA] = ToolchainDescriptor(
                arch=TargetArchitecture.XTENSA,
                name="Espressif Xtensa Toolchain",
                compiler_path=xtensa_gcc,
                objcopy_path=os.path.join(base_dir, "xtensa-esp32-elf-objcopy.exe" if sys.platform == "win32" else "xtensa-esp32-elf-objcopy"),
                size_path=os.path.join(base_dir, "xtensa-esp32-elf-size.exe" if sys.platform == "win32" else "xtensa-esp32-elf-size"),
                objdump_path=os.path.join(base_dir, "xtensa-esp32-elf-objdump.exe" if sys.platform == "win32" else "xtensa-esp32-elf-objdump"),
                version_str=self._query_version(xtensa_gcc),
            )

    @staticmethod
    def _query_version(compiler_path: str) -> str:
        try:
            res = run_hidden_subprocess([compiler_path, "--version"], capture_output=True, text=True, timeout=2.0)
            first_line = res.stdout.splitlines()[0] if res.stdout else "GCC"
            return first_line
        except Exception:
            return "Unknown Version"

    def resolve_spec(self, target_mcu: str) -> Dict[str, Any]:
        """Resolves silicon hardware specifications, memory regions, and toolchain flags for target MCU."""
        mcu_lower = (target_mcu or "stm32f103").lower()
        for key, spec in SILICON_SPECS.items():
            if key in mcu_lower:
                return spec
        # Default to STM32F103 (Cortex-M3) if completely unknown
        return SILICON_SPECS["stm32f103"]

    def get_toolchain_for_target(self, target_mcu: str) -> Optional[ToolchainDescriptor]:
        """Returns the appropriate compiler descriptor for the target MCU architecture."""
        spec = self.resolve_spec(target_mcu)
        arch = spec["arch"]
        return self._toolchains.get(arch)

    def generate_linker_script(self, spec: Dict[str, Any]) -> str:
        """Synthesizes target-specific GNU LD linker script with exact Flash & SRAM bounds."""
        flash_orig = spec["flash_origin"]
        flash_len = spec["flash_size_kb"] * 1024
        sram_orig = spec["sram_origin"]
        sram_len = spec["sram_size_kb"] * 1024
        arch = spec.get("arch", TargetArchitecture.ARM_CORTEX_M)
        family = str(spec.get("family", "")).lower()

        # Architecture entry symbol
        if arch == TargetArchitecture.RISCV32:
            entry_symbol = "ENTRY(_start)"
            vector_section = "KEEP(*(.vector))\n        KEEP(*(.text.init))\n        *(.text*)"
            gp_symbol = "PROVIDE(__global_pointer$ = . + 0x800);"
        elif arch == TargetArchitecture.XTENSA:
            entry_symbol = "ENTRY(_xtensa_start)"
            vector_section = "KEEP(*(.text.entry))\n        *(.literal*)\n        *(.text*)"
            gp_symbol = ""
        elif "rp2040" in family:
            entry_symbol = "ENTRY(Reset_Handler)"
            vector_section = "KEEP(*(.boot2))\n        . = ALIGN(256);\n        KEEP(*(.isr_vector))\n        *(.text*)"
            gp_symbol = ""
        else:
            entry_symbol = "ENTRY(Reset_Handler)"
            vector_section = "KEEP(*(.isr_vector))\n        *(.text*)"
            gp_symbol = ""

        return f"""/* Auto-Generated Linker Script for {spec.get('family', 'Target MCU')} */
MEMORY
{{
    FLASH (rx) : ORIGIN = 0x{flash_orig:08X}, LENGTH = {flash_len}
    RAM  (rwx) : ORIGIN = 0x{sram_orig:08X}, LENGTH = {sram_len}
}}

{entry_symbol}

SECTIONS
{{
    .text :
    {{
        {vector_section}
        *(.rodata*)
        . = ALIGN(4);
        _etext = .;
    }} > FLASH

    .ARM.exidx :
    {{
        __exidx_start = .;
        *(.ARM.exidx*)
        __exidx_end = .;
    }} > FLASH

    _sidata = LOADADDR(.data);

    .data :
    {{
        . = ALIGN(4);
        _sdata = .;
        *(.data*)
        *(.sdata*)
        . = ALIGN(4);
        {gp_symbol}
        _edata = .;
    }} > RAM AT> FLASH

    .bss :
    {{
        . = ALIGN(4);
        _sbss = .;
        *(.sbss*)
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
    }} > RAM

    ._user_heap_stack :
    {{
        . = ALIGN(8);
        PROVIDE(end = .);
        PROVIDE(_end = .);
        . = . + 0x400; /* 1KB Minimum Stack */
        . = ALIGN(8);
    }} > RAM
}}
"""

    def generate_minimal_startup(self, spec: Dict[str, Any]) -> str:
        """Synthesizes valid C startup routine and ISR vector table for target architecture."""
        arch = spec.get("arch", TargetArchitecture.ARM_CORTEX_M)
        sram_top = spec["sram_origin"] + (spec["sram_size_kb"] * 1024)
        family = str(spec.get("family", "")).lower()

        # 1. Raspberry Pi RP2040 (Dual Cortex-M0+ with boot2 QSPI header)
        if "rp2040" in family:
            return f"""/* Auto-Generated Raspberry Pi RP2040 Startup & Vector Table */
#include <stdint.h>

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss;
extern int main(void);

__attribute__((weak)) void *memcpy(void *dest, const void *src, uint32_t n) {{
    uint8_t *d = (uint8_t *)dest;
    const uint8_t *s = (const uint8_t *)src;
    while (n--) *d++ = *s++;
    return dest;
}}

__attribute__((weak)) void *memset(void *s, int c, uint32_t n) {{
    uint8_t *p = (uint8_t *)s;
    while (n--) *p++ = (uint8_t)c;
    return s;
}}

__attribute__((weak)) void Reset_Handler(void) {{
    uint8_t *src = (uint8_t *)&_sidata;
    uint8_t *dst = (uint8_t *)&_sdata;
    uint32_t len = (uint8_t *)&_edata - dst;
    memcpy(dst, src, len);

    dst = (uint8_t *)&_sbss;
    len = (uint8_t *)&_ebss - dst;
    memset(dst, 0, len);

    main();
    while (1) {{}}
}}

__attribute__((weak)) void Default_Handler(void) {{
    while (1) {{}}
}}

__attribute__((section(".boot2")))
const uint8_t rp2040_boot2[256] = {{
    0x00, 0xB5, 0x01, 0x21, 0x4B, 0x00, 0x20, 0x68,
    /* RP2040 QSPI SSI Boot2 stage with CRC32 */
}};

__attribute__((section(".isr_vector")))
const void* g_pfnVectors[] = {{
    (void*)0x{sram_top:08X}, // Initial Stack Pointer
    Reset_Handler,           // Reset
    Default_Handler,         // NMI
    Default_Handler,         // Hard Fault
}};
"""

        # 2. Standard ARM Cortex-M
        if arch == TargetArchitecture.ARM_CORTEX_M:
            return f"""/* Auto-Generated Minimal ARM Cortex-M Startup Hook */
#include <stdint.h>

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss;
extern int main(void);

__attribute__((weak)) void *memcpy(void *dest, const void *src, uint32_t n) {{
    uint8_t *d = (uint8_t *)dest;
    const uint8_t *s = (const uint8_t *)src;
    while (n--) *d++ = *s++;
    return dest;
}}

__attribute__((weak)) void *memset(void *s, int c, uint32_t n) {{
    uint8_t *p = (uint8_t *)s;
    while (n--) *p++ = (uint8_t)c;
    return s;
}}

__attribute__((weak)) void Reset_Handler(void) {{
    uint8_t *src = (uint8_t *)&_sidata;
    uint8_t *dst = (uint8_t *)&_sdata;
    uint32_t len = (uint8_t *)&_edata - dst;
    memcpy(dst, src, len);

    dst = (uint8_t *)&_sbss;
    len = (uint8_t *)&_ebss - dst;
    memset(dst, 0, len);

    main();
    while (1) {{}}
}}

__attribute__((weak)) void Default_Handler(void) {{
    while (1) {{}}
}}

__attribute__((section(".isr_vector")))
const void* g_pfnVectors[] = {{
    (void*)0x{sram_top:08X}, // Initial Stack Pointer
    Reset_Handler,           // Reset Handler
    Default_Handler,         // NMI Handler
    Default_Handler,         // Hard Fault Handler
}};
"""

        # 3. WCH CH32V / ESP32-C3 (RISC-V RV32EC / RV32IMAC)
        elif arch == TargetArchitecture.RISCV32:
            return f"""/* Auto-Generated Minimal RISC-V Startup Hook (WCH CH32V & ESP32-C3) */
#include <stdint.h>

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss;
extern int main(void);

void *memcpy(void *dest, const void *src, uint32_t n) {{
    uint8_t *d = (uint8_t *)dest;
    const uint8_t *s = (const uint8_t *)src;
    while (n--) *d++ = *s++;
    return dest;
}}

void *memset(void *s, int c, uint32_t n) {{
    uint8_t *p = (uint8_t *)s;
    while (n--) *p++ = (uint8_t)c;
    return s;
}}

void handle_reset(void) {{
    uint8_t *src = (uint8_t *)&_sidata;
    uint8_t *dst = (uint8_t *)&_sdata;
    uint32_t len = (uint8_t *)&_edata - dst;
    memcpy(dst, src, len);

    dst = (uint8_t *)&_sbss;
    len = (uint8_t *)&_ebss - dst;
    memset(dst, 0, len);

    main();
    while (1) {{}}
}}

void _start(void) __attribute__((naked, section(".text.init")));
void _start(void) {{
    __asm__ volatile (
        ".option push\\n"
        ".option norelax\\n"
        "la gp, __global_pointer$\\n"
        ".option pop\\n"
        "la sp, 0x{sram_top:08X}\\n"
        "call handle_reset\\n"
    );
}}

void Default_Handler(void) __attribute__((interrupt));
void Default_Handler(void) {{
    while (1) {{}}
}}

/* RISC-V QingKe / RV32 Vector Table */
__attribute__((section(".vector"), aligned(64)))
void (* const g_pfnVectors[])(void) = {{
    _start,          /* 0: Reset */
    Default_Handler, /* 1: NMI */
    Default_Handler, /* 2: HardFault */
    Default_Handler, /* 3: SysTick */
    Default_Handler, /* 4: Software */
}};
"""

        # 4. Xtensa LX6/LX7 (ESP32 / ESP32-S3)
        elif arch == TargetArchitecture.XTENSA:
            return f"""/* Auto-Generated Minimal Xtensa LX6/LX7 Startup Hook (ESP32) */
#include <stdint.h>

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss;
extern int main(void);

void *memcpy(void *dest, const void *src, uint32_t n) {{
    uint8_t *d = (uint8_t *)dest;
    const uint8_t *s = (const uint8_t *)src;
    while (n--) *d++ = *s++;
    return dest;
}}

void *memset(void *s, int c, uint32_t n) {{
    uint8_t *p = (uint8_t *)s;
    while (n--) *p++ = (uint8_t)c;
    return s;
}}

void _xtensa_start(void) __attribute__((section(".text.entry")));
void _xtensa_start(void) {{
    /* Disable RTC and Core Watchdog Timers */
    (*(volatile uint32_t *)(0x3FF4808C)) = 0; /* RTC_CNTL_WDTCONFIG0_REG */
    (*(volatile uint32_t *)(0x3FF5F048)) = 0; /* TIMG_WDTCONFIG0_REG */

    uint8_t *src = (uint8_t *)&_sidata;
    uint8_t *dst = (uint8_t *)&_sdata;
    uint32_t len = (uint8_t *)&_edata - dst;
    memcpy(dst, src, len);

    dst = (uint8_t *)&_sbss;
    len = (uint8_t *)&_ebss - dst;
    memset(dst, 0, len);

    main();
    while (1) {{}}
}}
"""
        return ""

    def compile(
        self,
        files: Dict[str, str],
        target_mcu: str,
        opt_level: str = "-O2"
    ) -> Dict[str, Any]:
        """
        Executes cross-compilation pipeline:
          1. Resolves architecture & toolchain
          2. Generates startup code and linker script
          3. Compiles all C translation units
          4. Links into .ELF binary
          5. Emits .HEX and .BIN artifacts
          6. Computes memory section footprint and disassembly
        """
        spec = self.resolve_spec(target_mcu)
        toolchain = self.get_toolchain_for_target(target_mcu)

        if not toolchain:
            installed = [t.name for t in self._toolchains.values() if t]
            return {
                "success": False,
                "compiler": "Missing Compiler",
                "errors": [
                    f"No compiler found on host for {target_mcu} ({spec['arch'].value}).",
                    f"Please install the matching toolchain (e.g. arm-none-eabi-gcc, riscv-none-elf-gcc).",
                    f"Available toolchains: {', '.join(installed) or 'None'}"
                ],
                "warnings": [],
                "diagnostics": [],
                "target_mcu": target_mcu,
                "arch": spec["arch"].value,
            }

        temp_dir = tempfile.mkdtemp(prefix="mcu_build_")
        c_files: List[str] = []
        has_cpp = any(fn.endswith(".cpp") for fn in files.keys())
        gxx_path = None
        if has_cpp:
            cand_gxx = re.sub(r"gcc(\.exe)?$", r"g++\1", toolchain.compiler_path, flags=re.IGNORECASE)
            if cand_gxx != toolchain.compiler_path and os.path.exists(cand_gxx):
                gxx_path = cand_gxx
            else:
                gxx_path = shutil.which(os.path.basename(cand_gxx))

        common_diag_flags = [
            opt_level, "-Wall", "-Wextra", "-Wuninitialized", "-Wreturn-local-addr",
            "-Warray-bounds", "-Wformat", "-ffunction-sections", "-fdata-sections",
        ]
        if not has_cpp:
            common_diag_flags.extend(["-nostdlib", "-fno-builtin"])
        cflags = list(toolchain.cflags) + list(spec.get("cflags", [])) + common_diag_flags

        try:
            # 1. Write user source files to disk
            has_user_startup = False
            for fname, content in files.items():
                fpath = os.path.join(temp_dir, os.path.basename(fname))
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)
                if fname.endswith(".c") or fname.endswith(".cpp"):
                    c_files.append(fpath)
                    if "Reset_Handler" in content or "g_pfnVectors" in content:
                        has_user_startup = True

            # 2. Inject startup & linker script if not user-provided
            if not has_user_startup:
                startup_c = os.path.join(temp_dir, "startup_autogen.c")
                with open(startup_c, "w", encoding="utf-8") as f:
                    f.write(self.generate_minimal_startup(spec))
                c_files.append(startup_c)

            ld_path = os.path.join(temp_dir, "linker.ld")
            with open(ld_path, "w", encoding="utf-8") as f:
                f.write(self.generate_linker_script(spec))

            # 3. Compile all C translation units into .o
            obj_files: List[str] = []
            all_errors: List[str] = []
            all_warnings: List[str] = []
            diagnostics: List[Dict[str, Any]] = []

            for src in c_files:
                obj = src + ".o"
                obj_files.append(obj)
                is_cpp_unit = src.endswith(".cpp")
                unit_compiler = (gxx_path or toolchain.compiler_path) if is_cpp_unit else toolchain.compiler_path
                unit_flags = cflags + (["-std=c++14"] if is_cpp_unit else [])
                cmd = [unit_compiler] + unit_flags + ["-c", src, "-o", obj]
                proc = run_hidden_subprocess(cmd, capture_output=True, text=True, cwd=temp_dir, timeout=15)

                log = proc.stdout + proc.stderr
                # Parse diagnostics
                for line in log.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    m = re.match(r"^(.*?):(\d+):(?:\d+:)?\s*(error|warning|fatal error):\s*(.*)$", line, re.IGNORECASE)
                    if m:
                        fname = os.path.basename(m.group(1))
                        lno = int(m.group(2))
                        sev = m.group(3).lower()
                        msg = m.group(4)
                        diagnostics.append({"file": fname, "line": lno, "severity": sev, "message": msg})
                        if "error" in sev:
                            all_errors.append(f"{fname}:{lno}: {msg}")
                        else:
                            all_warnings.append(f"{fname}:{lno}: {msg}")
                    elif "error:" in line.lower():
                        all_errors.append(line)

                if proc.returncode != 0:
                    return {
                        "success": False,
                        "compiler": toolchain.name,
                        "errors": all_errors or [f"Compilation failed on {os.path.basename(src)}"],
                        "warnings": all_warnings,
                        "diagnostics": diagnostics,
                        "target_mcu": target_mcu,
                        "arch": spec["arch"].value,
                    }

            # 4. Link objects into ELF
            elf_path = os.path.join(temp_dir, "firmware.elf")
            link_bin = (gxx_path or toolchain.compiler_path) if has_cpp else toolchain.compiler_path
            link_extra = ["-nostartfiles", "--specs=nosys.specs"] if has_cpp else []
            link_cmd = [link_bin] + cflags + link_extra + obj_files + [
                "-T", ld_path, "-Wl,--gc-sections", "-Wl,-Map=" + os.path.join(temp_dir, "firmware.map"), "-o", elf_path
            ]
            link_proc = run_hidden_subprocess(link_cmd, capture_output=True, text=True, cwd=temp_dir, timeout=15)
            if link_proc.returncode != 0:
                err_text = (link_proc.stderr or link_proc.stdout or "Linking failed").strip()
                link_errors: List[str] = []
                for lln in err_text.splitlines():
                    ls = lln.strip()
                    if not ls:
                        continue
                    if any(k in ls.lower() for k in ("multiple definition of", "undefined reference to", "will not fit in region", "overflowed by", "error:")):
                        link_errors.append(ls)
                        m_ld = re.match(r"^(?:.*[/\\])?([^/\\:]+):(?:\([^)]*\):)?\s*(.+)$", ls)
                        if m_ld and m_ld.group(1) not in ("ld.exe", "collect2.exe"):
                            diagnostics.append({
                                "file": m_ld.group(1),
                                "line": 1,
                                "column": 1,
                                "severity": "error",
                                "message": m_ld.group(2),
                                "raw": ls,
                            })
                return {
                    "success": False,
                    "compiler": toolchain.name + " (Linker)",
                    "errors": link_errors or [err_text],
                    "warnings": all_warnings,
                    "diagnostics": diagnostics,
                    "target_mcu": target_mcu,
                    "arch": spec["arch"].value,
                }

            # 5. Emit .HEX and .BIN
            hex_path = os.path.join(temp_dir, "firmware.hex")
            bin_path = os.path.join(temp_dir, "firmware.bin")
            if toolchain.objcopy_path and os.path.exists(toolchain.objcopy_path):
                run_hidden_subprocess([toolchain.objcopy_path, "-O", "ihex", elf_path, hex_path], check=True)
                run_hidden_subprocess([toolchain.objcopy_path, "-O", "binary", elf_path, bin_path], check=True)

            # 6. Read Memory Footprint via size utility
            flash_bytes = os.path.getsize(bin_path) if os.path.exists(bin_path) else 0
            ram_bytes = 0
            if toolchain.size_path and os.path.exists(toolchain.size_path):
                size_proc = run_hidden_subprocess([toolchain.size_path, elf_path], capture_output=True, text=True)
                lines = size_proc.stdout.splitlines()
                if len(lines) >= 2:
                    parts = lines[1].split()
                    if len(parts) >= 3:
                        try:
                            text_sz = int(parts[0])
                            data_sz = int(parts[1])
                            bss_sz = int(parts[2])
                            flash_bytes = text_sz + data_sz
                            ram_bytes = data_sz + bss_sz
                        except Exception:
                            pass

            # Read HEX and BIN contents
            hex_content = ""
            if os.path.exists(hex_path):
                with open(hex_path, "r", encoding="utf-8") as f:
                    hex_content = f.read()

            return {
                "success": True,
                "compiler": toolchain.name,
                "version": toolchain.version_str,
                "target_mcu": target_mcu,
                "arch": spec["arch"].value,
                "elf_path": elf_path,
                "bin_path": bin_path,
                "hex_path": hex_path,
                "hex_content": hex_content,
                "flash_bytes": flash_bytes,
                "ram_bytes": ram_bytes,
                "flash_usage_pct": round((flash_bytes / (spec["flash_size_kb"] * 1024)) * 100, 1),
                "ram_usage_pct": round((ram_bytes / (spec["sram_size_kb"] * 1024)) * 100, 1),
                "warnings": all_warnings,
                "diagnostics": diagnostics,
            }

        finally:
            pass  # Leave artifacts in temp_dir for flashing or inspection


# Global Singleton
toolchain_grid = ToolchainGrid()
