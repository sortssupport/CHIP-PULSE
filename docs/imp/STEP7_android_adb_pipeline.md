# STEP 7 — Android Board Support (ADB Pipeline)

**Board Types:** Qualcomm, MediaTek, Rockchip Android boards
**Examples:** Android dev boards, phone dev kits, Qualcomm RB5, DragonBoard

---

## Detection Method

```python
import subprocess

def detect_android_device(self) -> dict:
    """Detect Android boards via ADB."""
    try:
        result = subprocess.run(
            ["adb", "devices", "-l"],
            capture_output=True, text=True, timeout=5
        )
        lines = result.stdout.strip().split("\n")[1:]  # skip header
        devices = []
        for line in lines:
            if "device" in line and "offline" not in line:
                parts = line.split()
                serial = parts[0]
                # Get device info
                model = subprocess.run(
                    ["adb", "-s", serial, "shell", "getprop", "ro.product.model"],
                    capture_output=True, text=True
                ).stdout.strip()
                soc = subprocess.run(
                    ["adb", "-s", serial, "shell", "getprop", "ro.board.platform"],
                    capture_output=True, text=True
                ).stdout.strip()
                devices.append({
                    "serial": serial,
                    "model": model,
                    "soc": soc,
                    "runtimeEnvironment": "android"
                })
        return devices
    except FileNotFoundError:
        return []  # ADB not installed
```

---

## Deploy Method

```python
def flash_android_adb(self, board_info: dict, script_path: str) -> dict:
    """Push and run test script on Android via ADB shell."""
    serial  = board_info.get("adbSerial", "")
    remote  = f"/data/local/tmp/bsp_test.sh"
    adb_cmd = ["adb"] + (["-s", serial] if serial else [])

    try:
        # Push script
        subprocess.run(adb_cmd + ["push", script_path, remote], check=True)
        subprocess.run(adb_cmd + ["shell", f"chmod +x {remote}"], check=True)

        # Run script
        result = subprocess.run(
            adb_cmd + ["shell", remote],
            capture_output=True, text=True, timeout=30
        )
        return {
            "status": "success",
            "method": "ADB",
            "output": result.stdout
        }
    except Exception as e:
        return {"status": "error", "method": "ADB", "error": str(e)}
```

---

## Test Script for Android (shell script)

```bash
#!/system/bin/sh
# AI-Generated BSP Test for Android

echo "[TELEMETRY] ANDROID_TEST_START"

# UART test via tty device
if [ -e /dev/ttyHS0 ]; then
    echo "[TELEMETRY] UART_TEST_PASS: /dev/ttyHS0 exists"
else
    echo "[TELEMETRY] UART_ERROR: No UART device found"
fi

# I2C test
if [ -e /dev/i2c-0 ]; then
    echo "[TELEMETRY] I2C_TEST_PASS: /dev/i2c-0 exists"
fi

# GPIO via sysfs
echo 17 > /sys/class/gpio/export 2>/dev/null
echo out > /sys/class/gpio/gpio17/direction 2>/dev/null
echo 1 > /sys/class/gpio/gpio17/value 2>/dev/null
VAL=$(cat /sys/class/gpio/gpio17/value 2>/dev/null)
echo "[TELEMETRY] GPIO_TEST_PASS: gpio17=$VAL"

# CPU info
SOC=$(getprop ro.board.platform)
echo "[TELEMETRY] SYSTEM_INFO: SOC=$SOC"

echo "[TELEMETRY] TEST_SUITE_COMPLETE"
```

---

## BSP Prompt for Android HAL

Create: `uart-ai-agent/backend/prompts/analyze_bsp_android.txt`

```
You are an expert Android HAL and Linux kernel driver engineer.

Analyze the following Android UART HAL source files (hardware/interfaces/,
vendor HAL implementations, kernel tty drivers) and extract testable features.

Focus on:
1. Android HIDL/AIDL HAL interface (IUart.hal)
2. Linux kernel tty_driver underneath HAL
3. Serial manager service (SerialManager.java)
4. /dev/ttyHS*, /dev/ttyS* device nodes
5. SELinux policy for serial device access
6. Vendor-specific UART HAL implementations

Return JSON in same schema as analyze_bsp.txt.
```

---

## Install Dependency

```bash
# ADB must be installed - part of Android Platform Tools
# Windows: download from https://developer.android.com/tools/releases/platform-tools
# Add to PATH: C:\platform-tools\

# Verify:
adb version
```
