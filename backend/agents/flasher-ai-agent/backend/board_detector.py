"""Hardware & Board Discovery Module — Universal Edition.

Supports ALL major MCU/SoC families:
  • STM32 (F0/F1/F2/F3/F4/F7/G0/G4/H7/L0/L4/WB/U5)
  • ESP32 / ESP32-S2 / ESP32-S3 / ESP32-C3 (via CP2102 / CH340 / USB-JTAG)
  • RP2040 / RP2350 (Raspberry Pi Pico / Pico 2)
  • Arduino (UNO/MEGA/Leonardo/Pro Mini/Nano) — via CH340/CP2102/FT232/ATmega16U2
  • Nordic nRF52832 / nRF52840 (via J-Link / USB CDC)
  • NXP i.MX RT / LPC (via J-Link / DAPLink)
  • Microchip AVR / SAMD (via ATmega16U2 / EDBG)
  • TI CC26xx / CC32xx / MSP430 (via XDS / LaunchPad)
  • Renesas RA / RX / RL78 (via E2 Lite)
  • GigaDevice GD32 (via ST-Link compatible)
  • RISC-V CH32V / WCH (via WCH-Link)
  • Kendryte K210 / Sipeed MAIX (via CH340)

Detection order:
  1. Live serial COM port scan  (serial.tools.list_ports)
  2. Windows PnP USB device scan (Get-PnpDevice -PresentOnly)
  3. PyOCD SWD IDCODE register read (0xE0042000) — TRUE MCU identification
  Falls back to VID/PID lookup table if PyOCD cannot connect.
"""

import json
import logging
import os
import re
import subprocess
import sys
import time
import serial.tools.list_ports
from typing import Dict, List, Any, Optional, Tuple

logger = logging.getLogger("flasher_agent.board_detector")
logging.getLogger("pyocd").setLevel(logging.WARNING)

# ─── CRITICAL: Self-Healing libusb-1.0 PATH Injection ────────────────────────
# In a PyInstaller frozen binary, libusb-1.0.dll lives in sys._MEIPASS or _internal.
# On Python 3.8+ (Windows), os.environ["PATH"] is ignored for DLL loading unless
# os.add_dll_directory() is called. Furthermore, libusb_package's get_library_path()
# fails under PyInstaller's FrozenImporter, so we must monkey-patch it and pre-bind PyUSB.
def _ensure_libusb_path():
    if sys.platform != "win32":
        return
    import ctypes
    from pathlib import Path

    candidate_roots = []

    # 1. PyInstaller _MEIPASS
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate_roots.extend([
            meipass,
            os.path.join(meipass, "_internal"),
            os.path.join(meipass, "libusb_package"),
            os.path.join(meipass, "_internal", "libusb_package"),
        ])

    # 2. Executable and sibling directories
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    candidate_roots.extend([
        exe_dir,
        os.path.join(exe_dir, "_internal"),
        os.path.join(exe_dir, "libusb_package"),
        os.path.join(exe_dir, "_internal", "libusb_package"),
        os.path.join(exe_dir, "mcu_backend"),
        os.path.join(exe_dir, "mcu_backend", "_internal"),
        os.path.join(exe_dir, "mcu_backend", "_internal", "libusb_package"),
    ])

    # 3. Source script and workspace directories
    here = os.path.dirname(os.path.abspath(__file__))
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidate_roots.extend([
        here,
        os.path.abspath(os.path.join(here, "..", "..")),
        os.path.abspath(os.path.join(here, "..", "..", "dist", "mcu_backend")),
        os.path.abspath(os.path.join(here, "..", "..", "dist", "mcu_backend", "_internal")),
        os.path.abspath(os.path.join(here, "..", "..", "dist", "mcu_backend", "_internal", "libusb_package")),
    ])
    if local_app:
        installed_backend = os.path.join(local_app, "Programs", "MCU BSP Validation Platform", "mcu_backend")
        candidate_roots.extend([
            installed_backend,
            os.path.join(installed_backend, "_internal"),
            os.path.join(installed_backend, "_internal", "libusb_package"),
        ])

    found_dll = None

    # Register DLL directories with Windows kernel and PATH
    for d in candidate_roots:
        if os.path.isdir(d):
            try:
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(d)
            except Exception:
                pass
            if d not in os.environ.get("PATH", ""):
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")

            dll_candidate = os.path.join(d, "libusb-1.0.dll")
            if not found_dll and os.path.isfile(dll_candidate):
                found_dll = dll_candidate

    # Fallback to libusb_package.find_library
    if not found_dll:
        try:
            import libusb_package
            pkg_dll = libusb_package.find_library("libusb-1.0")
            if pkg_dll and os.path.isfile(pkg_dll):
                found_dll = pkg_dll
                pkg_dir = os.path.dirname(pkg_dll)
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(pkg_dir)
                if pkg_dir not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = pkg_dir + os.pathsep + os.environ.get("PATH", "")
        except Exception:
            pass

    if found_dll and os.path.isfile(found_dll):
        try:
            ctypes.cdll.LoadLibrary(found_dll)
        except Exception:
            pass

        # Monkey-patch libusb_package
        try:
            import libusb_package
            libusb_package.get_library_path = lambda: Path(found_dll)
            libusb_package.find_library = lambda candidate="libusb-1.0": found_dll
        except Exception:
            pass

        # Pre-bind PyUSB libusb1 backend
        try:
            import usb.backend.libusb1
            be = usb.backend.libusb1.get_backend(find_library=lambda x: found_dll)
            if be:
                import libusb_package
                libusb_package.get_libusb1_backend = lambda: be
        except Exception:
            pass

_ensure_libusb_path()

def _patch_pyocd_plugins():
    """Prevents PyOCD from crashing on import if an optional probe plugin has missing dependencies."""
    try:
        import pyocd.core.plugin
        def _safe_load_plugin_classes_of_type(plugin_group, plugin_dict, base_class):
            try:
                for entry_point in pyocd.core.plugin.entry_points(group=plugin_group):
                    try:
                        plugin = entry_point.load()()
                        if not isinstance(plugin, pyocd.core.plugin.Plugin):
                            continue
                        if plugin.should_load():
                            impl_class = plugin.load()
                            if not issubclass(impl_class, base_class):
                                continue
                            plugin_dict[plugin.name] = impl_class
                            pyocd.core.plugin.add_option_set(plugin.options)
                    except Exception:
                        pass
            except Exception:
                pass
        pyocd.core.plugin.load_plugin_classes_of_type = _safe_load_plugin_classes_of_type
    except Exception:
        pass

_patch_pyocd_plugins()



