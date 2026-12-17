# STEP 9 — DSP Board Support (TI C6000/C7000)

**Board Types:** Texas Instruments DSP boards
**Examples:** TI C6657, C6678, C7504, KeyStone, TDA4VM (ADAS)

---

## Detection Method

```python
TI_DSP_USB_MAP = {
    ("0451", "BEF3"): "TI XDS110 Debug Probe",
    ("0451", "BEF4"): "TI XDS200 Debug Probe",
    ("0451", "C000"): "TI XDS560v2 System Trace",
    ("0451", "A660"): "TI XDS100v3 JTAG",
}

def detect_ti_dsp(self) -> dict:
    import serial.tools.list_ports
    for port in serial.tools.list_ports.comports():
        vid = f"{port.vid:04X}" if port.vid else ""
        pid = f"{port.pid:04X}" if port.pid else ""
        if (vid, pid) in TI_DSP_USB_MAP:
            return {
                "targetMcu": "TI_DSP",
                "probeName": TI_DSP_USB_MAP[(vid, pid)],
                "runtimeEnvironment": "dsp-bios",
                "flashMethod": "uniflash"
            }
    return {}
```

---

## Flash Method (TI UniFlash / DSLite)

```python
def flash_ti_dsp(self, firmware_path: str, board_info: dict) -> dict:
    """Flash TI DSP via DSLite CLI (part of Code Composer Studio)."""
    dslite = r"C:\ti\ccs\ccs\debug\bin\DSLite.exe"
    result = subprocess.run([
        dslite, "load",
        "-c", board_info.get("ccxmlConfig", ""),
        "-f", firmware_path
    ], capture_output=True, text=True, timeout=120)
    return {
        "status": "success" if result.returncode == 0 else "error",
        "output": result.stdout
    }
```

---

## Test Code Template (TI SYS/BIOS)

```c
/* TI SYS/BIOS DSP Test */
#include <ti/sysbios/BIOS.h>
#include <ti/sysbios/knl/Task.h>
#include <ti/drivers/UART.h>

void uart_test_task(UArg a0, UArg a1) {
    UART_Handle uart;
    UART_Params params;
    UART_Params_init(&params);
    params.baudRate = 115200;
    uart = UART_open(0, &params);
    const char *msg = "[TELEMETRY] DSP_UART_TEST_PASS\r\n";
    UART_write(uart, msg, strlen(msg));
    UART_close(uart);
}

int main(void) {
    Task_Params tp;
    Task_Params_init(&tp);
    tp.stackSize = 1024;
    Task_create(uart_test_task, &tp, NULL);
    BIOS_start();
    return 0;
}
```

---

## BSP Prompt for TI DSP

Create: `uart-ai-agent/backend/prompts/analyze_bsp_dsp.txt`

```
You are a TI DSP firmware engineer analyzing SYS/BIOS BSP source code.
Analyze the following TI driver files (tirtos, simplelink, driverlib)
and extract testable UART/SPI/I2C peripheral features.

Focus on:
1. UART_open / UART_read / UART_write API
2. DMA configuration (EDMA3 channel binding)
3. SYS/BIOS Task / Hwi / Swi interactions
4. McBSP / McASP audio serial interface
5. Cache coherency (L1/L2 cache invalidation before DMA)

Return JSON in same schema as analyze_bsp.txt.
```

---

## Tools Required

```bash
# TI Code Composer Studio (includes DSLite + XDS drivers)
# Download: https://www.ti.com/tool/CCSTUDIO

# TI UniFlash (standalone flash tool)
# Download: https://www.ti.com/tool/UNIFLASH

# Python DSP interface (via JTAG)
pip install pyocd   # limited TI support
# Better: use TI JTAG Python API from CCS scripting
```
