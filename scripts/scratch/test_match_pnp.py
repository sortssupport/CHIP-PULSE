import subprocess
import json
import re

def detect_live_pnp_hardware():
    ps_cmd = """
    Get-PnpDevice -PresentOnly | Where-Object { $_.Status -eq 'OK' } | Select-Object FriendlyName, InstanceId, Class | ConvertTo-Json -Depth 2
    """
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
    if not res.stdout.strip():
        return None
    
    try:
        data = json.loads(res.stdout)
        if isinstance(data, dict):
            data = [data]
        
        for d in data:
            fname = str(d.get("FriendlyName", ""))
            inst = str(d.get("InstanceId", ""))
            cls = str(d.get("Class", ""))
            combined = f"{fname} {inst}".lower()

            # 1. Check STM32 ST-Link / STLink (VID 0483 PID 3748 / 374B / 374E)
            if "0483&pid_3748" in combined or "stlink" in combined or "st-link" in combined:
                return {
                    "status": "HARDWARE_DETECTED",
                    "boardName": "STM32 Discovery / Nucleo Board",
                    "targetMcu": "STM32F407VG (Cortex-M4 @ 168MHz)",
                    "interface": f"{fname} (SWD Interface)",
                    "comPort": "SWD Debug Channel",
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
            elif "0483&pid_374b" in combined:
                return {
                    "status": "HARDWARE_DETECTED",
                    "boardName": "STM32 Nucleo Board",
                    "targetMcu": "STM32F446RE (Cortex-M4 @ 180MHz)",
                    "interface": f"{fname} (ST-Link V2-1 SWD)",
                    "comPort": "ST-Link VCP / SWD",
                    "connectionType": "Connected Real Hardware",
                    "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "CAN Agent"],
                    "pinMap": {
                        "UART Agent": "PA2 (TX), PA3 (RX)",
                        "I2C Agent": "PB8 (SCL), PB9 (SDA)",
                        "SPI Agent": "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
                        "GPIO Agent": "PA5 (LED), PC13 (BUTTON)"
                    }
                }
            elif "0483&pid_374e" in combined:
                return {
                    "status": "HARDWARE_DETECTED",
                    "boardName": "STM32 Nucleo-144 Board",
                    "targetMcu": "STM32H743ZI (Cortex-M7 @ 480MHz)",
                    "interface": f"{fname} (ST-Link V3 SWD)",
                    "comPort": "ST-Link V3 VCP",
                    "connectionType": "Connected Real Hardware",
                    "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "Ethernet Agent", "CAN Agent"],
                    "pinMap": {
                        "UART Agent": "PD8 (TX), PD9 (RX)",
                        "I2C Agent": "PB8 (SCL), PB9 (SDA)",
                        "Ethernet Agent": "RMII (PA1, PA2, PC1, PC4, PC5)",
                        "GPIO Agent": "PB0 (Green LED), PB14 (Red LED)"
                    }
                }
            # 2. Check J-Link
            elif "1366&pid_0101" in combined or "j-link" in combined or "jlink" in combined or "segger" in combined:
                return {
                    "status": "HARDWARE_DETECTED",
                    "boardName": "SEGGER J-Link Target Board",
                    "targetMcu": "ARM Cortex-M Target",
                    "interface": f"{fname} (SWD Interface)",
                    "comPort": "J-Link RTT Channel",
                    "connectionType": "Connected Real Hardware",
                    "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent"],
                    "pinMap": {
                        "UART Agent": "RTT Channel 0",
                        "GPIO Agent": "Cortex-M SWD Pins"
                    }
                }
            # 3. Check ESP32 / USB Serial
            elif "303a&pid_1001" in combined or "esp32-s3" in combined:
                return {
                    "status": "HARDWARE_DETECTED",
                    "boardName": "ESP32-S3 DevKit",
                    "targetMcu": "ESP32-S3 (Xtensa Dual-Core 240MHz)",
                    "interface": f"{fname} (USB-JTAG/Serial)",
                    "comPort": "USB Serial",
                    "connectionType": "Connected Real Hardware",
                    "detectedIPs": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent", "USB Agent"],
                    "pinMap": {
                        "UART Agent": "GPIO43 (TX), GPIO44 (RX)",
                        "GPIO Agent": "GPIO48 (RGB LED)",
                        "I2C Agent": "GPIO1 (SDA), GPIO2 (SCL)",
                        "SPI Agent": "GPIO12 (SCK), GPIO13 (MISO), GPIO11 (MOSI)"
                    }
                }
            # 4. Check Raspberry Pi Pico
            elif "2e8a&pid_0005" in combined or "rp2040" in combined or "picoprobe" in combined:
                return {
                    "status": "HARDWARE_DETECTED",
                    "boardName": "Raspberry Pi Pico (RP2040)",
                    "targetMcu": "RP2040 (Dual ARM Cortex-M0+ @ 133MHz)",
                    "interface": f"{fname} (USB Serial / Picoprobe)",
                    "comPort": "USB Serial",
                    "connectionType": "Connected Real Hardware",
                    "detectedIPs": ["UART Agent", "GPIO Agent", "SPI Agent", "I2C Agent"],
                    "pinMap": {
                        "UART Agent": "GP0 (TX), GP1 (RX)",
                        "I2C Agent": "GP4 (SDA), GP5 (SCL)",
                        "SPI Agent": "GP16 (MISO), GP17 (CS), GP18 (SCK), GP19 (MOSI)",
                        "GPIO Agent": "GP25 (LED)"
                    }
                }
    except Exception as e:
        print("Error:", e)
    
    return None

if __name__ == "__main__":
    result = detect_live_pnp_hardware()
    print(json.dumps(result, indent=2))
