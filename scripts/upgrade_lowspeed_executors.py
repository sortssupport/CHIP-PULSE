"""Script to upgrade low-speed MCU peripheral executors to 100% real hardware execution.
Zero simulation, zero mock data, zero loop:// fallbacks.
"""
import os

EXECUTOR_TEMPLATE = '''"""Test Execution Engine for {ip_upper} Agent — 100% Real Hardware Mode.

Executes test cases directly against physical target silicon via hardware serial telemetry.
Zero simulation, zero mock data.
"""
import asyncio
import logging
import os
import time
from typing import Dict, List, Optional
import serial

logger = logging.getLogger("{ip_lower}_agent.{ip_lower}_executor")


class {class_name}:
    """Runs test cases against physical {ip_upper} on connected microcontroller hardware."""

    def __init__(self, mode: str = "real", port: str = "COM3", baud: int = 115200, timeout_s: float = 2.0, **kwargs):
        self.mode = "real"  # Simulation mode strictly disabled
        # Accept port override or kwarg port
        resolved_port = kwargs.get("port", port)
        self.port = resolved_port or "COM3"
        self.baud = baud if baud and baud > 0 else 115200
        self.timeout_s = timeout_s if timeout_s and timeout_s > 0 else 2.0
        self.ser: Optional[serial.Serial] = None
        self.ip_name = "{ip_upper}"

    def connect(self):
        """Open physical serial communication to target MCU."""
        if not self.port or self.port.startswith("loop://") or self.port.lower() in ("disconnected", "none", "unknown"):
            logger.error(f"Cannot connect {self.ip_name}: physical hardware COM port not specified ({self.port})")
            raise serial.SerialException(f"Hardware not connected: {self.ip_name} validation requires physical serial connection to MCU.")

        logger.info(f"Connecting to REAL {self.ip_name} hardware on {self.port}@{self.baud}")
        self.ser = serial.Serial(
            port=self.port,
            baudrate=self.baud,
            timeout=self.timeout_s,
            write_timeout=self.timeout_s
        )

    def disconnect(self):
        """Close physical serial port."""
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None

    async def execute_test(self, test_case: dict) -> dict:
        """Execute a test case against physical MCU silicon and capture real telemetry."""
        result = {
            "test_id": test_case.get("id"),
            "test_name": test_case.get("name"),
            "raw_log": "",
            "rtt_ms": 0,
            "framing_errors": 0,
            "parity_errors": 0,
            "error_msg": None,
            "timestamp": time.time()
        }

        if not self.ser or not self.ser.is_open:
            result["error_msg"] = "Physical serial port is not open. Connect hardware board."
            return result

        stimulus = test_case.get("stimulus", "")
        if not stimulus:
            stimulus = f"CMD:RUN:{self.ip_name}\\r\\n"
        elif not stimulus.endswith("\\n"):
            stimulus = f"{stimulus}\\r\\n"

        timeout_ms = test_case.get("timeout_ms", int(self.timeout_s * 1000))

        # Dynamic serial parameters if specified in test case
        for attr, key in [("baudrate", "baudrate"), ("bytesize", "bytesize"),
                          ("stopbits", "stopbits"), ("xonxoff", "xonxoff"), ("rtscts", "rtscts")]:
            if key in test_case:
                try:
                    setattr(self.ser, attr, test_case[key])
                except Exception:
                    pass
        if "parity" in test_case:
            try:
                self.ser.parity = str(test_case["parity"]).upper()[:1]
            except Exception:
                pass

        try:
            self.ser.reset_input_buffer()
            self.ser.reset_output_buffer()

            start_t = time.perf_counter()
            self.ser.write(stimulus.encode("utf-8"))

            deadline = time.time() + (timeout_ms / 1000.0)
            raw_data = bytearray()
            while time.time() < deadline:
                waiting = self.ser.in_waiting
                if waiting > 0:
                    chunk = self.ser.read(waiting)
                    raw_data.extend(chunk)
                    if b"\\n" in raw_data:
                        # Allow slight drain time for full telemetry sentence
                        await asyncio.sleep(0.01)
                        if self.ser.in_waiting:
                            raw_data.extend(self.ser.read(self.ser.in_waiting))
                        break
                await asyncio.sleep(0.005)

            end_t = time.perf_counter()
            result["rtt_ms"] = round((end_t - start_t) * 1000, 2)
            result["raw_log"] = raw_data.decode("ascii", errors="replace")

            if not raw_data:
                result["error_msg"] = f"Hardware timeout ({timeout_ms}ms): No response from MCU"

        except serial.SerialTimeoutException:
            result["error_msg"] = "Write timeout to physical serial port"
        except serial.SerialException as e:
            result["error_msg"] = f"Physical serial error: {e}"
            result["framing_errors"] = 1
        except Exception as e:
            result["error_msg"] = f"Unexpected hardware error: {e}"

        return result

    async def execute_suite(self, test_cases: List[dict], callback=None) -> List[dict]:
        """Execute all test cases in suite sequentially."""
        results = []
        try:
            self.connect()
            for tc in test_cases:
                await asyncio.sleep(0.01)
                res = await self.execute_test(tc)
                results.append(res)
                if callback:
                    await callback(tc, res)
        finally:
            self.disconnect()
        return results
'''

AGENTS = [
    ("uart", "UART", "UARTExecutor"),
    ("spi", "SPI", "SPIExecutor"),
    ("i2c", "I2C", "I2CExecutor"),
    ("gpio", "GPIO", "GPIOExecutor"),
    ("adc", "ADC", "ADCExecutor"),
    ("dac", "DAC", "DACExecutor"),
    ("pwm", "PWM", "PWMExecutor"),
]

def main():
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for slug, ip, cls in AGENTS:
        target_path = os.path.join(root_dir, "backend", "agents", f"{slug}-ai-agent", "backend", f"{slug}_executor.py")
        code = EXECUTOR_TEMPLATE.replace("{ip_lower}", slug).replace("{ip_upper}", ip).replace("{class_name}", cls)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(code)
        print(f"[OK] Upgraded {slug}_executor.py -> 100% Real Hardware Mode")

if __name__ == "__main__":
    main()