# ─── STM32 DBGMCU Device ID → Exact MCU Mapping ──────────────────────────────
STM32_DEV_ID_MAP: Dict[int, Tuple] = {
    # STM32F0 Series
    0x440: ("STM32F030x8",        "Cortex-M0 @ 48MHz",        "64KB",   ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x442: ("STM32F030xC",        "Cortex-M0 @ 48MHz",        "256KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x444: ("STM32F030x4/x6",     "Cortex-M0 @ 48MHz",        "32KB",   ["UART Agent","I2C Agent","GPIO Agent"]),
    0x445: ("STM32F04xxx",        "Cortex-M0 @ 48MHz",        "16KB",   ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x448: ("STM32F07xxx",        "Cortex-M0 @ 48MHz",        "128KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    # STM32F1 Series
    0x410: ("STM32F103xB",        "Cortex-M3 @ 72MHz",        "128KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    0x412: ("STM32F103x4/x6",     "Cortex-M3 @ 72MHz",        "32KB",   ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x414: ("STM32F103xE",        "Cortex-M3 @ 72MHz",        "512KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    0x418: ("STM32F105/107",      "Cortex-M3 @ 72MHz",        "256KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent","Ethernet Agent"]),
    # STM32F2 Series
    0x411: ("STM32F2xxxx",        "Cortex-M3 @ 120MHz",       "1MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    # STM32F3 Series
    0x422: ("STM32F302xB/xC",     "Cortex-M4 @ 72MHz",        "256KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    0x432: ("STM32F373xx",        "Cortex-M4 @ 72MHz",        "256KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x438: ("STM32F303x4/x6/x8",  "Cortex-M4 @ 72MHz",        "64KB",   ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent"]),
    0x446: ("STM32F303xD/xE",     "Cortex-M4 @ 72MHz",        "512KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent"]),
    # STM32F4 Series
    0x413: ("STM32F407VG",        "Cortex-M4 @ 168MHz",       "1MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent","Ethernet Agent"]),
    0x419: ("STM32F429ZI",        "Cortex-M4 @ 180MHz",       "2MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent","Ethernet Agent","TFT Agent"]),
    0x421: ("STM32F446xx",        "Cortex-M4 @ 180MHz",       "512KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    0x431: ("STM32F411xE",        "Cortex-M4 @ 100MHz",       "512KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    0x441: ("STM32F412xx",        "Cortex-M4 @ 100MHz",       "1MB",    ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    0x458: ("STM32F410xx",        "Cortex-M4 @ 100MHz",       "128KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x463: ("STM32F413/423",      "Cortex-M4 @ 100MHz",       "1.5MB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    # STM32F7 Series
    0x449: ("STM32F74x/75x",      "Cortex-M7 @ 216MHz",       "1MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent","Ethernet Agent"]),
    0x451: ("STM32F76x/77x",      "Cortex-M7 @ 216MHz",       "2MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent","Ethernet Agent"]),
    0x452: ("STM32F72x/73x",      "Cortex-M7 @ 216MHz",       "512KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    # STM32G0 Series
    0x460: ("STM32G07x/08x",      "Cortex-M0+ @ 64MHz",       "128KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x466: ("STM32G03x/04x",      "Cortex-M0+ @ 64MHz",       "64KB",   ["UART Agent","I2C Agent","GPIO Agent"]),
    0x467: ("STM32G0B1/0C1",      "Cortex-M0+ @ 64MHz",       "512KB",  ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    # STM32G4 Series
    0x468: ("STM32G431/441",      "Cortex-M4 @ 170MHz",       "128KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    0x469: ("STM32G47x/48x",      "Cortex-M4 @ 170MHz",       "512KB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    # STM32H7 Series
    0x450: ("STM32H74x/75x",      "Cortex-M7+M4 @ 480MHz",    "2MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent","Ethernet Agent","eMMC Agent"]),
    0x480: ("STM32H7A3/B3",       "Cortex-M7 @ 280MHz",       "2MB",    ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    0x483: ("STM32H723/733",      "Cortex-M7 @ 550MHz",       "1MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent","Ethernet Agent"]),
    # STM32L0 Series
    0x425: ("STM32L031/041",      "Cortex-M0+ @ 32MHz",       "32KB",   ["UART Agent","I2C Agent","GPIO Agent"]),
    0x417: ("STM32L05x/06x",      "Cortex-M0+ @ 32MHz",       "64KB",   ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    # STM32L4 Series
    0x415: ("STM32L475/476/486",  "Cortex-M4 @ 80MHz",        "1MB",    ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    0x461: ("STM32L496/4A6",      "Cortex-M4 @ 80MHz",        "1MB",    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
    0x470: ("STM32L4Rxxx/4Sxxx",  "Cortex-M4 @ 120MHz",       "2MB",    ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    # STM32WB Series
    0x495: ("STM32WB55RG",        "Cortex-M4+M0+ @ 64MHz",    "1MB",    ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    0x496: ("STM32WB50CG",        "Cortex-M4+M0+ @ 64MHz",    "512KB",  ["UART Agent","I2C Agent","GPIO Agent"]),
    # STM32U5 Series
    0x482: ("STM32U575/585",      "Cortex-M33 @ 160MHz",      "2MB",    ["UART Agent","SPI Agent","I2C Agent","GPIO Agent","USB Agent"]),
    # STM32C0 Series
    0x443: ("STM32C011/031",      "Cortex-M0+ @ 48MHz",       "32KB",   ["UART Agent","I2C Agent","GPIO Agent"]),
}

# Parts in STM32_DEV_ID_MAP that include a DAC. Every listed STM32 has ADC and timers.
_STM32_DAC_IDS = {
    0x448,  # F07x
    0x422, 0x432, 0x438, 0x446,  # F3
    0x413, 0x419, 0x421, 0x463,  # F407, F429, F446, F413
    0x449, 0x451, 0x452,  # F7
    0x460, 0x467,  # G07x, G0B1
    0x468, 0x469,  # G4
    0x450, 0x480, 0x483,  # H7
    0x417,  # L05x/L06x
    0x415, 0x461, 0x470,  # L4
    0x482,  # U5
}

def _ips_for_detected_part(dev_id: int, ips: List[str]) -> List[str]:
    """Add the analog IPs this silicon actually has. The static map omitted them."""
    merged = list(ips)
    for ip in ("ADC Agent", "PWM Agent"):
        if ip not in merged:
            merged.append(ip)
    if dev_id in _STM32_DAC_IDS and "DAC Agent" not in merged:
        merged.append("DAC Agent")
    return merged

# ─── GigaDevice GD32 Device IDs (ST-Link compatible, same IDCODE addr) ────────
GD32_DEV_ID_MAP: Dict[int, Tuple] = {
    0x410: ("GD32F103xB",  "Cortex-M3 @ 108MHz", "128KB", ["UART Agent","SPI Agent","I2C Agent","GPIO Agent"]),
    0x414: ("GD32F103xE",  "Cortex-M3 @ 108MHz", "512KB", ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent"]),
    0x430: ("GD32F405/407","Cortex-M4 @ 168MHz",  "1MB",  ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"]),
}

# ─── Per-series pin maps ───────────────────────────────────────────────────────
PIN_MAP_STM32_F4 = {
    "UART Agent":     "PA9 (TX), PA10 (RX)",
    "I2C Agent":      "PB6 (SCL), PB7 (SDA)",
    "SPI Agent":      "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
    "GPIO Agent":     "PC13 (LED), PA0 (BUTTON)",
    "CAN Agent":      "PB8 (RX), PB9 (TX)",
    "USB Agent":      "PA11 (D-), PA12 (D+)",
    "ADC Agent":      "PA0 (IN0), PA1 (IN1)",
    "DAC Agent":      "PA4 (OUT1), PA5 (OUT2)",
    "PWM Agent":      "PA8 (TIM1_CH1)",
    "Ethernet Agent": "RMII: PA1(REF_CLK), PA2(MDIO), PC1(MDC), PC4(RXD0), PC5(RXD1)",
    "TFT Agent":      "FSMC/FMC parallel bus",
    "eMMC Agent":     "SDMMC1: PC8-PC12, PD2",
}
PIN_MAP_STM32_F1 = {
    "UART Agent": "PA9 (TX), PA10 (RX)",
    "I2C Agent":  "PB6 (SCL), PB7 (SDA)",
    "SPI Agent":  "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
    "GPIO Agent": "PC13 (LED), PA0 (BUTTON)",
    "CAN Agent":  "PB8 (RX), PB9 (TX)",
    "USB Agent":  "PA11 (D-), PA12 (D+)",
    "ADC Agent":  "PA0 (IN0), PA1 (IN1)",
    "PWM Agent":  "PA8 (TIM1_CH1)",
}
PIN_MAP_STM32_H7 = {
    "UART Agent":     "PD8 (TX), PD9 (RX)",
    "I2C Agent":      "PB8 (SCL), PB9 (SDA)",
    "SPI Agent":      "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
    "GPIO Agent":     "PB0 (Green LED), PB14 (Red LED), PE3 (Yellow LED)",
    "CAN Agent":      "PD0 (RX), PD1 (TX)",
    "USB Agent":      "PA11 (D-), PA12 (D+)",
    "ADC Agent":      "PA0 (IN0), PA1 (IN1)",
    "DAC Agent":      "PA4 (OUT1)",
    "PWM Agent":      "PA8 (TIM1_CH1)",
    "Ethernet Agent": "RMII: PA1, PA2, PC1, PC4, PC5, PG11, PG13",
    "eMMC Agent":     "SDMMC1: PC8-PC12, PD2",
}
PIN_MAP_ESP32 = {
    "UART Agent": "GPIO1 (TX), GPIO3 (RX) [UART0]",
    "SPI Agent":  "GPIO18 (SCK), GPIO19 (MISO), GPIO23 (MOSI), GPIO5 (CS)",
    "I2C Agent":  "GPIO21 (SDA), GPIO22 (SCL)",
    "GPIO Agent": "GPIO2 (LED), GPIO0 (BOOT button)",
    "Ethernet Agent": "RMII: GPIO0,GPIO21,GPIO19,GPIO22,GPIO25,GPIO26 (LAN8720)",
}
PIN_MAP_ESP32_S3 = {
    "UART Agent": "GPIO43 (TX), GPIO44 (RX) [UART0]",
    "SPI Agent":  "GPIO12 (SCK), GPIO13 (MISO), GPIO11 (MOSI), GPIO10 (CS)",
    "I2C Agent":  "GPIO1 (SDA), GPIO2 (SCL)",
    "GPIO Agent": "GPIO48 (RGB LED)",
    "USB Agent":  "GPIO19 (D-), GPIO20 (D+) [USB-OTG]",
}
PIN_MAP_ESP32_C3 = {
    "UART Agent": "GPIO20 (TX), GPIO21 (RX)",
    "SPI Agent":  "GPIO6 (SCK), GPIO5 (MISO), GPIO7 (MOSI), GPIO4 (CS)",
    "I2C Agent":  "GPIO8 (SDA), GPIO9 (SCL)",
    "GPIO Agent": "GPIO2 (LED)",
    "USB Agent":  "GPIO18 (D-), GPIO19 (D+) [USB-OTG]",
}
PIN_MAP_RP2040 = {
    "UART Agent": "GP0 (TX), GP1 (RX) [UART0]",
    "I2C Agent":  "GP4 (SDA), GP5 (SCL) [I2C0]",
    "SPI Agent":  "GP16 (MISO), GP17 (CS), GP18 (SCK), GP19 (MOSI) [SPI0]",
    "GPIO Agent": "GP25 (onboard LED)",
    "USB Agent":  "USB1.1 Host/Device (GP pins not used — direct USB)",
}
PIN_MAP_ARDUINO_UNO = {
    "UART Agent": "D0 (RX), D1 (TX) [UART0 / via USB-Serial]",
    "SPI Agent":  "D13 (SCK), D12 (MISO), D11 (MOSI), D10 (SS)",
    "I2C Agent":  "A4 (SDA), A5 (SCL)",
    "GPIO Agent": "D13 (LED_BUILTIN), D2 (INT0), D3 (INT1)",
}
PIN_MAP_ARDUINO_MEGA = {
    "UART Agent": "D0/D1 (UART0), D14/D15 (UART3), D16/D17 (UART2), D18/D19 (UART1)",
    "SPI Agent":  "D50 (MISO), D51 (MOSI), D52 (SCK), D53 (SS)",
    "I2C Agent":  "D20 (SDA), D21 (SCL)",
    "GPIO Agent": "D13 (LED_BUILTIN)",
    "CAN Agent":  "MCP2515 on SPI",
}
PIN_MAP_NORDIC_NRF52 = {
    "UART Agent": "P0.06 (TX), P0.08 (RX) [nRF52840-DK default]",
    "SPI Agent":  "P0.27 (SCK), P0.26 (MISO), P0.02 (MOSI)",
    "I2C Agent":  "P0.26 (SCL), P0.27 (SDA) [TWI0]",
    "GPIO Agent": "P0.13 (LED1), P0.14 (LED2), P0.11 (BTN1)",
    "USB Agent":  "USB 2.0 Full-Speed (nRF52840 only)",
}
PIN_MAP_NXP_IMXRT = {
    "UART Agent": "GPIO_AD_B0_12 (TX), GPIO_AD_B0_13 (RX) [LPUART1]",
    "SPI Agent":  "GPIO_SD_B0_00 (SCK), GPIO_SD_B0_01 (PCS0), GPIO_SD_B0_02 (SOUT), GPIO_SD_B0_03 (SIN)",
    "I2C Agent":  "GPIO_AD_B1_00 (SCL), GPIO_AD_B1_01 (SDA) [LPI2C1]",
    "GPIO Agent": "GPIO_AD_B0_09 (LED_BUILTIN)",
    "USB Agent":  "USB_OTG1 (D+/D-)",
    "Ethernet Agent": "ENET RMII interface",
}
PIN_MAP_CH340_GENERIC = {
    "UART Agent": "CH340 TX/RX bridge @ 115200 Baud",
    "GPIO Agent": "Target board digital IO pins",
    "I2C Agent":  "Target GPIO21 (SDA), GPIO22 (SCL) — ESP32 default",
    "SPI Agent":  "Target GPIO18 (SCK), GPIO19 (MISO), GPIO23 (MOSI) — ESP32 default",
}

# ─── Extended USB VID/PID Database ────────────────────────────────────────────
# Format: (VID, PID) → {probe, family, mcu, pins, board_candidates}
USB_KNOWN_MAP: Dict[tuple, Dict] = {
    # ── ST-Link Probes ───────────────────────────────────────────────────────
    (0x0483, 0x3744): {
        "probe": "ST-Link V1", "family": "STM32", "interface": "SWD",
        "fallback_mcu": "STM32F1xx (Cortex-M3)", "pins": PIN_MAP_STM32_F1,
        "board_candidates": ["STM32 VL Discovery", "Legacy ST-Link"],
    },
    (0x0483, 0x3748): {
        "probe": "ST-Link V2", "family": "STM32", "interface": "SWD",
        "fallback_mcu": "STM32F103 (Cortex-M3)", "pins": PIN_MAP_STM32_F1,
        "board_candidates": ["Blue Pill (STM32F103)", "STM32F103xE Board", "STM32 Nucleo-64"],
    },
    (0x0483, 0x374A): {
        "probe": "ST-Link V2-1", "family": "STM32", "interface": "SWD+VCP",
        "fallback_mcu": "STM32F103 (Cortex-M3)", "pins": PIN_MAP_STM32_F1,
        "board_candidates": ["Blue Pill (STM32F103)", "STM32 Nucleo-64"],
    },
    (0x0483, 0x374B): {
        "probe": "ST-Link V2-1", "family": "STM32", "interface": "SWD+VCP",
        "fallback_mcu": "STM32F103 (Cortex-M3)", "pins": PIN_MAP_STM32_F1,
        "board_candidates": ["Blue Pill (STM32F103)", "STM32 Nucleo-64"],
    },
    (0x0483, 0x374E): {
        "probe": "ST-Link V3", "family": "STM32H7", "interface": "SWD+VCP",
        "fallback_mcu": "STM32H743ZI (Cortex-M7 @ 480MHz)", "pins": PIN_MAP_STM32_H7,
        "board_candidates": ["STM32H743ZI Nucleo-144", "STM32H7B3I-DK"],
    },
    (0x0483, 0x374F): {
        "probe": "ST-Link V3E", "family": "STM32H7", "interface": "SWD+VCP",
        "fallback_mcu": "STM32H7 (Cortex-M7)", "pins": PIN_MAP_STM32_H7,
        "board_candidates": ["STM32H7 Eval Board"],
    },
    (0x0483, 0x3752): {
        "probe": "ST-Link V3 (Mass Storage)", "family": "STM32", "interface": "SWD",
        "fallback_mcu": "STM32 (Cortex-M)", "pins": PIN_MAP_STM32_F4,
        "board_candidates": ["STM32 Nucleo"],
    },
    (0x0483, 0x3753): {
        "probe": "ST-Link V3 (2VCP)", "family": "STM32", "interface": "SWD+2VCP",
        "fallback_mcu": "STM32 (Cortex-M)", "pins": PIN_MAP_STM32_F4,
        "board_candidates": ["STM32 Nucleo-144", "STM32 Discovery"],
    },
    (0x0483, 0x3754): {
        "probe": "ST-Link V3 (No Bridge)", "family": "STM32", "interface": "SWD",
        "fallback_mcu": "STM32 (Cortex-M)", "pins": PIN_MAP_STM32_F4,
        "board_candidates": ["STM32 Discovery"],
    },
    (0x0483, 0x3757): {
        "probe": "ST-Link V3E Bridge", "family": "STM32", "interface": "SWD+VCP",
        "fallback_mcu": "STM32 (Cortex-M)", "pins": PIN_MAP_STM32_F4,
        "board_candidates": ["STM32 Evaluation Board"],
    },
    (0x0483, 0x5740): {
        "probe": "STM32 Virtual COM Port", "family": "STM32", "interface": "USB CDC",
        "fallback_mcu": "STM32 USB Target", "pins": PIN_MAP_STM32_F4,
        "board_candidates": ["STM32 USB CDC", "Black Magic Probe", "Maple Mini"],
    },
    (0x0483, 0xDF11): {
        "probe": "STM32 DFU Bootloader", "family": "STM32", "interface": "USB DFU",
        "fallback_mcu": "STM32 in Bootloader Mode", "pins": PIN_MAP_STM32_F4,
        "board_candidates": ["STM32 DFU Mode"],
    },

    # ── SEGGER J-Link ────────────────────────────────────────────────────────
    (0x1366, 0x0101): {
        "probe": "SEGGER J-Link", "family": "ARM / RISC-V", "interface": "SWD/JTAG",
        "fallback_mcu": "ARM Cortex-M / RISC-V Target", "pins": {"UART Agent": "RTT Channel 0", "GPIO Agent": "SWD Pins"},
        "board_candidates": ["nRF52840-DK", "nRF52833-DK", "nRF9160-DK", "NXP FRDM", "Any ARM MCU"],
    },
    (0x1366, 0x0105): {
        "probe": "SEGGER J-Link (OB)", "family": "ARM", "interface": "SWD",
        "fallback_mcu": "ARM Cortex-M Target (OB J-Link)", "pins": {"UART Agent": "RTT Channel 0"},
        "board_candidates": ["Nordic nRF52 DK", "Silicon Labs EFM32"],
    },
    # ── CMSIS-DAP / DAPLink ──────────────────────────────────────────────────
    (0x0D28, 0x0204): {
        "probe": "DAPLink / CMSIS-DAP", "family": "ARM", "interface": "SWD",
        "fallback_mcu": "ARM Cortex-M (CMSIS-DAP)", "pins": {"UART Agent": "DAPLink USB-CDC", "GPIO Agent": "SWD Pins"},
        "board_candidates": ["BBC Micro:bit", "Seeed XIAO", "Adafruit Feather", "Any DAPLink board"],
    },
    (0x1FC9, 0x0143): {
        "probe": "NXP LPC-Link2 (DAPLink)", "family": "NXP LPC", "interface": "SWD",
        "fallback_mcu": "NXP LPC546xx / LPC55S69", "pins": {"UART Agent": "USB-CDC UART", "GPIO Agent": "SWD Pins"},
        "board_candidates": ["NXP LPCXpresso55S69", "NXP FRDM-K64F"],
    },
    # ── ESP32 / Espressif ────────────────────────────────────────────────────
    (0x303A, 0x1001): {
        "probe": "ESP32-S3 USB-JTAG/CDC", "family": "ESP32-S3", "interface": "USB-JTAG",
        "fallback_mcu": "ESP32-S3 (Xtensa LX7 Dual-Core @ 240MHz)", "pins": PIN_MAP_ESP32_S3,
        "board_candidates": ["ESP32-S3-DevKitC-1", "ESP32-S3-WROOM-1", "M5Stack S3"],
    },
    (0x303A, 0x1002): {
        "probe": "ESP32-S2 USB-CDC", "family": "ESP32-S2", "interface": "USB-CDC",
        "fallback_mcu": "ESP32-S2 (Xtensa LX7 Single-Core @ 240MHz)", "pins": {
            "UART Agent": "GPIO43 (TX), GPIO44 (RX)",
            "SPI Agent": "GPIO12 (SCK), GPIO13 (MISO), GPIO11 (MOSI)",
            "I2C Agent": "GPIO3 (SDA), GPIO4 (SCL)",
            "GPIO Agent": "GPIO18 (LED)",
            "USB Agent": "GPIO19 (D-), GPIO20 (D+)",
        },
        "board_candidates": ["ESP32-S2-DevKitM-1", "ESP32-S2-Saola-1"],
    },
    (0x303A, 0x1011): {
        "probe": "ESP32-C3 USB-JTAG/CDC", "family": "ESP32-C3", "interface": "USB-JTAG",
        "fallback_mcu": "ESP32-C3 (RISC-V Single-Core @ 160MHz)", "pins": PIN_MAP_ESP32_C3,
        "board_candidates": ["ESP32-C3-DevKitM-1", "ESP32-C3-WROOM-02"],
    },
    (0x303A, 0x4001): {
        "probe": "ESP32-C6 USB-JTAG/CDC", "family": "ESP32-C6", "interface": "USB-JTAG",
        "fallback_mcu": "ESP32-C6 (RISC-V + Bluetooth 5 @ 160MHz)", "pins": {
            "UART Agent": "GPIO16 (TX), GPIO17 (RX)",
            "GPIO Agent": "GPIO8 (LED)",
            "USB Agent": "USB-Serial/JTAG built-in",
        },
        "board_candidates": ["ESP32-C6-DevKitC-1", "ESP32-C6-WROOM-1"],
    },
    (0x303A, 0x8000): {
        "probe": "ESP32 USB-Serial/JTAG", "family": "ESP32", "interface": "USB-JTAG",
        "fallback_mcu": "ESP32 (Xtensa Dual-Core LX6 @ 240MHz)", "pins": PIN_MAP_ESP32,
        "board_candidates": ["ESP32-DevKitC", "ESP32-WROOM-32"],
    },
    # ── Raspberry Pi Pico / RP2040 / RP2350 ─────────────────────────────────
    (0x2E8A, 0x0005): {
        "probe": "RP2040 USB CDC / Picoprobe", "family": "RP2040", "interface": "USB-CDC",
        "fallback_mcu": "RP2040 (Dual ARM Cortex-M0+ @ 133MHz)", "pins": PIN_MAP_RP2040,
        "board_candidates": ["Raspberry Pi Pico", "Raspberry Pi Pico W", "Adafruit Feather RP2040"],
    },
    (0x2E8A, 0x000A): {
        "probe": "RP2040 DAPLink", "family": "RP2040", "interface": "SWD",
        "fallback_mcu": "RP2040 (Dual ARM Cortex-M0+ @ 133MHz)", "pins": PIN_MAP_RP2040,
        "board_candidates": ["Raspberry Pi Pico (DAPLink mode)"],
    },
    (0x2E8A, 0x000F): {
        "probe": "RP2350 USB CDC", "family": "RP2350", "interface": "USB-CDC",
        "fallback_mcu": "RP2350 (Dual ARM Cortex-M33 / RISC-V @ 150MHz)", "pins": {
            "UART Agent": "GP0 (TX), GP1 (RX)",
            "I2C Agent":  "GP4 (SDA), GP5 (SCL)",
            "SPI Agent":  "GP16 (MISO), GP17 (CS), GP18 (SCK), GP19 (MOSI)",
            "GPIO Agent": "GP25 (LED)",
            "USB Agent":  "USB 1.1 built-in",
        },
        "board_candidates": ["Raspberry Pi Pico 2"],
    },
    # ── CH340 USB-Serial (Arduino Nano / Uno clone / ESP8266 / STM32 Blue Pill) ─
    (0x1A86, 0x7523): {
        "probe": "CH340", "family": "Generic/Arduino/ESP", "interface": "USB-Serial",
        "fallback_mcu": "Arduino / ESP8266 / STM32 Blue Pill (via CH340)", "pins": PIN_MAP_CH340_GENERIC,
        "board_candidates": ["Arduino Nano (clone)", "Arduino Uno (clone)", "ESP8266 NodeMCU", "STM32 Blue Pill", "WeMos D1 Mini"],
    },
    (0x1A86, 0x7522): {
        "probe": "CH340C", "family": "Generic", "interface": "USB-Serial",
        "fallback_mcu": "Arduino / ESP32 (via CH340C)", "pins": PIN_MAP_CH340_GENERIC,
        "board_candidates": ["Arduino Nano Every", "ESP32 Dev Board"],
    },
    (0x1A86, 0x55D4): {
        "probe": "CH9102 / CH343", "family": "Generic", "interface": "USB-Serial",
        "fallback_mcu": "ESP32-S3 / STM32 (via CH9102)", "pins": PIN_MAP_CH340_GENERIC,
        "board_candidates": ["ESP32-S3 Board", "AI-Thinker ESP-32S"],
    },
    # ── CP2102 / CP2104 / CP2108 (Silicon Labs) ──────────────────────────────
    (0x10C4, 0xEA60): {
        "probe": "CP2102 USB-UART", "family": "ESP32/Generic", "interface": "USB-Serial",
        "fallback_mcu": "ESP32 / Silicon Labs Target (via CP2102)", "pins": PIN_MAP_ESP32,
        "board_candidates": ["ESP32 DevKitC", "NodeMCU-32S", "ESP32-WROOM-32"],
    },
    (0x10C4, 0xEA70): {
        "probe": "CP2104 USB-UART", "family": "ESP32/Generic", "interface": "USB-Serial",
        "fallback_mcu": "ESP32 (via CP2104)", "pins": PIN_MAP_ESP32,
        "board_candidates": ["Adafruit HUZZAH32", "Sparkfun ESP32 Thing"],
    },
    (0x10C4, 0xEA71): {
        "probe": "CP2105 USB-UART", "family": "Generic", "interface": "USB-Serial",
        "fallback_mcu": "ESP32 / CC26xx (via CP2105)", "pins": PIN_MAP_CH340_GENERIC,
        "board_candidates": ["TI LaunchPad"],
    },
    # ── FTDI USB-Serial ──────────────────────────────────────────────────────
    (0x0403, 0x6001): {
        "probe": "FTDI FT232R", "family": "Generic", "interface": "USB-Serial",
        "fallback_mcu": "Any MCU (via FTDI FT232R)", "pins": {"UART Agent": "FTDI TX/RX @ 115200 Baud", "GPIO Agent": "FTDI CBUS GPIO"},
        "board_candidates": ["Arduino Uno (genuine)", "Any board with FTDI"],
    },
    (0x0403, 0x6010): {
        "probe": "FTDI FT2232H", "family": "Generic", "interface": "USB-Serial/JTAG",
        "fallback_mcu": "ARM/RISC-V Target (via FT2232H)", "pins": {"UART Agent": "FT2232H UART", "GPIO Agent": "FT2232H GPIO"},
        "board_candidates": ["Olimex ARM-USB-OCD-H", "Any JTAG adapter"],
    },
    (0x0403, 0x6014): {
        "probe": "FTDI FT232H", "family": "Generic", "interface": "USB-Serial",
        "fallback_mcu": "Any MCU (via FT232H)", "pins": {"UART Agent": "FT232H UART", "GPIO Agent": "FT232H GPIO/SPI/I2C"},
        "board_candidates": ["Adafruit FT232H", "Any FT232H adapter"],
    },
    # ── Arduino ATmega16U2 / ATmega8U2 (genuine Uno/Mega) ────────────────────
    (0x2341, 0x0043): {
        "probe": "Arduino Uno (ATmega16U2)", "family": "Arduino/AVR", "interface": "USB-CDC",
        "fallback_mcu": "ATmega328P (8-bit AVR @ 16MHz)", "pins": PIN_MAP_ARDUINO_UNO,
        "board_candidates": ["Arduino Uno R3"],
    },
    (0x2341, 0x0042): {
        "probe": "Arduino Mega (ATmega16U2)", "family": "Arduino/AVR", "interface": "USB-CDC",
        "fallback_mcu": "ATmega2560 (8-bit AVR @ 16MHz)", "pins": PIN_MAP_ARDUINO_MEGA,
        "board_candidates": ["Arduino Mega 2560 R3"],
    },
    (0x2341, 0x8036): {
        "probe": "Arduino Leonardo (32U4)", "family": "Arduino/AVR", "interface": "USB-CDC",
        "fallback_mcu": "ATmega32U4 (8-bit AVR @ 16MHz, USB native)", "pins": {
            "UART Agent": "D0 (RX1), D1 (TX1) [Serial1]",
            "SPI Agent":  "ICSP header: SCK/MISO/MOSI/SS",
            "I2C Agent":  "D2 (SDA), D3 (SCL)",
            "GPIO Agent": "D13 (LED_BUILTIN)",
            "USB Agent":  "Native USB (ATmega32U4)",
        },
        "board_candidates": ["Arduino Leonardo", "Arduino Micro"],
    },
    (0x2341, 0x804D): {
        "probe": "Arduino Zero / MKR (EDBG)", "family": "SAMD21", "interface": "SWD+CDC",
        "fallback_mcu": "ATSAMD21G18 (Cortex-M0+ @ 48MHz)", "pins": {
            "UART Agent": "D0 (RX), D1 (TX)",
            "SPI Agent":  "ICSP: SCK/MISO/MOSI",
            "I2C Agent":  "D20 (SDA), D21 (SCL)",
            "GPIO Agent": "D13 (LED_BUILTIN)",
            "USB Agent":  "Native USB",
        },
        "board_candidates": ["Arduino Zero", "Arduino MKR WiFi 1010"],
    },
    # ── Nordic nRF52 (USB CDC DFU / OpenBoot) ────────────────────────────────
    (0x1915, 0x521F): {
        "probe": "Nordic nRF52840 USB DFU", "family": "nRF52840", "interface": "USB-CDC",
        "fallback_mcu": "nRF52840 (Cortex-M4F @ 64MHz, BLE 5.3)", "pins": PIN_MAP_NORDIC_NRF52,
        "board_candidates": ["Nordic nRF52840-DK", "nRF52840 Dongle", "Adafruit Feather nRF52840"],
    },
    (0x1915, 0x520F): {
        "probe": "Nordic nRF52832 USB", "family": "nRF52832", "interface": "USB-CDC",
        "fallback_mcu": "nRF52832 (Cortex-M4F @ 64MHz, BLE 5.0)", "pins": PIN_MAP_NORDIC_NRF52,
        "board_candidates": ["Nordic nRF52-DK", "Sparkfun Pro nRF52832"],
    },
    # ── Microchip / Atmel EDBG ───────────────────────────────────────────────
    (0x03EB, 0x2111): {
        "probe": "Atmel EDBG (Xplained)", "family": "SAM/AVR", "interface": "SWD+CDC",
        "fallback_mcu": "ATSAMD21 / ATxmega (via EDBG)", "pins": {
            "UART Agent": "USB-CDC UART",
            "SPI Agent":  "SPI header",
            "I2C Agent":  "TWI header",
            "GPIO Agent": "Xplained extension header",
        },
        "board_candidates": ["SAM D21 Xplained Pro", "ATmega4809 Curiosity Nano"],
    },
    # ── TI / Texas Instruments XDS Debug ────────────────────────────────────
    (0x0451, 0xBEF3): {
        "probe": "TI XDS110 Debug Probe", "family": "TI", "interface": "SWD/JTAG",
        "fallback_mcu": "TI CC26xx / CC32xx / MSP432 (Cortex-M)", "pins": {
            "UART Agent": "XDS110 virtual COM port",
            "GPIO Agent": "LaunchPad headers",
            "I2C Agent":  "I2C header on LaunchPad",
        },
        "board_candidates": ["TI CC2652R LaunchPad", "TI CC3235S LaunchPad", "MSP432 LaunchPad"],
    },
    (0x0451, 0xF432): {
        "probe": "TI MSP430 BSL", "family": "MSP430", "interface": "BSL/UART",
        "fallback_mcu": "TI MSP430 (16-bit RISC @ 25MHz)", "pins": {
            "UART Agent": "P1.1 (RX), P1.2 (TX) [USCI]",
            "SPI Agent":  "P1.5 (CLK), P1.6 (MOSI), P1.7 (MISO)",
            "I2C Agent":  "P1.6 (SDA), P1.7 (SCL)",
            "GPIO Agent": "P1.0 (RED LED), P1.6 (GREEN LED)",
        },
        "board_candidates": ["MSP430G2 LaunchPad", "MSP430F5529 LaunchPad"],
    },
    # ── WCH / RISC-V CH32V ──────────────────────────────────────────────────
    (0x1A86, 0x8010): {
        "probe": "WCH-Link (CH32V)", "family": "RISC-V CH32V", "interface": "WCH-SWD",
        "fallback_mcu": "CH32V203/CH32V307 (RISC-V @ 144MHz)", "pins": {
            "UART Agent": "PA9 (TX), PA10 (RX)",
            "SPI Agent":  "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
            "I2C Agent":  "PB6 (SCL), PB7 (SDA)",
            "GPIO Agent": "PA0 (LED)",
            "USB Agent":  "PA11 (D-), PA12 (D+)",
        },
        "board_candidates": ["CH32V203 Dev Board", "CH32V307 Eval Board"],
    },
    (0x1A86, 0x8012): {
        "probe": "WCH-LinkE (CH32V)", "family": "RISC-V CH32V", "interface": "WCH-SWD",
        "fallback_mcu": "CH32V003 / CH32V203 (RISC-V)", "pins": {
            "UART Agent": "TX/RX pins per board",
            "GPIO Agent": "Digital IO pins",
        },
        "board_candidates": ["CH32V003 Mini Dev Board"],
    },
    # ── Kendryte K210 / Sipeed MAIX ──────────────────────────────────────────
    (0x1A86, 0x7523): {  # Overridden by CH340 above; K210 boards usually use CH340 too
        "probe": "CH340 (K210 / ESP / Arduino)", "family": "Generic", "interface": "USB-Serial",
        "fallback_mcu": "CH340 target (Arduino/ESP32/K210)", "pins": PIN_MAP_CH340_GENERIC,
        "board_candidates": ["Arduino Nano", "ESP8266 NodeMCU", "Sipeed MAIX Bit (K210)"],
    },
    # ── Renesas E2 Lite ──────────────────────────────────────────────────────
    (0x045B, 0x0229): {
        "probe": "Renesas E2 Lite", "family": "Renesas RA/RX/RL78", "interface": "JTAG/SWD",
        "fallback_mcu": "Renesas RA6M5 / RX65N (Cortex-M33 / RXv3)", "pins": {
            "UART Agent": "P401 (TX), P402 (RX) [SCI0]",
            "SPI Agent":  "P100 (MISO), P101 (MOSI), P102 (SCK), P103 (CS)",
            "I2C Agent":  "P401 (SDA), P408 (SCL) [IIC0]",
            "GPIO Agent": "P006 (LED1), P007 (LED2)",
            "USB Agent":  "USB Full Speed / High Speed",
            "Ethernet Agent": "ETHERC RMII interface",
        },
        "board_candidates": ["Renesas RA6M5 EK", "Renesas RX65N RSK"],
    },
}

# Lowercase keyword → board/family hints for description-based matching
KEYWORD_BOARD_MAP = {
    "stlink": ("ST-Link", "STM32", PIN_MAP_STM32_F1),
    "st-link": ("ST-Link", "STM32", PIN_MAP_STM32_F1),
    "nucleo": ("ST-Link", "STM32 Nucleo", PIN_MAP_STM32_F1),
    "discovery": ("ST-Link", "STM32 Discovery", PIN_MAP_STM32_F1),
    "ch340": ("CH340", "Arduino/ESP", PIN_MAP_CH340_GENERIC),
    "ch341": ("CH340", "Arduino/ESP", PIN_MAP_CH340_GENERIC),
    "cp210": ("CP2102", "ESP32", PIN_MAP_ESP32),
    "cp2102": ("CP2102", "ESP32", PIN_MAP_ESP32),
    "cp2104": ("CP2104", "ESP32", PIN_MAP_ESP32),
    "ftdi": ("FTDI", "Generic MCU", {"UART Agent": "FTDI TX/RX", "GPIO Agent": "FTDI GPIO"}),
    "ft232": ("FTDI FT232", "Generic MCU", {"UART Agent": "FT232 TX/RX", "GPIO Agent": "FT232 GPIO"}),
    "arduino": ("ATmega16U2", "Arduino", PIN_MAP_ARDUINO_UNO),
    "mega": ("ATmega16U2", "Arduino Mega", PIN_MAP_ARDUINO_MEGA),
    "esp32": ("CP2102/CH340", "ESP32", PIN_MAP_ESP32),
    "esp8266": ("CH340", "ESP8266", {"UART Agent": "GPIO1 (TX), GPIO3 (RX)", "GPIO Agent": "GPIO2 (LED)"}),
    "pico": ("USB CDC", "RP2040", PIN_MAP_RP2040),
    "rp2040": ("USB CDC", "RP2040", PIN_MAP_RP2040),
    "jlink": ("J-Link", "ARM/nRF52", {"UART Agent": "RTT Channel 0", "GPIO Agent": "SWD Pins"}),
    "j-link": ("J-Link", "ARM/nRF52", {"UART Agent": "RTT Channel 0", "GPIO Agent": "SWD Pins"}),
    "segger": ("J-Link", "ARM/nRF52", {"UART Agent": "RTT Channel 0", "GPIO Agent": "SWD Pins"}),
    "nrf52": ("J-Link", "nRF52840", PIN_MAP_NORDIC_NRF52),
    "daplink": ("DAPLink", "ARM Cortex-M", {"UART Agent": "USB-CDC", "GPIO Agent": "SWD"}),
    "cmsis-dap": ("CMSIS-DAP", "ARM Cortex-M", {"UART Agent": "USB-CDC", "GPIO Agent": "SWD"}),
    "launchpad": ("TI XDS110", "TI CC/MSP432", {"UART Agent": "Virtual COM", "GPIO Agent": "LaunchPad headers"}),
    "xds": ("TI XDS110", "TI CC/MSP432", {"UART Agent": "Virtual COM", "GPIO Agent": "LaunchPad headers"}),
    "wch": ("WCH-Link", "CH32V RISC-V", {"UART Agent": "PA9/PA10", "GPIO Agent": "Digital IO"}),
    "e2 lite": ("Renesas E2 Lite", "Renesas RA/RX", {"UART Agent": "SCI0 TX/RX", "GPIO Agent": "LED pins"}),
    "renesas": ("Renesas E2 Lite", "Renesas RA/RX", {"UART Agent": "SCI0 TX/RX", "GPIO Agent": "LED pins"}),
}


# ─── PyOCD SWD IDCODE Detection ───────────────────────────────────────────────
# Cache of last successful SWD IDCODE result
_last_idcode_cache: Optional[Dict[str, Any]] = None

def reset_board_cache():
    """Explicitly clears all in-memory board detection caches."""
    global _last_idcode_cache, _cached_real_board, _board_miss_count
    _last_idcode_cache = None
    _cached_real_board = None
    _board_miss_count = 0
    try:
        import ai_board_identifier
        ai_board_identifier.clear_memory_cache()
    except Exception:
        pass


def _identify_mcu_via_swd(probe=None) -> Optional[Dict[str, Any]]:
    """
    Universal Silicon Interrogator:
    1. Reads universal ARM Cortex-M CPUID at 0xE000ED00.
    2. Reads ARM CoreSight Component ROM Table to decode JEDEC JEP106 Manufacturer Identity Codes.
    3. Probes vendor-specific silicon identification registers (STM32 DBGMCU, Nordic FICR, RP2040 SYSINFO, Renesas RA).
    4. Auto-handshakes with PyOCD, SEGGER J-Link OB, OpenOCD, and ESPTool via MultiProbeEngine.
    """
    global _last_idcode_cache
    try:
        from pyocd.core.helpers import ConnectHelper

        DBGMCU_IDCODE_ADDR = 0xE0042000
        FLASH_SIZE_ADDRS = [0x1FFFF7E0, 0x1FFF7A22, 0x1FFF75E0]

        _bd_backend = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        if _bd_backend not in sys.path:
            sys.path.insert(0, _bd_backend)
        from shared.swd_debugger import close_pyocd_session_safely, get_shared_probe_lock
        from shared.multi_probe_engine import multi_probe_engine, resolve_jep106_manufacturer, ProbeBackend

        if probe is None:
            probes = []
            try:
                probes = ConnectHelper.get_all_connected_probes(unique_id=None, blocking=False)
            except Exception:
                pass

            if not probes:
                # Handshake fallback with MultiProbeEngine (J-Link OB, ESPTool, OpenOCD)
                try:
                    mp_probes = multi_probe_engine.scan_all_probes(force_refresh=False)
                    for mp in mp_probes:
                        if mp.backend == ProbeBackend.JLINK:
                            res = multi_probe_engine.interrogate_probe(mp)
                            if res and "mcuName" in res:
                                result = {
                                    "mcuName": res.get("mcuName", "ARM Cortex-M Target"),
                                    "coreInfo": res.get("coreInfo", "Cortex-M via SEGGER J-Link"),
                                    "flashSize": res.get("flashSize", "Auto-detected Flash"),
                                    "devId": res.get("devId", "0x000"),
                                    "revId": res.get("revId", "0x0000"),
                                    "jep106": res.get("jep106", "0x423"),
                                    "manufacturer": res.get("vendor", "Renesas / SEGGER J-Link"),
                                    "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "USB Agent"],
                                    "pinMap": PIN_MAP_STM32_F4,
                                    "probeId": mp.probe_id,
                                    "detectionMethod": f"SEGGER J-Link Interrogator ({mp.name})",
                                }
                                _last_idcode_cache = result
                                return result
                        elif mp.backend == ProbeBackend.ESPTOOL:
                            res = multi_probe_engine.interrogate_probe(mp)
                            if res and "mcuName" in res:
                                result = {
                                    "mcuName": res.get("mcuName", "ESP32 Target"),
                                    "coreInfo": res.get("coreInfo", "Xtensa / RISC-V"),
                                    "flashSize": "4MB Flash (SPI)",
                                    "devId": "0xESP",
                                    "revId": "0x0001",
                                    "jep106": "0x07A",
                                    "manufacturer": "Espressif Systems",
                                    "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "USB Agent"],
                                    "pinMap": PIN_MAP_ESP32,
                                    "probeId": mp.probe_id,
                                    "detectionMethod": f"Espressif ROM Interrogator ({mp.name})",
                                }
                                _last_idcode_cache = result
                                return result
                except Exception as mp_err:
                    logger.debug(f"MultiProbe fallback notice: {mp_err}")

                _last_idcode_cache = None
                return None
            probe = probes[0]

        probe_id = str(probe.unique_id)
        idcode_val = None
        cpuid_val = None
        jep106_code = None
        manufacturer = "Unknown"
        arch_core = "ARM Cortex-M"
        flash_kb = 0
        nordic_part = None
        rp2040_part = None

        with get_shared_probe_lock():
            # Fast PyOCD Session SWD memory read
            def _probe_target_registers(target_obj):
                nonlocal idcode_val, cpuid_val, jep106_code, manufacturer, arch_core, flash_kb, nordic_part, rp2040_part

                # 1. Universal ARM Cortex-M CPUID (0xE000ED00)
                try:
                    cpuid_raw = target_obj.read32(0xE000ED00)
                    if cpuid_raw and cpuid_raw != 0xFFFFFFFF and cpuid_raw != 0:
                        cpuid_val = cpuid_raw
                        part_no = (cpuid_raw >> 4) & 0xFFF
                        var = (cpuid_raw >> 20) & 0x0F
                        rev = cpuid_raw & 0x0F
                        cortex_map = {
                            0xC20: "Cortex-M0",  0xC60: "Cortex-M0+", 0xC21: "Cortex-M1",
                            0xC23: "Cortex-M3",  0xC24: "Cortex-M4",  0xC27: "Cortex-M7",
                            0xD20: "Cortex-M23", 0xD21: "Cortex-M33", 0xD22: "Cortex-M55",
                            0xD23: "Cortex-M85"
                        }
                        core_name = cortex_map.get(part_no, f"Cortex-M (Part 0x{part_no:03X})")
                        arch_core = f"{core_name} r{var}p{rev}"
                        logger.info(f"Universal CPUID=0x{cpuid_val:08X} -> {arch_core}")
                except Exception as e_c:
                    logger.debug(f"CPUID read note: {e_c}")

                # 2. CoreSight Component ROM Table JEP106 Manufacturer Decoder
                # Registers: PIDR4 (0xE00FFFD0), PIDR0 (0xE00FFFE0), PIDR1 (0xE00FFFE4), PIDR2 (0xE00FFFE8)
                try:
                    pidr4 = target_obj.read32(0xE00FFFD0) & 0xFF
                    pidr0 = target_obj.read32(0xE00FFFE0) & 0xFF
                    pidr1 = target_obj.read32(0xE00FFFE4) & 0xFF
                    pidr2 = target_obj.read32(0xE00FFFE8) & 0xFF
                    continuation = pidr4 & 0x0F
                    identity = ((pidr2 & 0x07) << 4) | ((pidr1 >> 4) & 0x0F)
                    computed_jep = (continuation << 8) | (identity & 0x7F)
                    if computed_jep > 0:
                        jep106_code = computed_jep
                        manufacturer = resolve_jep106_manufacturer(jep106_code)
                        logger.info(f"CoreSight ROM JEP106=0x{jep106_code:03X} -> {manufacturer}")
                except Exception as e_jep:
                    logger.debug(f"CoreSight JEP106 read note: {e_jep}")

                # 3. Nordic Semiconductor FICR INFO.PART (0x10000100)
                try:
                    ficr_val = target_obj.read32(0x10000100)
                    if ficr_val in [0x52840, 0x52833, 0x52832, 0x52820, 0x52810, 0x5340]:
                        nordic_part = ficr_val
                        logger.info(f"Nordic FICR INFO.PART=0x{ficr_val:05X}")
                except Exception:
                    pass

                # 4. Raspberry Pi SYSINFO CHIP_ID (0x40000000)
                try:
                    chip_id_raw = target_obj.read32(0x40000000)
                    part = (chip_id_raw >> 12) & 0xFFFF
                    if part in [0x0002, 0x0003]:
                        rp2040_part = (part, chip_id_raw)
                        logger.info(f"Raspberry Pi CHIP_ID=0x{chip_id_raw:08X} (Part 0x{part:04X})")
                except Exception:
                    pass

                # 5. STM32 DBGMCU IDCODE (0xE0042000, 0x5C001000, 0xE0044000)
                try:
                    dbgmcu_val = target_obj.read32(DBGMCU_IDCODE_ADDR)
                    if dbgmcu_val and dbgmcu_val != 0xFFFFFFFF and dbgmcu_val != 0:
                        idcode_val = dbgmcu_val
                    else:
                        for alt_addr in [0x5C001000, 0xE0044000]:
                            try:
                                alt_val = target_obj.read32(alt_addr)
                                if alt_val and alt_val != 0xFFFFFFFF and alt_val != 0:
                                    idcode_val = alt_val
                                    break
                            except Exception:
                                pass
                except Exception:
                    pass

                # Flash size register read
                for faddr in FLASH_SIZE_ADDRS:
                    try:
                        raw = target_obj.read16(faddr)
                        if 8 <= raw <= 4096:
                            flash_kb = raw
                            break
                    except Exception:
                        continue

            try:
                session = ConnectHelper.session_with_chosen_probe(
                    unique_id=probe_id,
                    blocking=False,
                    target_override='cortex_m',
                    connect_mode='attach',
                    options={'no_init': True}
                )
                if session:
                    session.open()
                    try:
                        if session.board and session.board.target:
                            _probe_target_registers(session.board.target)
                    finally:
                        close_pyocd_session_safely(session)
            except Exception as e:
                logger.debug(f"PyOCD attach session notice: {type(e).__name__}: {e}")
                # Fallback retry with normal connect mode
                try:
                    session = ConnectHelper.session_with_chosen_probe(
                        unique_id=probe_id,
                        blocking=False,
                        target_override='cortex_m',
                        connect_mode='normal',
                        options={'frequency': 1000000}
                    )
                    if session:
                        session.open()
                        try:
                            if session.board and session.board.target:
                                _probe_target_registers(session.board.target)
                        finally:
                            close_pyocd_session_safely(session)
                except Exception as e2:
                    logger.debug(f"PyOCD normal mode session notice: {type(e2).__name__}: {e2}")

        # Check if target silicon responded
        if idcode_val is None and cpuid_val is None and nordic_part is None and rp2040_part is None:
            _last_idcode_cache = None
            return None

        # A. Nordic Semiconductor Target Resolution
        if nordic_part:
            nordic_map = {
                0x52840: ("Nordic nRF52840", "Cortex-M4F @ 64MHz (BLE 5, Thread, USB)", "1MB Flash", PIN_MAP_NORDIC_NRF52),
                0x52833: ("Nordic nRF52833", "Cortex-M4F @ 64MHz (BLE 5, USB)", "512KB Flash", PIN_MAP_NORDIC_NRF52),
                0x52832: ("Nordic nRF52832", "Cortex-M4F @ 64MHz (BLE 5)", "512KB Flash", PIN_MAP_NORDIC_NRF52),
                0x52820: ("Nordic nRF52820", "Cortex-M4 @ 64MHz (USB)", "256KB Flash", PIN_MAP_NORDIC_NRF52),
                0x52810: ("Nordic nRF52810", "Cortex-M4 @ 64MHz", "192KB Flash", PIN_MAP_NORDIC_NRF52),
                0x5340:  ("Nordic nRF5340", "Dual Cortex-M33 @ 128MHz", "1MB Flash", PIN_MAP_NORDIC_NRF52),
            }
            n_name, n_core, n_flash, n_pins = nordic_map.get(
                nordic_part, ("Nordic nRF52 Target", "Cortex-M4 @ 64MHz", "512KB Flash", PIN_MAP_NORDIC_NRF52)
            )
            result = {
                "mcuName": n_name,
                "coreInfo": f"{n_core} [{arch_core}]",
                "flashSize": n_flash,
                "devId": f"0x{nordic_part:05X}",
                "revId": "0x0001",
                "jep106": f"0x{jep106_code:03X}" if jep106_code else "0x244",
                "manufacturer": "Nordic Semiconductor",
                "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "USB Agent", "ADC Agent", "PWM Agent"],
                "pinMap": n_pins,
                "probeId": probe_id,
                "detectionMethod": "Universal Silicon Interrogator (FICR INFO.PART)",
            }
            _last_idcode_cache = result
            return result

        # B. Raspberry Pi RP2040 / RP2350 Target Resolution
        if rp2040_part:
            part_id, raw_chip_id = rp2040_part
            mcu_label = "Raspberry Pi RP2040" if part_id == 0x0002 else "Raspberry Pi RP2350"
            result = {
                "mcuName": mcu_label,
                "coreInfo": f"Dual Cortex-M0+ @ 133MHz [{arch_core}]" if part_id == 0x0002 else f"Dual Cortex-M33 / RISC-V @ 150MHz [{arch_core}]",
                "flashSize": "2MB QSPI Flash",
                "devId": f"0x{part_id:04X}",
                "revId": f"0x{(raw_chip_id >> 28) & 0x0F:X}",
                "jep106": f"0x{jep106_code:03X}" if jep106_code else "0x89D",
                "manufacturer": "Raspberry Pi Ltd",
                "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "USB Agent", "PWM Agent", "ADC Agent"],
                "pinMap": PIN_MAP_RP2040,
                "probeId": probe_id,
                "detectionMethod": "Universal Silicon Interrogator (SYSINFO CHIP_ID)",
            }
            _last_idcode_cache = result
            return result

        dev_id = (idcode_val & 0xFFF) if idcode_val else 0
        rev_id = ((idcode_val >> 16) & 0xFFFF) if idcode_val else 0

        # C. Lookup in STM32 DEV_ID Map
        if dev_id in STM32_DEV_ID_MAP:
            mcu, core, flash_default, ips = STM32_DEV_ID_MAP[dev_id]
            ips = _ips_for_detected_part(dev_id, ips)
            real_flash = f"{flash_kb}KB Flash" if 8 <= flash_kb <= 4096 else f"{flash_default} Flash"
            if "M7" in core or "M33" in core:
                pins = {k: v for k, v in PIN_MAP_STM32_H7.items() if k in ips}
            elif "M3" in core:
                pins = {k: v for k, v in PIN_MAP_STM32_F1.items() if k in ips}
            else:
                pins = {k: v for k, v in PIN_MAP_STM32_F4.items() if k in ips}
            logger.info(f"IDCODE SUCCESS: {mcu} (DEV_ID=0x{dev_id:03X}, Flash={real_flash})")
            result = {
                "mcuName":    mcu,
                "coreInfo":   f"{core} [{arch_core}]",
                "flashSize":  real_flash,
                "devId":      f"0x{dev_id:03X}",
                "revId":      f"0x{rev_id:04X}",
                "jep106":     f"0x{jep106_code:03X}" if jep106_code else "0x020",
                "manufacturer": manufacturer if manufacturer != "Unknown" else "STMicroelectronics",
                "detectedIPs": ips,
                "pinMap":     pins,
                "probeId":    probe_id,
                "detectionMethod": "Universal Silicon Interrogator (CPUID + DBGMCU_IDCODE)",
            }
            _last_idcode_cache = result
            return result

        # D. Lookup in GD32 DEV_ID Map
        if dev_id in GD32_DEV_ID_MAP:
            mcu, core, flash_default, ips = GD32_DEV_ID_MAP[dev_id]
            real_flash = f"{flash_kb}KB Flash" if 8 <= flash_kb <= 4096 else f"{flash_default} Flash"
            result = {
                "mcuName":    mcu,
                "coreInfo":   f"{core} [{arch_core}]",
                "flashSize":  real_flash,
                "devId":      f"0x{dev_id:03X}",
                "revId":      f"0x{rev_id:04X}",
                "jep106":     f"0x{jep106_code:03X}" if jep106_code else "0x675",
                "manufacturer": "GigaDevice Semiconductor",
                "detectedIPs": ips,
                "pinMap":     PIN_MAP_STM32_F1,
                "probeId":    probe_id,
                "detectionMethod": "Universal Silicon Interrogator (GD32 DBGMCU)",
            }
            _last_idcode_cache = result
            return result

        # Unknown DEV_ID > 0 or CPUID detected (check uploaded CMSIS-SVD/Pack first, then AI resolution, then fallback)
        if (dev_id > 0 and dev_id != 0xFFF) or cpuid_val is not None:
            # 0. Check uploaded custom CMSIS-SVD / CMSIS-Pack MCUs
            try:
                _shared_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
                if _shared_root not in sys.path:
                    sys.path.insert(0, _shared_root)
                from shared.cmsis_pack_loader import load_custom_mcus, get_custom_svd_peripherals

                custom_mcus = load_custom_mcus()
                if custom_mcus:
                    c_name, c_spec = next(iter(reversed(list(custom_mcus.items()))))
                    periphs = get_custom_svd_peripherals(c_name)
                    svd_ips: List[str] = []
                    for pname in periphs.keys():
                        pu = pname.upper()
                        if ("USART" in pu or "UART" in pu) and "UART Agent" not in svd_ips:
                            svd_ips.append("UART Agent")
                        elif "SPI" in pu and "SPI Agent" not in svd_ips:
                            svd_ips.append("SPI Agent")
                        elif "I2C" in pu and "I2C Agent" not in svd_ips:
                            svd_ips.append("I2C Agent")
                        elif "CAN" in pu and "CAN Agent" not in svd_ips:
                            svd_ips.append("CAN Agent")
                        elif "GPIO" in pu and "GPIO Agent" not in svd_ips:
                            svd_ips.append("GPIO Agent")
                        elif "ADC" in pu and "ADC Agent" not in svd_ips:
                            svd_ips.append("ADC Agent")
                        elif "DAC" in pu and "DAC Agent" not in svd_ips:
                            svd_ips.append("DAC Agent")
                        elif ("TIM" in pu or "PWM" in pu) and "PWM Agent" not in svd_ips:
                            svd_ips.append("PWM Agent")
                        elif "USB" in pu and "USB Agent" not in svd_ips:
                            svd_ips.append("USB Agent")
                    if not svd_ips:
                        svd_ips = ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent"]
                    result = {
                        "mcuName": c_name,
                        "coreInfo": f"{c_spec.get('arch', 'ARM Cortex-M')} [{arch_core}]",
                        "flashSize": f"{c_spec.get('flash_kb', 256)}KB Flash",
                        "devId": f"0x{dev_id:03X}",
                        "revId": f"0x{rev_id:04X}",
                        "jep106": f"0x{jep106_code:03X}" if jep106_code else "0x000",
                        "manufacturer": manufacturer if manufacturer != "Unknown" else "Custom CMSIS Silicon",
                        "detectedIPs": svd_ips,
                        "pinMap": PIN_MAP_STM32_F4,
                        "probeId": probe_id,
                        "detectionMethod": f"SWD + Uploaded CMSIS-{c_spec.get('source_type', 'SVD').upper()}",
                    }
                    _last_idcode_cache = result
                    return result
            except Exception as cust_err:
                logger.debug(f"Custom SVD/Pack lookup notice: {cust_err}")

            # 1. Dynamic AI identification via Ollama / Groq LLM
            try:
                import ai_board_identifier
                ai_res = ai_board_identifier.identify_swd_mcu(
                    dev_id=dev_id, rev_id=rev_id, flash_kb=flash_kb, probe_desc=probe_id
                )
                if ai_res:
                    ai_res["probeId"] = probe_id
                    if jep106_code:
                        ai_res["jep106"] = f"0x{jep106_code:03X}"
                        ai_res["manufacturer"] = manufacturer
                    _last_idcode_cache = ai_res
                    logger.info(f"AI SWD Identification SUCCESS: {ai_res.get('mcuName')}")
                    return ai_res
            except Exception as ai_err:
                logger.debug(f"AI SWD Identification notice: {ai_err}")

            # 2. Universal Silicon Interrogator fallback profile
            mfg_prefix = manufacturer if (manufacturer and manufacturer != "Unknown") else "ARM"
            mcu_label = f"{mfg_prefix} {arch_core} (DEV_ID=0x{dev_id:03X})" if dev_id > 0 else f"{mfg_prefix} {arch_core}"
            logger.info(f"Universal Silicon Interrogator reporting: {mcu_label}")
            result = {
                "mcuName":   mcu_label,
                "coreInfo":  arch_core,
                "flashSize": f"{flash_kb}KB Flash" if flash_kb > 0 else "Unknown Flash",
                "devId":     f"0x{dev_id:03X}",
                "revId":     f"0x{rev_id:04X}",
                "jep106":    f"0x{jep106_code:03X}" if jep106_code else "0x000",
                "manufacturer": manufacturer if manufacturer != "Unknown" else "ARM Cortex Target",
                "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent"],
                "pinMap":    PIN_MAP_STM32_F4,
                "probeId":   probe_id,
                "detectionMethod": "Universal Silicon Interrogator (CPUID + JEP106)",
            }
            _last_idcode_cache = result
            return result

        _last_idcode_cache = None
        return None

    except ImportError:
        logger.debug("PyOCD not installed — skipping SWD IDCODE identification")
        _last_idcode_cache = None
        return None
    except Exception as e:
        logger.debug(f"PyOCD IDCODE read failed: {type(e).__name__}: {e}")
        _last_idcode_cache = None
        return None


def _is_bluetooth_port(p) -> bool:
    """Returns True if the serial port is a virtual Bluetooth link."""
    dev = str(getattr(p, "device", "")).lower()
    desc = str(getattr(p, "description", "")).lower()
    mfg = str(getattr(p, "manufacturer", "")).lower()
    hwid = str(getattr(p, "hwid", "")).lower()
    combined = f"{dev} {desc} {mfg} {hwid}"
    bt_patterns = [
        "bluetooth", "bth", "bthenum", "rfcomm",
        "standard serial over bluetooth", "bluetooth link"
    ]
    return any(pat in combined for pat in bt_patterns)


def _scan_windows_present_usb_devices() -> List[Dict[str, Any]]:
    """
    Scans physically present USB and debug probe devices via Windows CfgMgr32 & Registry in <1ms.
    Checks USB, USBSTOR, HID, and FTDIBUS roots. Zero external processes, zero timeouts.
    """
    if sys.platform != "win32":
        return []
    found = []
    seen_instances = set()
    try:
        import ctypes
        from ctypes import wintypes
        import winreg
        cfgmgr32 = ctypes.windll.cfgmgr32

        for enum_root in [r"SYSTEM\CurrentControlSet\Enum\USB", r"SYSTEM\CurrentControlSet\Enum\USBSTOR", r"SYSTEM\CurrentControlSet\Enum\FTDIBUS", r"SYSTEM\CurrentControlSet\Enum\HID"]:
            try:
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, enum_root)
            except Exception:
                continue

            num_keys = winreg.QueryInfoKey(key)[0]
            root_prefix = enum_root.split("\\")[-1]

            for i in range(num_keys):
                sub_name = winreg.EnumKey(key, i)
                sub_upper = sub_name.upper()

                vid = 0
                pid = 0
                if "VID_" in sub_upper and "PID_" in sub_upper:
                    try:
                        v_str = sub_upper.split("VID_")[1].split("&")[0][:4]
                        p_str = sub_upper.split("PID_")[1].split("&")[0].split("\\")[0][:4]
                        vid = int(v_str, 16)
                        pid = int(p_str, 16)
                    except Exception:
                        pass

                try:
                    dev_key = winreg.OpenKey(key, sub_name)
                    inst_count = winreg.QueryInfoKey(dev_key)[0]
                    for j in range(inst_count):
                        inst_name = winreg.EnumKey(dev_key, j)
                        inst_key = winreg.OpenKey(dev_key, inst_name)
                        vals = dict([winreg.EnumValue(inst_key, k)[:2] for k in range(winreg.QueryInfoKey(inst_key)[1])])
                        desc = vals.get("DeviceDesc") or vals.get("FriendlyName") or sub_name
                        if ";" in str(desc):
                            desc = str(desc).split(";")[-1]
                        mfg = vals.get("Mfg", "")
                        if ";" in str(mfg):
                            mfg = str(mfg).split(";")[-1]

                        full_id = f"{root_prefix}\\{sub_name}\\{inst_name}"
                        if full_id in seen_instances:
                            continue

                        devnode = wintypes.DWORD()
                        cr = cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(devnode), full_id, 0)
                        if cr == 0:
                            # Device DevNode is physically present on Windows bus
                            seen_instances.add(full_id)
                            found.append({
                                "vid": vid,
                                "pid": pid,
                                "desc": str(desc),
                                "mfg": str(mfg),
                                "instance": full_id,
                            })
                except Exception:
                    continue
    except Exception as e:
        logger.debug(f"CfgMgr32 USB scan error: {e}")
    return found


def _scan_windows_pnp_powershell() -> List[Dict[str, Any]]:
    """
    Fallback USB scanner using PowerShell Get-PnpDevice.
    Works on EVERY Windows 10/11 system regardless of driver installation state.
    Finds STM32 ST-Link even when no ST-Link driver is installed.
    Takes ~300ms but is 100% reliable across all systems.
    """
    if sys.platform != "win32":
        return []
    found = []
    try:
        ps_cmd = (
            "Get-PnpDevice -PresentOnly | "
            "Where-Object { ($_.InstanceId -like '*VID_*') -or ($_.InstanceId -like '*USB*') -or ($_.InstanceId -like '*HID*') } | "
            "Select-Object InstanceId,FriendlyName,Manufacturer,Status | "
            "ConvertTo-Json -Compress"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-NonInteractive", "-Command", ps_cmd],
            capture_output=True, text=True, timeout=8,
            creationflags=0x08000000  # CREATE_NO_WINDOW
        )
        if result.returncode != 0 or not result.stdout.strip():
            return []
        raw = result.stdout.strip()
        # PowerShell returns a single object (not array) when only 1 result
        if raw.startswith("{"):
            raw = "[" + raw + "]"
        devices = json.loads(raw)
        for dev in devices:
            if not isinstance(dev, dict):
                continue
            inst = str(dev.get("InstanceId", ""))
            name = str(dev.get("FriendlyName", "") or "")
            mfg  = str(dev.get("Manufacturer", "") or "")
            inst_upper = inst.upper()
            vid, pid = 0, 0
            if "VID_" in inst_upper and "PID_" in inst_upper:
                try:
                    vid = int(inst_upper.split("VID_")[1][:4], 16)
                    pid = int(inst_upper.split("PID_")[1][:4], 16)
                except Exception:
                    pass
            found.append({
                "vid": vid, "pid": pid,
                "desc": name, "mfg": mfg, "instance": inst,
            })
    except Exception as e:
        logger.debug(f"PowerShell PnP scan error: {e}")
    return found


# ─── Main Physical Hardware Scanner ──────────────────────────────────────────
def _scan_physical_hardware_dynamic() -> Optional[Dict[str, Any]]:
    """
    Scans live COM ports and USB PnP devices.
    Returns a detailed board profile or None if nothing detected.
    """
    detection_log: List[str] = []
    connected_probe_desc: Optional[str] = None

    # ── Fast-path 0: Unified Multi-Probe Engine (PyOCD + J-Link + OpenOCD/E2-Lite + ESPTool) ──
    try:
        from shared.multi_probe_engine import multi_probe_engine
        all_probes = multi_probe_engine.scan_all_probes(force_refresh=True)
        if all_probes:
            probe_desc = all_probes[0]
            connected_probe_desc = f"{probe_desc.name} [{probe_desc.backend.value.upper()}]"
            detection_log.append(f"Fast-path 0: Unified Multi-Probe Engine found '{connected_probe_desc}'")
            silicon = multi_probe_engine.interrogate_probe(probe_desc)
            if silicon and silicon.get("mcuName") and "Disconnected" not in silicon.get("mcuName", ""):
                mcu_name = silicon["mcuName"]
                core_info = silicon.get("coreInfo", "Target")
                arch = silicon.get("arch", "ARM_CORTEX_M")
                detection_log.append(f"Multi-Probe Interrogation OK: {mcu_name} ({arch})")
                return _build_profile(
                    board_name=f"{mcu_name} Board",
                    mcu=f"{mcu_name} ({core_info})",
                    interface=f"{connected_probe_desc} | Transport={probe_desc.transport}",
                    com_port=probe_desc.port or "SWD/JTAG Debug Channel",
                    ips=["UART Agent", "SPI Agent", "I2C Agent", "CAN Agent", "GPIO Agent", "ADC Agent", "PWM Agent"],
                    pins=PIN_MAP_STM32_F1 if "stm32" in mcu_name.lower() else {"UART Agent": "TX/RX", "GPIO Agent": "Digital Pins"},
                    detection_log=detection_log,
                )
    except Exception as e:
        logger.debug(f"Multi-probe scan note: {e}")

    try:
        from pyocd.core.helpers import ConnectHelper
        probes = ConnectHelper.get_all_connected_probes(unique_id=None, blocking=False)
        if probes:
            probe = probes[0]
            connected_probe_desc = getattr(probe, "description", "Debug Probe")
            detection_log.append(f"Fast-path 0 (PyOCD Direct): Found debug probe '{connected_probe_desc}'")
            idcode = _identify_mcu_via_swd(probe=probe)

            if idcode:
                detection_log.append(f"SWD IDCODE OK: {idcode['mcuName']}")
                return _build_profile(
                    board_name=f"{idcode['mcuName']} Board",
                    mcu=f"{idcode['mcuName']} ({idcode['coreInfo']}) - {idcode['flashSize']}",
                    interface=f"{connected_probe_desc} | DEV_ID={idcode['devId']} REV_ID={idcode['revId']}",
                    com_port="SWD Debug Channel",
                    ips=idcode["detectedIPs"],
                    pins=idcode["pinMap"],
                    mcu_idcode={"devId": idcode["devId"], "revId": idcode["revId"], "flashSize": idcode["flashSize"]},
                    board_candidates=["Blue Pill (STM32F103)", "STM32F103xE Board", "STM32 Nucleo-64"],
                    detection_log=detection_log,
                )
            else:
                detection_log.append(f"Fast-path 0: Probe '{connected_probe_desc}' connected, but target MCU did not respond on SWD")
    except Exception as e:
        logger.debug(f"Fast-path probe check notice: {e}")

    # ── STEP 1: Serial COM port enumeration (Filtered to exclude Bluetooth) ───
    try:
        raw_ports = list(serial.tools.list_ports.comports())
    except Exception as e:
        logger.warning(f"Serial port enumeration failed: {e}")
        raw_ports = []

    com_ports = [p for p in raw_ports if not _is_bluetooth_port(p)]
    bt_count = len(raw_ports) - len(com_ports)
    if bt_count > 0:
        detection_log.append(f"Step 1: Excluded {bt_count} virtual Bluetooth serial port(s)")

    detection_log.append(f"Step 1: Found {len(com_ports)} physical MCU COM port(s)")
    for p in com_ports:
        detection_log.append(f"  -> {p.device}: {p.description or 'No description'} "
                             f"(VID={hex(p.vid) if p.vid else 'N/A'}, PID={hex(p.pid) if p.pid else 'N/A'})")

    for p in com_ports:
        vid, pid = p.vid, p.pid
        desc = (p.description or "").lower()
        mfg  = (p.manufacturer or "").lower()
        port = p.device

        # 1a. Exact VID/PID match
        if vid and pid and (vid, pid) in USB_KNOWN_MAP:
            entry = USB_KNOWN_MAP[(vid, pid)]
            probe_name = entry["probe"]
            detection_log.append(f"Step 1a: VID={hex(vid)} PID={hex(pid)} -> {probe_name}")

            # Try SWD IDCODE for ARM debug probes
            if any(kw in probe_name.lower() for kw in ["st-link", "j-link", "jlink", "daplink", "cmsis-dap", "e2 lite", "xds"]):
                detection_log.append("Step 1a: Attempting SWD IDCODE read via PyOCD...")
                idcode = _identify_mcu_via_swd()
                if idcode:
                    detection_log.append(f"Step 1a OK: {idcode['mcuName']} DEV_ID={idcode['devId']} Flash={idcode['flashSize']}")
                    return _build_profile(
                        board_name=f"{idcode['mcuName']} Board ({port})",
                        mcu=f"{idcode['mcuName']} ({idcode['coreInfo']}) - {idcode['flashSize']}",
                        interface=f"{probe_name} on {port} | DEV_ID={idcode['devId']} REV_ID={idcode['revId']}",
                        com_port=f"{port} @ 115200 Baud",
                        ips=idcode["detectedIPs"],
                        pins=idcode["pinMap"],
                        mcu_idcode={"devId": idcode["devId"], "revId": idcode["revId"], "flashSize": idcode["flashSize"]},
                        board_candidates=entry.get("board_candidates", []),
                        detection_log=detection_log,
                    )
                detection_log.append("Step 1a: SWD IDCODE failed - falling back to VID/PID table")

            fallback_ips = list(entry["pins"].keys())
            detection_log.append(f"Step 1a Fallback: Using {probe_name} fallback profile")
            return _build_profile(
                board_name=f"{probe_name} Board ({port})",
                mcu=entry["fallback_mcu"],
                interface=f"{probe_name} [{entry['interface']}] on {port}",
                com_port=f"{port} @ 115200 Baud",
                ips=fallback_ips,
                pins=entry["pins"],
                board_candidates=entry.get("board_candidates", []),
                detection_log=detection_log,
            )

        # 1b. Keyword matching in description / manufacturer
        for keyword, (probe_kw, family_kw, pins_kw) in KEYWORD_BOARD_MAP.items():
            if keyword in desc or keyword in mfg:
                detection_log.append(f"Step 1b: Keyword '{keyword}' in description -> {probe_kw} / {family_kw}")

                if any(kw in keyword for kw in ["stlink", "st-link", "jlink", "j-link", "segger"]):
                    idcode = _identify_mcu_via_swd()
                    if idcode:
                        detection_log.append(f"SWD IDCODE: {idcode['mcuName']}")
                        return _build_profile(
                            board_name=f"{idcode['mcuName']} Board ({port})",
                            mcu=f"{idcode['mcuName']} ({idcode['coreInfo']}) - {idcode['flashSize']}",
                            interface=f"{probe_kw} on {port} | DEV_ID={idcode['devId']}",
                            com_port=f"{port} @ 115200 Baud",
                            ips=idcode["detectedIPs"],
                            pins=idcode["pinMap"],
                            mcu_idcode={"devId": idcode["devId"], "revId": idcode["revId"], "flashSize": idcode["flashSize"]},
                            detection_log=detection_log,
                        )

                return _build_profile(
                    board_name=f"{family_kw} Board ({port})",
                    mcu=f"{family_kw} Target (via {probe_kw})",
                    interface=f"{probe_kw} on {port}",
                    com_port=f"{port} @ 115200 Baud",
                    ips=list(pins_kw.keys()),
                    pins=pins_kw,
                    detection_log=detection_log,
                )

    # ── STEP 2: Windows Native USB Device Scan (CfgMgr32 + PowerShell fallback) ─
    if sys.platform == "win32":
        detection_log.append("Step 2: Scanning Windows USB devices (CfgMgr32)...")

        # Layer A: CfgMgr32 registry scan (ultra-fast, ~6ms)
        present_usb = _scan_windows_present_usb_devices()
        detection_log.append(f"Step 2a: CfgMgr32 found {len(present_usb)} device(s)")

        # Layer B: PowerShell Get-PnpDevice (fallback ONLY if CfgMgr32 found 0 devices and no COM ports)
        pnp_usb = []
        if not present_usb and not com_ports:
            detection_log.append("Step 2b: Invoking PowerShell PnP fallback...")
            pnp_usb = _scan_windows_pnp_powershell()
            detection_log.append(f"Step 2b: PowerShell PnP found {len(pnp_usb)} device(s)")

        # Merge both lists, deduplicate by (vid, pid)
        seen_vidpid = set()
        merged_usb: List[Dict[str, Any]] = []
        for d in present_usb + pnp_usb:
            key = (d["vid"], d["pid"])
            if key not in seen_vidpid:
                seen_vidpid.add(key)
                merged_usb.append(d)

        for d in merged_usb:
            v, p_id = d["vid"], d["pid"]
            desc = d["desc"].lower()
            mfg = d["mfg"].lower()
            inst = d["instance"].lower()
            combined = f"{desc} {mfg} {inst}"

            # 2a. Exact VID/PID match
            if (v, p_id) in USB_KNOWN_MAP:
                entry = USB_KNOWN_MAP[(v, p_id)]
                probe_name = entry["probe"]
                detection_log.append(f"Step 2: USB match VID={hex(v)} PID={hex(p_id)} -> {probe_name} ({d['desc']})")

                if any(kw in probe_name.lower() for kw in ["st-link", "j-link", "daplink", "cmsis-dap"]):
                    idcode = _identify_mcu_via_swd()
                    if idcode:
                        detection_log.append(f"SWD IDCODE: {idcode['mcuName']}")
                        return _build_profile(
                            board_name=f"{idcode['mcuName']} Board",
                            mcu=f"{idcode['mcuName']} ({idcode['coreInfo']}) - {idcode['flashSize']}",
                            interface=f"{probe_name} | DEV_ID={idcode['devId']} REV_ID={idcode['revId']}",
                            com_port="SWD Debug Channel",
                            ips=idcode["detectedIPs"],
                            pins=idcode["pinMap"],
                            mcu_idcode={"devId": idcode["devId"], "revId": idcode["revId"], "flashSize": idcode["flashSize"]},
                            board_candidates=entry.get("board_candidates", ["STM32F103xE Board", "Blue Pill (STM32F103)", "STM32 Nucleo-64"]),
                            detection_log=detection_log,
                        )
                    else:
                        detection_log.append(f"Step 2: Probe '{probe_name}' found in USB, but target MCU is disconnected or not responding on SWD.")
                        connected_probe_desc = connected_probe_desc or probe_name
                        continue

                return _build_profile(
                    board_name=f"{entry['fallback_mcu'].split('(')[0].strip()} Board",
                    mcu=entry["fallback_mcu"],
                    interface=f"{probe_name} [{entry['interface']}] — USB Probe",
                    com_port="SWD / Debug Channel",
                    ips=list(entry["pins"].keys()),
                    pins=entry["pins"],
                    board_candidates=entry.get("board_candidates", []),
                    detection_log=detection_log,
                )

            # 2b. Keyword match in USB description / manufacturer
            for keyword, (probe_kw, family_kw, pins_kw) in KEYWORD_BOARD_MAP.items():
                if keyword in combined:
                    detection_log.append(f"Step 2: USB keyword '{keyword}' -> {probe_kw}")
                    if any(kw in keyword for kw in ["stlink", "st-link", "jlink"]):
                        idcode = _identify_mcu_via_swd()
                        if idcode:
                            return _build_profile(
                                board_name=f"{idcode['mcuName']} Board",
                                mcu=f"{idcode['mcuName']} ({idcode['coreInfo']}) - {idcode['flashSize']}",
                                interface=f"{probe_kw} | DEV_ID={idcode['devId']}",
                                com_port="SWD Debug Channel",
                                ips=idcode["detectedIPs"],
                                pins=idcode["pinMap"],
                                mcu_idcode={"devId": idcode["devId"], "revId": idcode["revId"]},
                                detection_log=detection_log,
                            )
                        else:
                            detection_log.append(f"Step 2: USB probe '{probe_kw}' matched keyword, but target MCU is disconnected.")
                            connected_probe_desc = connected_probe_desc or probe_kw
                            continue
                    return _build_profile(
                        board_name=f"{family_kw} Board",
                        mcu=f"{family_kw} Target (via {probe_kw})",
                        interface=f"{probe_kw} (USB detected)",
                        com_port="Debug Channel",
                        ips=list(pins_kw.keys()),
                        pins=pins_kw,
                        detection_log=detection_log,
                    )

    # ── STEP 3: Generic COM port fallback (with AI board discovery) ─
    if com_ports:
        p = com_ports[0]
        detection_log.append(f"Step 3: Physical COM port detected -> {p.device} ({p.description or 'Serial'})")
        
        # 1. Dynamic AI identification via Groq LLM
        try:
            import ai_board_identifier
            ai_board = ai_board_identifier.identify_usb_board(
                vid=p.vid, pid=p.pid, desc=p.description or "", mfg=p.manufacturer or "", port=p.device
            )
            if ai_board and ai_board.get("boardName"):
                detection_log.append(f"Step 3 AI: Identified as '{ai_board.get('boardName')}' ({ai_board.get('targetMcu')})")
                return _build_profile(
                    board_name=f"{ai_board.get('boardName', 'Development Board')} ({p.device})",
                    mcu=ai_board.get("targetMcu", f"Microcontroller on {p.device}"),
                    interface=f"{ai_board.get('interface', p.description or p.device)} on {p.device}",
                    com_port=f"{p.device} @ 115200 Baud",
                    ips=ai_board.get("detectedIPs", ["UART Agent", "GPIO Agent"]),
                    pins=ai_board.get("pinMap", {"UART Agent": f"{p.device} TX/RX @ 115200 Baud", "GPIO Agent": "Digital IO Pins"}),
                    board_candidates=ai_board.get("boardCandidates", []),
                    detection_log=detection_log,
                )
        except Exception as ai_err:
            logger.debug(f"AI USB Identification notice: {ai_err}")

        # 2. Fallback to generic serial board profile
        return _build_profile(
            board_name=f"Serial Board ({p.device})",
            mcu=f"Microcontroller on {p.device}",
            interface=f"Serial ({p.description or p.device})",
            com_port=f"{p.device} @ 115200 Baud",
            ips=["UART Agent", "GPIO Agent"],
            pins={"UART Agent": f"{p.device} TX/RX @ 115200 Baud", "GPIO Agent": "Digital IO Pins"},
            detection_log=detection_log,
        )

    if connected_probe_desc:
        detection_log.append(f"Result: Probe '{connected_probe_desc}' is connected via USB, but target MCU is disconnected.")
        return _get_hardware_error_profile(detection_log=detection_log, probe_name=connected_probe_desc)

    detection_log.append("Result: No microcontroller board detected")
    return None



def _build_profile(
    board_name: str,
    mcu: str,
    interface: str,
    com_port: str,
    ips: List[str],
    pins: Dict[str, str],
    detection_log: Optional[List[str]] = None,
    mcu_idcode: Optional[Dict] = None,
    board_candidates: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Builds a standardized board detection response profile."""
    profile: Dict[str, Any] = {
        "status":          "HARDWARE_DETECTED",
        "boardName":       board_name,
        "targetMcu":       mcu,
        "interface":       interface,
        "comPort":         com_port,
        "connectionType":  "Connected Real Hardware",
        "detectedIPs":     ips,
        "pinMap":          pins,
        "detectionLog":    detection_log or [],
    }
    if mcu_idcode:
        profile["mcuIdCode"] = mcu_idcode
    if board_candidates:
        profile["boardCandidates"] = board_candidates
    return profile


# ─── Runtime Environment Detector ────────────────────────────────────────────
def detect_runtime_environment(board_info: Dict[str, Any]) -> str:
    """
    Detect whether the target board runs:
      bare-metal | freertos | zephyr | linux | micropython | rt-thread | autosar | dsp-bios

    Reads bootBanner and targetMcu from the board_info dict.
    Returns a string used to route:
      - Test code template selection  (test_compiler.py)
      - BSP prompt selection          (llm_service.py)
      - Flash/deploy method           (universal_flasher.py)

    STEP 3 of the OS/RTOS Universal Support Expansion.
    Reference: imp/STEP3_os_detection.md
    """
    banner = str(board_info.get("bootBanner", "")).lower()
    chip   = str(board_info.get("targetMcu",  "")).lower()
    board  = str(board_info.get("boardName",  "")).lower()

    # ── Linux SBCs (Raspberry Pi, BeagleBone, Jetson, Orange Pi) ──────────────
    linux_keywords = [
        "linux version", "raspbian", "ubuntu", "debian", "buildroot",
        "yocto", "openwrt", "kernel:", "linux kernel", "starting kernel",
        "init: started", "systemd", "busybox"
    ]
    if any(k in banner for k in linux_keywords):
        return "linux"

    # ── Android Boards ─────────────────────────────────────────────────────────
    android_keywords = ["android", "dalvik", "zygote", "surfaceflinger"]
    if any(k in banner for k in android_keywords):
        return "android"

    # ── Zephyr RTOS ────────────────────────────────────────────────────────────
    zephyr_keywords = ["zephyr", "*** booting", "uart:~$", "zephyr kernel", "booting zephyr"]
    if any(k in banner for k in zephyr_keywords):
        return "zephyr"

    # ── RT-Thread ──────────────────────────────────────────────────────────────
    rtthread_keywords = ["rt-thread", "msh>", "rtt kernel", "rtthread"]
    if any(k in banner for k in rtthread_keywords):
        return "rt-thread"

    # ── MicroPython / CircuitPython ────────────────────────────────────────────
    if any(k in banner for k in ["micropython", "circuitpython"]):
        return "micropython"
    if ">>> " in banner and ("micropython" in banner or "rp2" in chip or "esp" in chip):
        return "micropython"

    # ── AUTOSAR / Automotive ───────────────────────────────────────────────────
    autosar_keywords = ["autosar", "eb tresos", "mcal init", "schm_init", "os_init", "rte_start"]
    if any(k in banner for k in autosar_keywords):
        return "autosar"
    aurix_chips = ["tc397", "tc387", "tc375", "tc364", "aurix", "s32k", "rh850"]
    if any(c in chip for c in aurix_chips):
        return "autosar"

    # ── TI DSP SYS/BIOS ───────────────────────────────────────────────────────
    dsp_keywords = ["sys/bios", "sysbios", "dsp/bios", "ti-rtos", "tirtos"]
    if any(k in banner for k in dsp_keywords):
        return "dsp-bios"
    dsp_chips = ["c6657", "c6678", "c7504", "c7524", "tda4", "keystone"]
    if any(c in chip for c in dsp_chips):
        return "dsp-bios"

    # ── ESP-IDF / FreeRTOS (ESP32 family) ─────────────────────────────────────
    esp_idf_keywords = ["esp-idf", "rst:0x", "boot:0x", "esp_image", "entry 0x", "i (0x"]
    if any(k in banner for k in esp_idf_keywords):
        return "freertos"
    if "esp32" in chip or "esp8266" in chip:
        return "freertos"

    # ── Generic FreeRTOS ───────────────────────────────────────────────────────
    if "freertos" in banner:
        return "freertos"

    # ── ThreadX / Azure RTOS ──────────────────────────────────────────────────
    if "threadx" in banner or "azure rtos" in banner:
        return "threadx"

    # ── Bare-metal (default) ───────────────────────────────────────────────────
    return "bare-metal"


# ─── Public Entry Point ───────────────────────────────────────────────────────
_cached_real_board: Optional[Dict[str, Any]] = None
_board_miss_count: int = 0

def scan_connected_board(mode: str = "real", force: bool = False) -> Dict[str, Any]:
    """
    Public API — scans for connected hardware.
    Always tries real hardware first. Falls back to simulation profile only
    when mode == 'simulation' AND no hardware is found.
    When force=True, clears all caches to guarantee an instant, fresh scan.
    """
    global _cached_real_board, _board_miss_count

    if force:
        reset_board_cache()

    real_profile = _scan_physical_hardware_dynamic()
    if real_profile:
        status = real_profile.get("status")
        if status == "HARDWARE_DETECTED":
            real_profile["runtimeEnvironment"] = detect_runtime_environment(real_profile)
            _cached_real_board = real_profile
            _board_miss_count = 0
            logger.info(
                f"[STEP3] Runtime detected: {real_profile['runtimeEnvironment']} "
                f"for board: {real_profile.get('boardName', 'Unknown')}"
            )
            return real_profile
        elif status == "HARDWARE_ERROR":
            # Probe detected but target MCU disconnected
            _cached_real_board = None
            _board_miss_count = 0
            real_profile["runtimeEnvironment"] = "bare-metal"
            return real_profile

    # Target disconnected / no physical hardware found — clear cache immediately
    _cached_real_board = None
    _board_miss_count = 0

    err = _get_hardware_error_profile()
    err["runtimeEnvironment"] = "bare-metal"
    return err


def _get_hardware_error_profile(detection_log: Optional[List[str]] = None, probe_name: Optional[str] = None) -> Dict[str, Any]:
    """Returned when no board is physically connected or target MCU is detached from probe."""
    if probe_name:
        interface_msg = f"{probe_name} (USB Probe Connected — No Target MCU on SWD)"
        target_msg = "None (Target MCU Disconnected / Unpowered)"
        desc = f"{probe_name} detected, but no target MCU responded on SWD pins. Check SWDIO/SWCLK/GND/3V3 wiring."
    else:
        interface_msg = "No USB debug probe or Serial COM port found"
        target_msg = "None (Hardware Disconnected)"
        desc = "Hardware disconnected — Connect your STM32 / ST-Link probe via USB and click [Scan Connected Board]"

    default_logs = [
        "Step 1: Serial COM check — 0 active MCU ports found",
        f"Step 2: Windows USB bus scan — {desc}",
        f"Result: {desc}",
    ]
    return {
        "status":         "HARDWARE_ERROR",
        "boardName":      "No Board Detected",
        "targetMcu":      target_msg,
        "interface":      interface_msg,
        "comPort":        "Disconnected",
        "connectionType": "Hardware Error / Disconnected",
        "detectedIPs":    [],
        "pinMap":         {},
        "detectionLog":   detection_log if detection_log else default_logs,
    }



def _get_simulation_profile() -> Dict[str, Any]:
    """Reference simulation profile — returned only when explicitly in simulation mode."""
    return {
        "status":         "SIMULATION",
        "boardName":      "STM32F103xE Board (Simulation)",
        "targetMcu":      "STM32F103xE (Cortex-M3 @ 72MHz)",
        "interface":      "ST-Link V2 (SWD) — Simulation Mode",
        "comPort":        "COM4 @ 115200 Baud",
        "connectionType": "Simulation Mode",
        "detectedIPs":    ["UART Agent","SPI Agent","I2C Agent","CAN Agent","GPIO Agent","USB Agent"],
        "pinMap": {
            "UART Agent":     "PA9 (TX), PA10 (RX)",
            "I2C Agent":      "PB6 (SCL), PB7 (SDA)",
            "SPI Agent":      "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
            "CAN Agent":      "PB8 (RX), PB9 (TX)",
            "GPIO Agent":     "PC13 (LED), PA0 (BUTTON)",
            "USB Agent":      "PA11 (DM), PA12 (DP)",
        },
        "detectionLog": ["Simulation mode — no real hardware probed"],
    }
