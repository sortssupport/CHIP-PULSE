# STEP 5 — Missing MCU Profiles Expansion

**Files to modify:** All `mcu_profiles.json` files in each agent backend.

Paths:
- `uart-ai-agent/backend/mcu_profiles.json`
- (Copy same additions to i2c, spi, gpio, can agents if they have their own)

---

## New Profiles to Add

Add these entries to the "profiles" array in mcu_profiles.json:

```json
{
  "chip_family": "RPi",
  "chip_name": "BCM2711",
  "board": "Raspberry Pi 4B",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "Raspbian|Linux version|Raspberry Pi|BCM2711|raspberrypi",
  "prompt_pattern": "pi@raspberrypi|\\$ ",
  "probe_sequence": "",
  "line_ending": "\\n",
  "echo": true,
  "runtime": "linux",
  "deploy_method": "ssh",
  "ssh_host": "raspberrypi.local",
  "ssh_user": "pi",
  "notes": "Raspberry Pi 4B Linux. UART on GPIO14/15 -> /dev/ttyS0. SSH deploy."
},
{
  "chip_family": "RPi",
  "chip_name": "BCM2712",
  "board": "Raspberry Pi 5",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "Raspberry Pi 5|BCM2712|Linux version 6",
  "prompt_pattern": "pi@raspberrypi|\\$ ",
  "probe_sequence": "",
  "line_ending": "\\n",
  "echo": true,
  "runtime": "linux",
  "deploy_method": "ssh",
  "notes": "Raspberry Pi 5. ARM Cortex-A76 @ 2.4GHz. PCIe 2.0 x1 built-in."
},
{
  "chip_family": "iMXRT",
  "chip_name": "MIMXRT1060",
  "board": "MIMXRT1060-EVK",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "RT-Thread|Zephyr|MIMXRT|NXP RT|i.MX RT",
  "prompt_pattern": "msh>|uart:~\\$",
  "probe_sequence": "",
  "line_ending": "\\r\\n",
  "echo": true,
  "runtime": "zephyr",
  "deploy_method": "jlink",
  "notes": "NXP i.MX RT1060. Cortex-M7 @ 600MHz. J-Link flash. Zephyr or RT-Thread."
},
{
  "chip_family": "iMXRT",
  "chip_name": "MIMXRT1170",
  "board": "MIMXRT1170-EVK",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "RT-Thread|Zephyr|MIMXRT1170|NXP",
  "prompt_pattern": "msh>|uart:~\\$",
  "probe_sequence": "",
  "line_ending": "\\r\\n",
  "echo": true,
  "runtime": "zephyr",
  "deploy_method": "jlink",
  "notes": "NXP i.MX RT1170. Dual Cortex-M7+M4 @ 1GHz/400MHz. Dual core."
},
{
  "chip_family": "nRF5340",
  "chip_name": "nRF5340",
  "board": "nRF5340-DK",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600, 1000000],
  "boot_banner_regex": "Zephyr|\\*\\*\\* Booting|nrf5340|nRF5340",
  "prompt_pattern": "uart:~\\$ ",
  "probe_sequence": "",
  "line_ending": "\\r\\n",
  "echo": true,
  "runtime": "zephyr",
  "deploy_method": "jlink",
  "notes": "Nordic nRF5340. Dual Cortex-M33. App core + Network core. Zephyr."
},
{
  "chip_family": "GD32",
  "chip_name": "GD32F407VG",
  "board": "GD32F407V-START",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "GD32|GigaDevice",
  "prompt_pattern": "",
  "probe_sequence": "",
  "line_ending": "\\r\\n",
  "echo": false,
  "runtime": "bare-metal",
  "deploy_method": "stlink",
  "notes": "GigaDevice GD32F407. ST-Link compatible SWD. Cortex-M4 @ 168MHz."
},
{
  "chip_family": "CH32V",
  "chip_name": "CH32V307",
  "board": "CH32V307-EVT",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "CH32V|WCH|QingKe",
  "prompt_pattern": "",
  "probe_sequence": "",
  "line_ending": "\\r\\n",
  "echo": false,
  "runtime": "bare-metal",
  "deploy_method": "wchlink",
  "notes": "WCH CH32V307. RISC-V QingKe @ 144MHz. WCH-Link probe required."
},
{
  "chip_family": "CH32V",
  "chip_name": "CH32V003",
  "board": "CH32V003-EVT",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200],
  "boot_banner_regex": "CH32V003|WCH",
  "prompt_pattern": "",
  "probe_sequence": "",
  "line_ending": "\\r\\n",
  "echo": false,
  "runtime": "bare-metal",
  "deploy_method": "wchlink",
  "notes": "WCH CH32V003. RISC-V @ 48MHz. Ultra low cost ($0.10). 2KB RAM."
},
{
  "chip_family": "RP2350",
  "chip_name": "RP2350",
  "board": "Raspberry Pi Pico 2",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "MicroPython|>>> |rp2350|pico2|RP2350",
  "prompt_pattern": ">>> ",
  "probe_sequence": "\\r\\n",
  "line_ending": "\\r\\n",
  "echo": true,
  "runtime": "bare-metal",
  "deploy_method": "picotool",
  "notes": "RP2350 Pico 2. Dual Cortex-M33 or dual Hazard3 RISC-V @ 150MHz."
},
{
  "chip_family": "STM32WB",
  "chip_name": "STM32WB55",
  "board": "P-NUCLEO-WB55",
  "default_baud": 115200,
  "supported_bauds": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600],
  "boot_banner_regex": "STM32WB|Zephyr|BLE|STM32.*WB",
  "prompt_pattern": "uart:~\\$ |\\r\\n> ",
  "probe_sequence": "",
  "line_ending": "\\r\\n",
  "echo": false,
  "runtime": "bare-metal",
  "deploy_method": "stlink",
  "notes": "STM32WB55. Dual Cortex-M4+M0+. BLE 5.0 + 802.15.4 coprocessor."
}
```

---

## How to Add (JSON merge procedure)

Open the file and add entries inside the existing "profiles": [...] array:

```python
import json

with open("uart-ai-agent/backend/mcu_profiles.json", "r") as f:
    data = json.load(f)

# Append new profiles
data["profiles"].extend(NEW_PROFILES_LIST)

with open("uart-ai-agent/backend/mcu_profiles.json", "w") as f:
    json.dump(data, f, indent=2)
```
