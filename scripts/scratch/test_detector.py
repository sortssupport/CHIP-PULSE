import os
import sys
import winreg
import serial.tools.list_ports
import logging

logging.basicConfig(level=logging.INFO)

USB_KNOWN_DEVICES = [
    {"vid": 0x0483, "pid": 0x3748, "board": "STM32 Discovery / Nucleo Board", "mcu": "STM32F407VG (Cortex-M4)", "interface": "ST-Link V2 (SWD Interface)"},
    {"vid": 0x0483, "pid": 0x374B, "board": "STM32 Nucleo Board", "mcu": "STM32F401RE / STM32F446RE", "interface": "ST-Link V2-1 (SWD Interface)"},
    {"vid": 0x0483, "pid": 0x374E, "board": "STM32 Nucleo-144 / Discovery", "mcu": "STM32H743ZI / STM32F767ZI", "interface": "ST-Link V3 (SWD Interface)"},
    {"vid": 0x1A86, "pid": 0x7523, "board": "CH340 Microcontroller Board", "mcu": "ESP32 / STM32 / AVR Target", "interface": "CH340 USB-to-UART Bridge"},
    {"vid": 0x303A, "pid": 0x1001, "board": "ESP32-S3 DevKit", "mcu": "ESP32-S3 (Xtensa Dual-Core)", "interface": "ESP USB-JTAG / Serial"},
    {"vid": 0x10C4, "pid": 0xEA60, "board": "ESP32 / NodeMCU Board", "mcu": "ESP32-WROOM-32", "interface": "CP2102 USB-to-UART"},
    {"vid": 0x0403, "pid": 0x6001, "board": "FTDI Embedded Board", "mcu": "ARM / RISC-V Target", "interface": "FTDI USB-to-UART Bridge"},
    {"vid": 0x2E8A, "pid": 0x0005, "board": "Raspberry Pi Pico", "mcu": "RP2040 (Cortex-M0+)", "interface": "USB Mass Storage / Picoprobe"},
    {"vid": 0x1366, "pid": 0x0101, "board": "SEGGER J-Link Board", "mcu": "ARM Cortex-M Target", "interface": "SEGGER J-Link (SWD)"},
]

def get_active_com_ports_winreg():
    ports = {}
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM")
        i = 0
        while True:
            try:
                val_name, val_data, _ = winreg.EnumValue(key, i)
                ports[val_name] = val_data
                i += 1
            except OSError:
                break
    except Exception as e:
        pass
    return ports

def scan_windows_usb_devices():
    found = []
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\USB")
        subkeys_count, _, _ = winreg.QueryInfoKey(key)
        for i in range(subkeys_count):
            vid_pid_str = winreg.EnumKey(key, i)
            try:
                sub_key = winreg.OpenKey(key, vid_pid_str)
                inst_count, _, _ = winreg.QueryInfoKey(sub_key)
                for j in range(inst_count):
                    inst_id = winreg.EnumKey(sub_key, j)
                    try:
                        device_key = winreg.OpenKey(sub_key, inst_id)
                        name = ""
                        try:
                            name, _ = winreg.QueryValueEx(device_key, "FriendlyName")
                        except Exception:
                            try:
                                name, _ = winreg.QueryValueEx(device_key, "DeviceDesc")
                            except Exception:
                                pass
                        
                        vid, pid = None, None
                        if "VID_" in vid_pid_str.upper() and "PID_" in vid_pid_str.upper():
                            parts = vid_pid_str.upper().split("&")
                            for p in parts:
                                if p.startswith("VID_"):
                                    vid = int(p.replace("VID_", ""), 16)
                                elif p.startswith("PID_"):
                                    pid = int(p.replace("PID_", ""), 16)

                        found.append({
                            "vid_pid_str": vid_pid_str,
                            "inst_id": inst_id,
                            "name": name,
                            "vid": vid,
                            "pid": pid
                        })
                    except Exception:
                        pass
            except Exception:
                pass
    except Exception as e:
        pass
    return found

def scan_real_hardware():
    detected_board = None
    detected_mcu = None
    detected_interface = None
    active_port = "COM1"
    
    reg_coms = get_active_com_ports_winreg()
    if reg_coms:
        active_port = list(reg_coms.values())[0]

    com_ports = list(serial.tools.list_ports.comports())
    for p in com_ports:
        if p.device:
            active_port = p.device
            break

    usb_devs = scan_windows_usb_devices()
    for dev in usb_devs:
        vid, pid = dev["vid"], dev["pid"]
        name = dev["name"].lower()
        vid_pid_str = dev["vid_pid_str"].lower()

        if vid and pid:
            for entry in USB_KNOWN_DEVICES:
                if entry["vid"] == vid and entry["pid"] == pid:
                    detected_board = entry["board"]
                    detected_mcu = entry["mcu"]
                    detected_interface = entry["interface"]
                    if "COM" in dev["name"]:
                        import re
                        m = re.search(r"\(COM\d+\)", dev["name"])
                        if m:
                            active_port = m.group(0).replace("(", "").replace(")", "")
                    break

        if detected_board:
            break

        if "stlink" in name or "st-link" in name or "stlink" in vid_pid_str:
            detected_board = "STM32 Discovery / Nucleo Board"
            detected_mcu = "STM32F407VG (Cortex-M4)"
            detected_interface = "ST-Link V2/V3 (SWD Interface)"
            break
        elif "j-link" in name or "jlink" in name:
            detected_board = "ARM Cortex Target (J-Link)"
            detected_mcu = "ARM Cortex-M Target"
            detected_interface = "SEGGER J-Link (SWD)"
            break
        elif "ch340" in name:
            detected_board = "CH340 Microcontroller Board"
            detected_mcu = "ESP32 / STM32 Target"
            detected_interface = "CH340 USB-to-UART Bridge"
            import re
            m = re.search(r"\(COM\d+\)", dev["name"])
            if m:
                active_port = m.group(0).replace("(", "").replace(")", "")
            break

    if not detected_board:
        return None

    return {
        "boardName": detected_board,
        "targetMcu": detected_mcu or "ARM Cortex / RISC-V Target",
        "interface": detected_interface or "USB Serial Interface",
        "comPort": f"{active_port} @ 115200 Baud",
        "connectionType": "Connected Real Hardware",
        "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "CAN Agent", "USB Agent"],
        "pinMap": {
            "UART Agent": "PA9 (TX), PA10 (RX)",
            "I2C Agent": "PB6 (SCL), PB7 (SDA)",
            "SPI Agent": "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
            "GPIO Agent": "PC13 (LED), PA0 (BUTTON)",
            "CAN Agent": "PB8 (RX), PB9 (TX)",
            "USB Agent": "PA11 (DM), PA12 (DP)"
        }
    }

if __name__ == "__main__":
    res = scan_real_hardware()
    print("=== REAL HARDWARE SCAN RESULT ===")
    print(res)
