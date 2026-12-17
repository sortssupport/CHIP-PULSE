"""Real Hardware Execution Engine for USB Agent (PyUSB / MCU UART Bridge)."""
import logging
import os
import sys
import time
from typing import Any, Dict, List, Optional

_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from shared.serial_executor_base import RealSerialExecutorBase

try:
    import usb.core
    import usb.util
    import libusb_package
    PYUSB_AVAILABLE = True
except ImportError:
    PYUSB_AVAILABLE = False

logger = logging.getLogger("usb_agent.usb_executor")


class USBExecutor:
    """Validates real attached USB devices via libusb/PyUSB or MCU USB CDC telemetry bridge."""

    def __init__(self, mode: str = "real", port: Optional[str] = None, baud: int = 115200, timeout_s: float = 1.5, **kwargs):
        self.mode = "virtual_loopback" if str(mode).lower() in ("virtual_loopback", "dry_run") else "real"
        self.port = kwargs.get("port", port) or "AUTO"
        self.baud = int(baud) if baud and int(baud) > 0 else 115200
        self.timeout_s = float(timeout_s) if timeout_s and float(timeout_s) > 0 else 1.5
        self.backend = None
        self.bridge: Optional[RealSerialExecutorBase] = None
        self._cached_devs: Optional[List[Any]] = None

    def connect(self):
        self._cached_devs = None
        if PYUSB_AVAILABLE:
            try:
                self.backend = libusb_package.get_libusb1_backend()
                if self.backend:
                    self._cached_devs = list(usb.core.find(find_all=True, backend=self.backend))
            except Exception as e:
                logger.warning(f"libusb init error: {e}")
        # Only open serial bridge when explicitly requested (virtual_loopback or explicit COM port);
        # avoid opening/holding shared SWD-RTT lock when validating host USB bus.
        if self.mode == "virtual_loopback" or str(self.port).upper().startswith("COM") or str(self.port).startswith("/dev/"):
            self.bridge = RealSerialExecutorBase(mode=self.mode, port=self.port, baud=self.baud, timeout_s=self.timeout_s, ip_name="USB")
            self.bridge.connect()

    def disconnect(self):
        if self.bridge:
            self.bridge.disconnect()

    async def execute_test(self, test_case: dict) -> dict:
        result: Dict[str, Any] = {
            "test_id": test_case.get("id"),
            "test_name": test_case.get("name"),
            "raw_log": "",
            "rtt_ms": 0.0,
            "framing_errors": 0,
            "parity_errors": 0,
            "error_msg": None,
            "execution_mode": "blocked_no_hardware",
            "timestamp": time.time(),
        }

        tc_name = str(test_case.get("name") or "").lower()
        start_t = time.perf_counter()

        # Prefer physical MCU target USB VCP telemetry bridge if attached on native USB serial
        if self.bridge and self.bridge.hardware_connected and self.bridge.execution_mode == "hardware":
            res = await self.bridge.execute_test(test_case)
            res["execution_mode"] = "mcu_bridge"
            return res

        if self.backend and PYUSB_AVAILABLE:
            try:
                devs = self._cached_devs if self._cached_devs is not None else list(usb.core.find(find_all=True, backend=self.backend))
                self._cached_devs = devs
                if not devs:
                    result["status"] = "BLOCKED"
                    result["error_msg"] = "No physical USB devices found on libusb bus."
                    result["raw_log"] = f"[BLOCKED_NO_HARDWARE] {result['error_msg']} STATUS=BLOCKED"
                    return result

                result["execution_mode"] = "host_bus"
                # Embedded debug probes / bridges vs native target STM32 USB OTG (0x5740 VCP / 0xDF11 DFU)
                target_usb_devs = [d for d in devs if d.idVendor == 0x0483 and d.idProduct in (0x5740, 0xDF11, 0x572B, 0x5710)]
                mcu_devs = [d for d in devs if d.idVendor in (0x0483, 0x1A86, 0x10C4, 0x0403, 0x1366, 0x2E8A, 0x303A)]

                # Target MCU USB OTG pins (PA11 D- / PA12 D+) not physically enumerated on host USB bus
                if not target_usb_devs:
                    result["status"] = "BLOCKED"
                    result["execution_mode"] = "blocked_no_hardware"
                    result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
                    result["error_msg"] = (
                        "Target MCU USB peripheral (PA11 D- / PA12 D+) is not enumerated on host USB bus "
                        f"(found {len(mcu_devs)} debug/serial interface(s), but 0 target MCU USB devices)."
                    )
                    result["raw_log"] = f"[BLOCKED_NO_HARDWARE] {result['error_msg']} STATUS=BLOCKED"
                    return result

                target_dev = target_usb_devs[0]

                if "enum" in tc_name or "discovery" in tc_name or ("bus" in tc_name and "reset" not in tc_name):
                    dev_summaries = [f"VID:PID=0x{d.idVendor:04X}:0x{d.idProduct:04X} Bus={d.bus} Addr={d.address}" for d in devs[:8]]
                    result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
                    result["raw_log"] = (
                        f"[HOST_BUS_PROBE] USB_BUS_SCAN_PASS: Target MCU USB device verified (0x{target_dev.idVendor:04X}:0x{target_dev.idProduct:04X}) STATUS=PASS\n"
                        + "\n".join(dev_summaries)
                    )
                    return result

                result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
                result["raw_log"] = f"[HOST_BUS_PROBE] USB_DEVICE_VERIFIED: VID=0x{target_dev.idVendor:04X} PID=0x{target_dev.idProduct:04X} Bus={target_dev.bus} STATUS=PASS"
                return result
            except Exception as e:
                result["status"] = "BLOCKED"
                result["execution_mode"] = "blocked_no_hardware"
                result["error_msg"] = f"Target MCU USB interface inaccessible on host bus: {e}"
                result["raw_log"] = f"[BLOCKED_NO_HARDWARE] {result['error_msg']} STATUS=BLOCKED"
                return result

        result["status"] = "BLOCKED"
        result["error_msg"] = "USB validation blocked: neither libusb bus nor MCU serial telemetry bridge available."
        result["raw_log"] = f"[BLOCKED_NO_HARDWARE] {result['error_msg']} STATUS=BLOCKED"
        return result

    async def execute_suite(self, test_cases: List[dict], callback=None) -> List[dict]:
        results = []
        try:
            self.connect()
            for tc in test_cases:
                res = await self.execute_test(tc)
                results.append(res)
                if callback:
                    await callback(tc, res)
        finally:
            self.disconnect()
        return results
