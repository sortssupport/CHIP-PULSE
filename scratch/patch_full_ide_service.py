import os

target = r'f:/office/main_project/backend/agents/flasher-ai-agent/backend/ide_service.py'

with open(target, 'r', encoding='utf-8') as f:
    code = f.read()

# Let's inspect MCU_SPECS in code
mcu_specs_new = '''# Built-in Multi-Vendor MCU Memory & Architecture Matrix
MCU_SPECS = {
    # ── STMicroelectronics (STM32) ─────────────────────────
    "STM32F103xE": {"flash_kb": 512, "ram_kb": 64, "arch": "Cortex-M3", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 72},
    "STM32F103C8": {"flash_kb": 64, "ram_kb": 20, "arch": "Cortex-M3", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 72},
    "STM32F401RE": {"flash_kb": 512, "ram_kb": 96, "arch": "Cortex-M4F", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 84},
    "STM32F411CE": {"flash_kb": 512, "ram_kb": 128, "arch": "Cortex-M4F", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 100},
    "STM32F407VG": {"flash_kb": 1024, "ram_kb": 192, "arch": "Cortex-M4F", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 168},
    "STM32H743ZI": {"flash_kb": 2048, "ram_kb": 1024, "arch": "Cortex-M7", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 480},
    "STM32G071RB": {"flash_kb": 128, "ram_kb": 36, "arch": "Cortex-M0+", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 64},
    "STM32G474RE": {"flash_kb": 512, "ram_kb": 128, "arch": "Cortex-M4F", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 170},

    # ── Raspberry Pi ──────────────────────────────────────
    "RP2040": {"flash_kb": 2048, "ram_kb": 264, "arch": "Cortex-M0+", "vector_addr": 0x10000000, "ram_addr": 0x20000000, "freq_mhz": 133},
    "RP2350": {"flash_kb": 4096, "ram_kb": 520, "arch": "Cortex-M33", "vector_addr": 0x10000000, "ram_addr": 0x20000000, "freq_mhz": 150},

    # ── Nordic Semiconductor (BLE / 2.4GHz) ───────────────
    "NRF52840": {"flash_kb": 1024, "ram_kb": 256, "arch": "Cortex-M4F", "vector_addr": 0x00000000, "ram_addr": 0x20000000, "freq_mhz": 64},
    "NRF52832": {"flash_kb": 512, "ram_kb": 64, "arch": "Cortex-M4F", "vector_addr": 0x00000000, "ram_addr": 0x20000000, "freq_mhz": 64},

    # ── NXP Semiconductors ────────────────────────────────
    "LPC1768": {"flash_kb": 512, "ram_kb": 64, "arch": "Cortex-M3", "vector_addr": 0x00000000, "ram_addr": 0x10000000, "freq_mhz": 100},

    # ── Microchip / Atmel SAM ─────────────────────────────
    "SAMD21G18": {"flash_kb": 256, "ram_kb": 32, "arch": "Cortex-M0+", "vector_addr": 0x00000000, "ram_addr": 0x20000000, "freq_mhz": 48},

    # ── Texas Instruments (TI) ────────────────────────────
    "MSPM0G3507": {"flash_kb": 128, "ram_kb": 32, "arch": "Cortex-M0+", "vector_addr": 0x00000000, "ram_addr": 0x20000000, "freq_mhz": 80},

    # ── Espressif (ESP32) ─────────────────────────────────
    "ESP32": {"flash_kb": 4096, "ram_kb": 520, "arch": "Xtensa LX6", "vector_addr": 0x1000, "ram_addr": 0x3FFB0000, "freq_mhz": 240},
    "ESP32-S3": {"flash_kb": 8192, "ram_kb": 512, "arch": "Xtensa LX7", "vector_addr": 0x1000, "ram_addr": 0x3FC80000, "freq_mhz": 240},
    "ESP32-C3": {"flash_kb": 4096, "ram_kb": 400, "arch": "RISC-V RV32IMC", "vector_addr": 0x00000000, "ram_addr": 0x3FC80000, "freq_mhz": 160},

    # ── Universal Generic Architecture ────────────────────
    "Generic Cortex-M": {"flash_kb": 256, "ram_kb": 64, "arch": "Cortex-M3", "vector_addr": 0x08000000, "ram_addr": 0x20000000, "freq_mhz": 72},
}'''

# Replace MCU_SPECS block
idx_specs_start = code.find('MCU_SPECS = {')
idx_specs_end = code.find('}\n\n# Embedded Project Starter Templates')
assert idx_specs_start != -1 and idx_specs_end != -1, "MCU_SPECS not found"
code = code[:idx_specs_start] + mcu_specs_new + code[idx_specs_end + 1:]

print("Replaced MCU_SPECS successfully!")

with open(target, 'w', encoding='utf-8') as f:
    f.write(code)

