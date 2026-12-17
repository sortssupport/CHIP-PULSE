"""Ultra-Fast Real-Time Board & Hardware Detector Test Script."""
import json
import logging
import os
import re
import subprocess
import sys
import time
import serial.tools.list_ports

# Known USB VID/PID mapping table
USB_KNOWN_MAP = {
    (0x0483, 0x3748): {
        "board": "STM32 Discovery / Nucleo Board",
        "mcu": "STM32F407VG (Cortex-M4 @ 168MHz)",
        "interface": "ST-Link V2 (SWD Interface)",
        "ips": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "CAN Agent", "USB Agent"],
        "pins": {
            "UART Agent": "PA9 (TX), PA10 (RX)",
            "I2C Agent": "PB6 (SCL), PB7 (SDA)",
            "SPI Agent": "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
            "GPIO Agent": "PC13 (LED), PA0 (BUTTON)",
            "CAN Agent": "PB8 (RX), PB9 (TX)",
            "USB Agent": "PA11 (DM), PA12 (DP)"
        }
    },
    (0x0483, 0x374B): {
        "board": "STM32 Nucleo Board",
        "mcu": "STM32F446RE (Cortex-M4 @ 180MHz)",
        "interface": "ST-Link V2-1 (SWD Interface)",
        "ips": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "CAN Agent"],
        "pins": {
            "UART Agent": "PA2 (TX), PA3 (RX)",
            "I2C Agent": "PB8 (SCL), PB9 (SDA)",
            "SPI Agent": "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
            "GPIO Agent": "PA5 (LED), PC13 (BUTTON)"
        }
    },
    (0x0483, 0x374E): {
        "board": "STM32 Nucleo-144 Board",
        "mcu": "STM32H743ZI (Cortex-M7 @ 480MHz)",
        "interface": "ST-Link V3 (SWD Interface)",
        "ips": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "Ethernet Agent", "CAN Agent"],
        "pins": {
            "UART Agent": "PD8 (TX), PD9 (RX)",
            "I2C Agent": "PB8 (SCL), PB9 (SDA)",
            "Ethernet Agent": "RMII (PA1, PA2, PC1, PC4, PC5)",
            "GPIO Agent": "PB0 (Green LED), PB14 (Red LED)"
        }
    },
    (0x1A86, 0x7523): {
        "board": "CH340 Microcontroller Board",
        "mcu": "SoC Target (via CH340 UART)",
        "interface": "USB-SERIAL CH340 (wch.cn)",
        "ips": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent"],
        "pins": {
            "UART Agent": "CH340 TX/RX @ 115200 Baud",
            "GPIO Agent": "Digital IO / Interrupt Pins",
            "I2C Agent": "GPIO21 (SDA), GPIO22 (SCL)",
            "SPI Agent": "GPIO18 (SCK), GPIO19 (MISO), GPIO23 (MOSI)"
        }
    },
    (0x10C4, 0xEA60): {
        "board": "CP2102 Microcontroller Board",
        "mcu": "ESP32 / Silicon Labs Target",
        "interface": "CP2102 USB-to-UART Bridge",
        "ips": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent"],
        "pins": {
            "UART Agent": "CP2102 TX/RX @ 115200 Baud",
            "GPIO Agent": "Digital IO Pins",
            "I2C Agent": "GPIO21 (SDA), GPIO22 (SCL)",
            "SPI Agent": "GPIO18 (SCK), GPIO19 (MISO), GPIO23 (MOSI)"
        }
    },
    (0x0403, 0x6001): {
        "board": "FTDI FT232R Board",
        "mcu": "ARM / RISC-V Target (via FTDI)",
        "interface": "FTDI USB-to-UART Serial",
        "ips": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent"],
        "pins": {
            "UART Agent": "FTDI TX/RX @ 115200 Baud",
            "GPIO Agent": "Digital IO Pins"
        }
    },
    (0x303A, 0x1001): {
        "board": "ESP32-S3 DevKit",
        "mcu": "ESP32-S3 (Xtensa Dual-Core 240MHz)",
        "interface": "ESP32 USB-JTAG / Serial",
        "ips": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent", "USB Agent"],
        "pins": {
            "UART Agent": "GPIO43 (TX), GPIO44 (RX)",
            "GPIO Agent": "GPIO48 (RGB LED)",
            "I2C Agent": "GPIO1 (SDA), GPIO2 (SCL)",
            "SPI Agent": "GPIO12 (SCK), GPIO13 (MISO), GPIO11 (MOSI)"
        }
    },
    (0x2E8A, 0x0005): {
        "board": "Raspberry Pi Pico (RP2040)",
        "mcu": "RP2040 (Dual ARM Cortex-M0+ @ 133MHz)",
        "interface": "USB CDC Serial / Picoprobe",
        "ips": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent"],
        "pins": {
            "UART Agent": "GP0 (TX), GP1 (RX)",
            "I2C Agent": "GP4 (SDA), GP5 (SCL)",
            "SPI Agent": "GP16 (MISO), GP17 (CS), GP18 (SCK), GP19 (MOSI)",
            "GPIO Agent": "GP25 (LED)"
        }
    },
    (0x1366, 0x0101): {
        "board": "SEGGER J-Link Board",
        "mcu": "ARM Cortex-M Target",
        "interface": "SEGGER J-Link (SWD)",
        "ips": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent"],
        "pins": {
            "UART Agent": "RTT Channel 0",
            "GPIO Agent": "Cortex-M SWD Pins"
        }
    }
}

