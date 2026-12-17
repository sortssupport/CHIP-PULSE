# STEP 2 — Linux SSH Deploy (Raspberry Pi / SBC)

**File to modify:** `flasher-ai-agent/backend/universal_flasher.py`

## Install Dependency First

```bash
pip install paramiko
```

---

## Code to Add in universal_flasher.py

```python
import paramiko
import os

def flash_linux_ssh(self, board_info: dict, script_path: str) -> dict:
    """
    Deploy and run a Python test script on a Linux SBC (Raspberry Pi)
    via SSH/SFTP. Returns stdout telemetry output.
    """
    host     = board_info.get("sshHost", "raspberrypi.local")
    port     = board_info.get("sshPort", 22)
    username = board_info.get("sshUser", "pi")
    password = board_info.get("sshPassword", "raspberry")
    remote   = f"/tmp/bsp_test_{os.path.basename(script_path)}"

    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, port=port, username=username,
                    password=password, timeout=10)

        # Upload via SFTP
        sftp = ssh.open_sftp()
        sftp.put(script_path, remote)
        sftp.close()

        # Run the test script
        _, stdout, stderr = ssh.exec_command(
            f"python3 {remote} 2>&1", timeout=30
        )
        output = stdout.read().decode("utf-8", errors="replace")
        ssh.close()

        return {
            "status":  "success",
            "method":  "SSH",
            "host":    host,
            "output":  output
        }
    except Exception as e:
        return {"status": "error", "method": "SSH", "error": str(e)}
```

---

## Wire into Main Flash Router

Find the existing `flash()` or `program_firmware()` method and add:

```python
runtime = board_info.get("runtimeEnvironment", "bare-metal")

if runtime == "linux":
    return self.flash_linux_ssh(board_info, firmware_path)

elif "stm32" in mcu.lower():
    # existing PyOCD path
    ...

elif "esp" in mcu.lower():
    # existing esptool path
    ...
```

---

## Python Test Script Generator for Linux

Instead of compiling C to HEX, for Linux boards generate a Python script:

```python
def generate_linux_test_script(self, board_info, selected_ips):
    """Generate a Python test script for Linux SBC targets."""
    lines = [
        "#!/usr/bin/env python3",
        "# AI-Generated BSP Test Script for Linux",
        f"# Target: {board_info.get('targetMcu', 'Unknown')}",
        "import subprocess, os, time",
        "",
    ]
    if "UART Agent" in selected_ips:
        lines += [
            "# --- UART Test ---",
            "import serial",
            "try:",
            "    s = serial.Serial('/dev/ttyS0', 115200, timeout=1)",
            "    s.write(b'[TELEMETRY] UART_TEST_START\\r\\n')",
            "    resp = s.read(64)",
            "    print('[TELEMETRY] UART_TEST_PASS:', resp)",
            "    s.close()",
            "except Exception as e:",
            "    print('[TELEMETRY] UART_ERROR:', e)",
            "",
        ]
    if "GPIO Agent" in selected_ips:
        lines += [
            "# --- GPIO Test (RPi.GPIO) ---",
            "try:",
            "    import RPi.GPIO as GPIO",
            "    GPIO.setmode(GPIO.BCM)",
            "    GPIO.setup(17, GPIO.OUT)",
            "    GPIO.output(17, GPIO.HIGH)",
            "    val = GPIO.input(17)",
            "    print('[TELEMETRY] GPIO_TEST_PASS: pin17=', val)",
            "    GPIO.cleanup()",
            "except Exception as e:",
            "    print('[TELEMETRY] GPIO_ERROR:', e)",
            "",
        ]
    if "I2C Agent" in selected_ips:
        lines += [
            "# --- I2C Test (smbus2) ---",
            "try:",
            "    import smbus2",
            "    bus = smbus2.SMBus(1)",
            "    bus.write_byte(0x68, 0x00)",
            "    print('[TELEMETRY] I2C_TEST_PASS: addr=0x68 ACK')",
            "except Exception as e:",
            "    print('[TELEMETRY] I2C_ERROR:', e)",
            "",
        ]
    lines.append("print('[TELEMETRY] TEST_SUITE_COMPLETE')")
    return "\n".join(lines)
```

---

## SSH Config Fields Expected in board_info JSON

```json
{
  "targetMcu": "BCM2711",
  "boardName": "Raspberry Pi 4B",
  "runtimeEnvironment": "linux",
  "sshHost": "192.168.1.100",
  "sshPort": 22,
  "sshUser": "pi",
  "sshPassword": "raspberry"
}
```
