# STEP 3 — Runtime OS/RTOS Detection

**File to modify:** `flasher-ai-agent/backend/board_detector.py`

> IMPLEMENT THIS FIRST. All other steps depend on the runtimeEnvironment field.

---

## Method to Add

Add this method inside the board detector class (e.g. `UniversalBoardDetector`):

```python
def detect_runtime_environment(self, board_info: dict) -> str:
    """
    Detect whether the target board runs:
      bare-metal | freertos | zephyr | linux | micropython | esp-idf | rt-thread

    Reads from bootBanner captured during serial discovery.
    Returns a string used to route template, prompt, and flash method selection.
    """
    banner = board_info.get("bootBanner", "").lower()
    chip   = board_info.get("targetMcu", "").lower()
    board  = board_info.get("boardName", "").lower()

    # --- Linux SBCs ---
    linux_keywords = ["linux version", "raspbian", "ubuntu", "debian",
                      "buildroot", "yocto", "openwrt", "kernel:"]
    if any(k in banner for k in linux_keywords):
        return "linux"

    # --- Zephyr RTOS ---
    zephyr_keywords = ["zephyr", "*** booting", "uart:~$", "zephyr kernel"]
    if any(k in banner for k in zephyr_keywords):
        return "zephyr"

    # --- RT-Thread ---
    if any(k in banner for k in ["rt-thread", "msh>", "rtt kernel"]):
        return "rt-thread"

    # --- MicroPython ---
    if any(k in banner for k in ["micropython", ">>> ", "micropy"]):
        return "micropython"

    # --- CircuitPython ---
    if "circuitpython" in banner:
        return "circuitpython"

    # --- ESP-IDF / FreeRTOS (ESP32) ---
    esp_keywords = ["esp-idf", "rst:0x", "boot:0x", "esp_image", "entry 0x"]
    if any(k in banner for k in esp_keywords) or "esp32" in chip:
        return "freertos"  # ESP-IDF wraps FreeRTOS

    # --- Generic FreeRTOS ---
    if "freertos" in banner:
        return "freertos"

    # --- Bare-metal (default) ---
    return "bare-metal"
```

---

## Where to Call It

At the **end** of `scan_connected_board()` (or whatever your main detection method is called), before returning the result dict:

```python
# After all detection is complete:
result["runtimeEnvironment"] = self.detect_runtime_environment(result)
logger.info(f"Detected runtime: {result['runtimeEnvironment']}")
return result
```

---

## Runtime → Routing Table

Once runtimeEnvironment is set, all downstream routing uses it:

| runtimeEnvironment | Test Template | BSP Prompt | Flash Method |
|--------------------|---------------|------------|--------------|
| `bare-metal` | Default C stubs | analyze_bsp.txt | PyOCD / avrdude / esptool |
| `freertos` | FreeRTOS task wrappers | analyze_bsp_freertos.txt | esptool / J-Link |
| `zephyr` | Zephyr driver API | analyze_bsp_zephyr.txt | west flash / J-Link |
| `linux` | Python smbus2 / termios | analyze_bsp_linux.txt | SSH/SFTP |
| `micropython` | MicroPython scripts | analyze_bsp_micropython.txt | pyboard / ampy |
| `rt-thread` | RT-Thread HAL | analyze_bsp_rtthread.txt | J-Link / OpenOCD |

---

## Test It (Quick Verification)

```python
# Quick test in Python REPL:
from flasher_ai_agent.backend.board_detector import UniversalBoardDetector
d = UniversalBoardDetector()

test_cases = [
    {"bootBanner": "*** Booting Zephyr OS build v3.4.0"},
    {"bootBanner": "rst:0x1 (POWERON_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)"},
    {"bootBanner": "Linux version 5.15.0 (root@buildhost)"},
    {"bootBanner": "MicroPython v1.22 on 2024-01-01; RP2040"},
    {"bootBanner": "SystemClock_Config done. UART2 init OK."},
]
for tc in test_cases:
    print(tc["bootBanner"][:40], "->", d.detect_runtime_environment(tc))
```

Expected output:
```
*** Booting Zephyr OS build v3.4.0     -> zephyr
rst:0x1 (POWERON_RESET),boot:0x13 ... -> freertos
Linux version 5.15.0 (root@buildhost)  -> linux
MicroPython v1.22 on 2024-01-01; ...  -> micropython
SystemClock_Config done. UART2 init OK -> bare-metal
```