def scan_real_hardware():
    t0 = time.time()
    # 1. Check serial COM ports (fastest: <5ms)
    com_ports = list(serial.tools.list_ports.comports())
    
    for p in com_ports:
        port_name = p.device
        desc = p.description or ""
        mfg = p.manufacturer or ""
        vid, pid = p.vid, p.pid
        
        # Match by VID/PID
        if vid and pid and (vid, pid) in USB_KNOWN_MAP:
            matched = USB_KNOWN_MAP[(vid, pid)]
            return {
                "status": "HARDWARE_DETECTED",
                "boardName": f"{matched['board']} ({port_name})",
                "targetMcu": matched["mcu"],
                "interface": f"{matched['interface']} on {port_name}",
                "comPort": f"{port_name} @ 115200 Baud",
                "connectionType": "Connected Real Hardware",
                "detectedIPs": matched["ips"],
                "pinMap": matched["pins"],
                "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
            }
        
        # Match by description keywords
        desc_lower = desc.lower()
        if "ch340" in desc_lower or "ch341" in desc_lower:
            return {
                "status": "HARDWARE_DETECTED",
                "boardName": f"CH340 Microcontroller Board ({port_name})",
                "targetMcu": "SoC Target (via CH340 UART)",
                "interface": f"USB-SERIAL CH340 ({mfg or 'wch.cn'}) on {port_name}",
                "comPort": f"{port_name} @ 115200 Baud",
                "connectionType": "Connected Real Hardware",
                "detectedIPs": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent"],
                "pinMap": {
                    "UART Agent": f"{port_name} TX/RX @ 115200 Baud",
                    "GPIO Agent": "Digital IO / Interrupt Pins",
                    "I2C Agent": "GPIO21 (SDA), GPIO22 (SCL)",
                    "SPI Agent": "GPIO18 (SCK), GPIO19 (MISO), GPIO23 (MOSI)"
                },
                "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
            }
        elif "cp210" in desc_lower:
            return {
                "status": "HARDWARE_DETECTED",
                "boardName": f"CP2102 Microcontroller Board ({port_name})",
                "targetMcu": "ESP32 / Silicon Labs Target",
                "interface": f"CP2102 USB-to-UART Bridge on {port_name}",
                "comPort": f"{port_name} @ 115200 Baud",
                "connectionType": "Connected Real Hardware",
                "detectedIPs": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent"],
                "pinMap": {
                    "UART Agent": f"{port_name} TX/RX @ 115200 Baud",
                    "GPIO Agent": "Digital IO Pins"
                },
                "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
            }
        elif "stlink" in desc_lower or "st-link" in desc_lower:
            return {
                "status": "HARDWARE_DETECTED",
                "boardName": f"STM32 ST-Link Board ({port_name})",
                "targetMcu": "STM32 Target (Cortex-M)",
                "interface": f"ST-Link Virtual COM Port on {port_name}",
                "comPort": f"{port_name} @ 115200 Baud",
                "connectionType": "Connected Real Hardware",
                "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "CAN Agent", "USB Agent"],
                "pinMap": USB_KNOWN_MAP[(0x0483, 0x3748)]["pins"],
                "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
            }

    # If generic COM port found
    if com_ports:
        p = com_ports[0]
        return {
            "status": "HARDWARE_DETECTED",
            "boardName": f"Connected Serial Board ({p.device})",
            "targetMcu": f"Microcontroller Target on {p.device}",
            "interface": f"Serial Interface ({p.description or p.device})",
            "comPort": f"{p.device} @ 115200 Baud",
            "connectionType": "Connected Real Hardware",
            "detectedIPs": ["UART Agent", "GPIO Agent"],
            "pinMap": {"UART Agent": f"{p.device} TX/RX @ 115200 Baud", "GPIO Agent": "Digital IO Pins"},
            "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
        }

    # 2. Check for USB Debug Probes (ST-Link / J-Link) via fast PowerShell PnP query
    try:
        ps_cmd = 'Get-PnpDevice -PresentOnly | Where-Object { $_.Status -eq "OK" -and ($_.FriendlyName -match "ST-Link|STMicroelectronics|J-Link|SEGGER|CMSIS-DAP|DAPLink") } | Select-Object FriendlyName, InstanceId | ConvertTo-Json'
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, timeout=2.0)
        if res.stdout.strip():
            data = json.loads(res.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data:
                fname = d.get("FriendlyName", "")
                inst = d.get("InstanceId", "")
                if "st-link" in fname.lower() or "stmicroelectronics" in fname.lower():
                    return {
                        "status": "HARDWARE_DETECTED",
                        "boardName": f"STM32 Discovery / Nucleo Board",
                        "targetMcu": "STM32F407VG (Cortex-M4 @ 168MHz)",
                        "interface": f"{fname} (SWD Debugger)",
                        "comPort": "SWD Debug Channel",
                        "connectionType": "Connected Real Hardware",
                        "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "CAN Agent", "USB Agent"],
                        "pinMap": USB_KNOWN_MAP[(0x0483, 0x3748)]["pins"],
                        "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
                    }
                elif "j-link" in fname.lower() or "segger" in fname.lower():
                    return {
                        "status": "HARDWARE_DETECTED",
                        "boardName": "SEGGER J-Link Target Board",
                        "targetMcu": "ARM Cortex-M Target",
                        "interface": f"{fname} (SWD Interface)",
                        "comPort": "J-Link RTT Channel",
                        "connectionType": "Connected Real Hardware",
                        "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent"],
                        "pinMap": USB_KNOWN_MAP[(0x1366, 0x0101)]["pins"],
                        "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
                    }
    except Exception:
        pass

    # No hardware connected
    return {
        "status": "HARDWARE_ERROR",
        "boardName": "No Board Detected",
        "targetMcu": "None (Hardware Disconnected)",
        "interface": "Hardware Error: No active USB probe or COM port found",
        "comPort": "Disconnected",
        "connectionType": "Hardware Error / Disconnected",
        "detectedIPs": [],
        "pinMap": {},
        "scanDuration": f"{(time.time()-t0)*1000:.1f}ms"
    }

if __name__ == "__main__":
    result = scan_real_hardware()
    print(json.dumps(result, indent=2))
