# STEP 10 — Automotive MCU Support (AUTOSAR Pipeline)

**Board Types:** Automotive-grade MCU boards
**Examples:** Infineon AURIX TC397, NXP S32K344, Renesas RH850, STM32 Automotive

---

## Detection Method

```python
AUTOMOTIVE_PROBE_MAP = {
    ("058B", "0043"): "Infineon DAS (Debug & Access Service) - AURIX",
    ("1366", "0101"): "SEGGER J-Link (S32K / RH850 via J-Link)",
    ("0451", "BEF3"): "TI XDS110 (TDA4VM Automotive)",
    ("0483", "374E"): "STM32 ST-Link V3 (Automotive STM32 line)",
}

AUTOSAR_BOOT_SIGNATURES = [
    "AUTOSAR", "EB Tresos", "Vector CANdb",
    "MCAL Init", "SchM_Init", "Os_Init", "Rte_Start"
]

def detect_automotive_mcu(self, banner: str) -> str:
    for sig in AUTOSAR_BOOT_SIGNATURES:
        if sig.lower() in banner.lower():
            return "autosar"
    return "bare-metal"
```

---

## Flash Method

```python
def flash_aurix_das(self, elf_path: str, board_info: dict) -> dict:
    """Flash Infineon AURIX via MemTool or Lauterbach."""
    # Option A: Infineon MemTool CLI
    result = subprocess.run([
        "MemTool.exe", "-f", elf_path,
        "--device", board_info.get("device", "TC397"),
        "--interface", "DAS"
    ], capture_output=True, text=True, timeout=120)
    return {"status": "success" if result.returncode == 0 else "error",
            "output": result.stdout}

def flash_s32k_jlink(self, elf_path: str, board_info: dict) -> dict:
    """Flash NXP S32K via J-Link Commander."""
    jlink_cmds = f"""
device S32K344
si SWD
speed 4000
loadfile {elf_path}
r
q
"""
    with open("temp_jlink.jlinkscript", "w") as f:
        f.write(jlink_cmds)
    result = subprocess.run(
        ["JLink.exe", "-CommanderScript", "temp_jlink.jlinkscript"],
        capture_output=True, text=True, timeout=60
    )
    return {"status": "success" if result.returncode == 0 else "error",
            "output": result.stdout}
```

---

## Test Code Template (AUTOSAR MCAL)

```c
/* AUTOSAR MCAL BSP Test */
#include "Uart.h"       /* AUTOSAR MCAL UART driver */
#include "Spi.h"        /* AUTOSAR MCAL SPI driver  */
#include "Dio.h"        /* AUTOSAR MCAL DIO driver  */
#include "Det.h"        /* Default Error Tracer     */

void BspValidation_UartTest(void) {
    Uart_ConfigType cfg = {
        .baudRate = 115200U,
        .parity = UART_PARITY_NONE,
        .stopBits = UART_STOP_BITS_1
    };
    Uart_Init(&UartConfig);
    uint8 msg[] = "[TELEMETRY] AUTOSAR_UART_TEST_PASS\r\n";
    Uart_AsyncTransmit(UART_CHANNEL_0, msg, sizeof(msg));
}

void BspValidation_DioTest(void) {
    Dio_WriteChannel(DioConf_DioChannel_LED1, STD_HIGH);
    Dio_LevelType val = Dio_ReadChannel(DioConf_DioChannel_LED1);
    if (val == STD_HIGH) {
        /* PASS */
    }
}
```

---

## BSP Prompt for AUTOSAR

Create: `uart-ai-agent/backend/prompts/analyze_bsp_autosar.txt`

```
You are an AUTOSAR Classic Platform expert analyzing MCAL BSP source code.

Analyze the following AUTOSAR MCAL driver files (Uart_Cfg.c, Spi_Cfg.c,
I2c_Cfg.c, Dio_Cfg.c, ARXML configuration, EB Tresos generated code)
and extract testable features.

Focus on:
1. MCAL driver API (Uart_Init, Uart_AsyncTransmit, Uart_AsyncReceive)
2. ARXML configuration parameters (baud rate, channel IDs, timing)
3. DET (Default Error Tracer) error codes and conditions
4. DEM (Diagnostic Event Manager) fault reporting
5. OS task binding (which AUTOSAR OS task calls the driver)
6. SafetyOS / ASIL-D requirements (lock-step cores, ECC)
7. CAN/LIN/FlexRay stack integration points

Return JSON in same schema as analyze_bsp.txt.
Also tag each feature with "asil_level": "QM|A|B|C|D"
```

---

## Key Automotive Tools Required

```bash
# Infineon AURIX
# DAS (Debug & Access Service) - free from Infineon
# MemTool - free Infineon flash tool
# TRACE32 (Lauterbach) - commercial, industry standard

# NXP S32K
# S32 Design Studio (Eclipse-based IDE + J-Link)
# S32 Debugger

# Vector Tools (AUTOSAR config)
# Vector CANoe / CANalyzer (CAN bus testing)
# EB Tresos Studio (AUTOSAR MCAL config)

# Python CAN testing
pip install python-can    # CAN bus interface
pip install cantools      # DBC file parser
```
