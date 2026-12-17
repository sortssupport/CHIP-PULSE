"""Shared honest hardware serial / SWD-RTT executor base for MCU peripheral agents."""
import asyncio
import logging
import os
import re
import tempfile
import time
from typing import Any, Dict, List, Optional

import serial
import serial.tools.list_ports

logger = logging.getLogger("shared.serial_executor")
_SERIAL_LOCK_PATH = os.path.join(tempfile.gettempdir(), "mcu_com_port.lock")


class _CrossProcessSerialLock:
    """File lock serializing exclusive Windows/POSIX COM port opens across processes."""

    def __init__(self) -> None:
        self._fh = None

    def acquire(self, timeout: float = 60.0) -> bool:
        if self._fh is not None:
            return True
        deadline = time.monotonic() + timeout
        try:
            fh = open(_SERIAL_LOCK_PATH, "a+b")
            while True:
                try:
                    if os.name == "nt":
                        import msvcrt
                        fh.seek(0)
                        if os.path.getsize(_SERIAL_LOCK_PATH) == 0:
                            fh.write(b"\x00")
                            fh.flush()
                        fh.seek(0)
                        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self._fh = fh
                    return True
                except OSError:
                    if time.monotonic() >= deadline:
                        fh.close()
                        return False
                    time.sleep(0.05)
        except Exception:
            return False

    def release(self) -> None:
        fh = self._fh
        self._fh = None
        if fh is None:
            return
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            fh.close()
        except Exception:
            pass


def _discover_physical_serial_ports() -> List[Dict[str, str]]:
    """Enumerate real non-Bluetooth serial COM ports on the host."""
    ports = []
    for p in serial.tools.list_ports.comports():
        desc = (p.description or "").lower()
        hwid = (p.hwid or "").lower()
        if "bluetooth" in desc or "bthenum" in hwid:
            continue
        ports.append({
            "port": p.device,
            "description": p.description or "",
            "hwid": p.hwid or "",
            "vid": f"0x{p.vid:04X}" if p.vid else "",
            "pid": f"0x{p.pid:04X}" if p.pid else "",
        })
    return ports


class RealSerialExecutorBase:
    """Base executor for UART, SPI, I2C, CAN, GPIO, ADC, DAC, and PWM agents.

    Truthfulness guarantees:
    - In 'real' mode (default), NEVER silently falls back to virtual 'loop://' or
      fabricates '[TELEMETRY] ... STATUS=PASS'.
    - Attempts real physical USB-UART COM port first; if unavailable, probes
      optional PyOCD SWD-RTT channel if an ST-Link/DAPLink target is present and
      exposes a SEGGER RTT block; otherwise marks hardware disconnected and
      returns explicit BLOCKED status with remediation diagnostics.
    - Virtual loopback only runs when caller explicitly requests mode='virtual_loopback'
      or mode='dry_run', and tags every result with execution_mode='virtual_loopback'.
    """

    ip_name: str = "PERIPH"

    def __init__(
        self,
        mode: str = "real",
        port: Optional[str] = None,
        baud: int = 115200,
        timeout_s: float = 1.5,
        ip_name: Optional[str] = None,
        **kwargs,
    ):
        req_mode = str(mode or "real").strip().lower()
        if req_mode in ("virtual_loopback", "dry_run"):
            self.mode = "virtual_loopback"
        else:
            self.mode = "real"

        raw_port = kwargs.get("port", port)
        self.requested_port = str(raw_port).strip() if raw_port else ""
        self.port = self.requested_port
        self.baud = int(baud) if baud and int(baud) > 0 else 115200
        self.timeout_s = float(timeout_s) if timeout_s and float(timeout_s) > 0 else 1.5
        if ip_name:
            self.ip_name = ip_name

        self.ser: Optional[serial.Serial] = None
        self.hardware_connected: bool = False
        self.execution_mode: str = "blocked_no_hardware"
        self.connect_error: Optional[str] = None
        self.swd_probe_detected: Optional[str] = None
        self._rtt_active: bool = False
        self._rtt_session = None
        self._rtt_handle: Optional[Dict[str, Any]] = None
        self._serial_lock = _CrossProcessSerialLock()
        self.diagnostic_hint: Optional[str] = None

    def _resolve_target_port(self) -> Optional[str]:
        """Resolve an explicit COM port or auto-detect a non-Bluetooth USB-UART port."""
        available = _discover_physical_serial_ports()
        avail_names = {p["port"].upper(): p["port"] for p in available}

        req_upper = self.requested_port.upper()
        # Treat empty, AUTO, SWD placeholders, or disallowed loop:// in real mode as auto-discovery
        placeholders = {"", "AUTO", "NONE", "N/A", "UNKNOWN", "DISCONNECTED", "SWD", "SWD DEBUG CHANNEL"}
        if req_upper.startswith("LOOP://") and self.mode == "real":
            placeholders.add(req_upper)

        if req_upper not in placeholders:
            com_match = re.search(r"\b(COM\d+)\b", self.requested_port, re.IGNORECASE)
            candidate = com_match.group(1).upper() if com_match else self.requested_port
            if candidate.upper() in avail_names or candidate.startswith("/dev/"):
                return avail_names.get(candidate.upper(), candidate)
            self.connect_error = (
                f"Configured serial port '{self.requested_port}' not found among physical non-Bluetooth COM ports "
                f"({', '.join(avail_names.keys()) or 'none connected'})."
            )
            return None

        if available:
            # Prefer known USB-UART chips (CP210x, FTDI, CH340, STLink VCP)
            for p in available:
                d = p["description"].lower()
                if any(k in d for k in ("usb", "cp210", "ch340", "ftdi", "stlink", "uart", "cdc")):
                    return p["port"]
            return available[0]["port"]

        return None

    def _detect_swd_probe(self) -> Optional[str]:
        """Detect if a PyOCD SWD debug probe is attached (non-destructive probe list check)."""
        try:
            from pyocd.core.helpers import ConnectHelper
            from shared.swd_debugger import get_shared_probe_lock

            lock = get_shared_probe_lock()
            if not lock.acquire(blocking=True, timeout=2.0):
                return None
            try:
                for _ in range(3):
                    probes = ConnectHelper.get_all_connected_probes(unique_id=None, blocking=False)
                    if probes:
                        p = probes[0]
                        return f"{getattr(p, 'description', 'Debug Probe')} ({getattr(p, 'unique_id', '')})"
                    time.sleep(0.15)
            finally:
                lock.release()
        except Exception:
            pass
        return None

    def _probe_serial_ping(self, ser_obj: serial.Serial) -> bool:
        """Send quick PING handshake on COM port to verify MCU TX/RX wiring is live."""
        try:
            ser_obj.reset_input_buffer()
            ser_obj.reset_output_buffer()
            ser_obj.write(b"PING\r\n")
            deadline = time.monotonic() + 0.25
            buf = bytearray()
            while time.monotonic() < deadline:
                if ser_obj.in_waiting:
                    buf.extend(ser_obj.read(ser_obj.in_waiting))
                    if b"PONG" in buf or b"[RESP]" in buf or b"\n" in buf:
                        return True
                time.sleep(0.015)
            return len(buf) > 0
        except Exception:
            return False

    def connect(self):
        """Open real physical serial port (or explicit virtual dry-run if requested)."""
        self.ser = None
        self.hardware_connected = False
        self.connect_error = None
        self.execution_mode = "blocked_no_hardware"
        self.diagnostic_hint = None

        if self.mode == "virtual_loopback":
            try:
                self.ser = serial.serial_for_url("loop://", timeout=self.timeout_s)
                self.port = "loop://"
                self.hardware_connected = True
                self.execution_mode = "virtual_loopback"
                logger.info(f"[{self.ip_name}] Opened explicit virtual loopback dry-run channel.")
                return
            except Exception as e:
                self.connect_error = f"Virtual loopback init failed: {e}"
                return

        resolved = self._resolve_target_port()
        com_was_silent = False
        if resolved:
            self._serial_lock.acquire(timeout=60.0)
            try:
                candidate_ser = serial.Serial(
                    port=resolved,
                    baudrate=self.baud,
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=self.timeout_s,
                    write_timeout=self.timeout_s,
                )
                if self._probe_serial_ping(candidate_ser):
                    self.ser = candidate_ser
                    self.port = resolved
                    self.hardware_connected = True
                    self.execution_mode = "hardware"
                    logger.info(f"[{self.ip_name}] Connected to physical USB-UART port {self.port} @ {self.baud} baud")
                    return

                # COM opened cleanly, but 0 bytes returned from MCU -> probe SWD-RTT before failing over
                com_was_silent = True
                try:
                    candidate_ser.close()
                except Exception:
                    pass
                self._serial_lock.release()
                self.diagnostic_hint = (
                    f"{resolved} opened but MCU returned 0 bytes to PING. "
                    f"If using Arduino Nano RST=GND CH340 bridge, connect Nano TX1->STM32 TX (PA9) and Nano RX0->STM32 RX (PA10) with common GND."
                )
                logger.warning(f"[{self.ip_name}] {self.diagnostic_hint}")
            except Exception as e:
                self._serial_lock.release()
                self.ser = None
                self.connect_error = f"Failed to open physical serial port {resolved}: {e}"
                logger.warning(f"[{self.ip_name}] {self.connect_error}")

        # No usable physical serial response -> open ST-Link SWD SEGGER RTT transport
        self._rtt_active = False
        try:
            try:
                from .swd_debugger import swd_debugger
            except ImportError:
                from swd_debugger import swd_debugger  # type: ignore

            rtt_handle = swd_debugger.open_rtt_session()
            if rtt_handle and rtt_handle.get("target_connected"):
                probe_desc = rtt_handle.get("probe", {}).get("description", "ST-Link Probe") if isinstance(rtt_handle.get("probe"), dict) else str(rtt_handle.get("probe", "ST-Link Probe"))
                self.swd_probe_detected = probe_desc
                if rtt_handle.get("rtt_found"):
                    self._rtt_handle = rtt_handle
                    self._rtt_active = True
                    self.hardware_connected = True
                    self.execution_mode = "hardware_swd_rtt"
                    self.port = f"SWD-RTT ({rtt_handle.get('cb_hex', 'SRAM')})"
                    self.connect_error = None
                    logger.info(f"[{self.ip_name}] [TRANSPORT: SWD-RTT] Physical USB-UART unavailable. Connected directly over 2-wire SWD SEGGER RTT @ {self.port}")
                    return
                else:
                    swd_debugger.close_rtt_session(rtt_handle)
                    self.connect_error = "SWD probe detected, but no SEGGER RTT control block found in SRAM. (Ensure validation firmware is flashed to MCU)."
            else:
                self.swd_probe_detected = self._detect_swd_probe()
        except Exception as rtt_err:
            logger.debug(f"[{self.ip_name}] SWD-RTT check skipped: {rtt_err}")

        # If COM port exists without RTT firmware (e.g. third-party COM firmware), keep COM usable
        if com_was_silent and resolved:
            self._serial_lock.acquire(timeout=60.0)
            try:
                self.ser = serial.Serial(
                    port=resolved,
                    baudrate=self.baud,
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=self.timeout_s,
                    write_timeout=self.timeout_s,
                )
                self.port = resolved
                self.hardware_connected = True
                self.execution_mode = "hardware"
                return
            except Exception as e:
                self._serial_lock.release()
                self.connect_error = f"Failed to reopen {resolved}: {e}"

        if not self.connect_error:
            if self.swd_probe_detected:
                self.connect_error = (
                    f"No physical USB-UART COM bridge response (SWD probe '{self.swd_probe_detected}' attached, "
                    f"but no SEGGER RTT control block found in SRAM)."
                )
            else:
                self.connect_error = (
                    f"No physical USB-UART serial port connected for {self.ip_name} hardware validation."
                )
        logger.warning(f"[{self.ip_name}] {self.connect_error}")

    def disconnect(self):
        """Close physical serial/SWD-RTT port and release cross-process locks cleanly."""
        self._rtt_active = False
        if self._rtt_handle is not None:
            try:
                try:
                    from .swd_debugger import swd_debugger
                except ImportError:
                    from swd_debugger import swd_debugger  # type: ignore
                swd_debugger.close_rtt_session(self._rtt_handle)
            except Exception:
                pass
            self._rtt_handle = None
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None
        self._serial_lock.release()

    def _build_stimulus(self, test_case: dict, challenge_meta: Dict[str, Any]) -> str:
        """Assemble command stimulus with optional INST= and NONCE= challenge tokens."""
        raw = str(test_case.get("stimulus", "") or "").strip()
        if not raw:
            raw = f"CMD:RUN:{self.ip_name}"

        if raw.upper().startswith("CMD:"):
            inst = str(test_case.get("instance") or "").strip().upper()
            if inst and "INST=" not in raw:
                raw = f"{raw} INST={inst}"
            if test_case.get("challenge", True) and challenge_meta.get("nonce") and "NONCE=" not in raw:
                raw = f"{raw} NONCE={challenge_meta['nonce']}"

        return f"{raw}\r\n"

    async def apply_pinmux_phase(self, deinit_instances: Optional[List[str]] = None, mux_instance: Optional[str] = None) -> List[Dict[str, Any]]:
        """Issue CMD:DEINIT:<INST> and CMD:MUX:<INST> commands before running an isolated phase."""
        logs: List[Dict[str, Any]] = []
        cmds: List[str] = []
        for inst in (deinit_instances or []):
            cmds.append(f"CMD:DEINIT:{str(inst).upper()}")
        if mux_instance:
            cmds.append(f"CMD:MUX:{str(mux_instance).upper()}")
        for idx, cmd in enumerate(cmds, 1):
            tc = {
                "id": f"PINMUX-{idx:02d}",
                "name": cmd,
                "stimulus": cmd,
                "expected": "STATUS=",
                "timeout_ms": 600,
                "challenge": False,
            }
            logs.append(await self.execute_test(tc))
        return logs

    async def execute_test(self, test_case: dict) -> dict:
        """Execute a single test case against physical hardware (or explicit virtual dry-run)."""
        try:
            from .eval_utils import build_challenge_metadata
        except ImportError:
            from eval_utils import build_challenge_metadata  # type: ignore

        challenge_meta = build_challenge_metadata(self.ip_name, test_case)
        result: Dict[str, Any] = {
            "test_id": test_case.get("id"),
            "test_name": test_case.get("name"),
            "instance": test_case.get("instance"),
            "challenge": challenge_meta,
            "raw_log": "",
            "rtt_ms": 0.0,
            "framing_errors": 0,
            "parity_errors": 0,
            "error_msg": None,
            "execution_mode": self.execution_mode,
            "hardware_connected": self.hardware_connected,
            "port": self.port or "DISCONNECTED",
            "swd_probe": self.swd_probe_detected,
            "timestamp": time.time(),
        }

        stimulus = self._build_stimulus(test_case, challenge_meta)
        timeout_ms = int(test_case.get("timeout_ms", int(self.timeout_s * 1000)))

        # Transport path 1: Live 2-wire SWD SEGGER RTT SRAM ring buffers
        if self._rtt_active and self.hardware_connected and self.execution_mode == "hardware_swd_rtt":
            try:
                try:
                    from .swd_debugger import swd_debugger
                except ImportError:
                    from swd_debugger import swd_debugger  # type: ignore

                start_t = time.perf_counter()
                ex_res = await asyncio.to_thread(
                    swd_debugger.rtt_exchange,
                    stimulus,
                    max(0.15, timeout_ms / 1000.0),
                    self._rtt_handle,
                )
                result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
                if ex_res.get("error") and not ex_res.get("data"):
                    result["status"] = "FAIL"
                    result["error_msg"] = ex_res.get("error")
                    result["raw_log"] = f"[ERROR] {result['error_msg']}. STATUS=FAIL\r\n"
                    return result

                combined = ex_res.get("data") or ""
                if combined:
                    result["raw_log"] = f"[SWD-RTT] {combined}"
                else:
                    result["status"] = "FAIL"
                    result["error_msg"] = f"Hardware SWD-RTT timeout ({timeout_ms}ms)"
                    result["raw_log"] = f"[SWD-RTT] [TIMEOUT] No SWD-RTT response within {timeout_ms}ms. STATUS=FAIL\r\n"
                return result
            except Exception as rtt_exec_err:
                result["status"] = "FAIL"
                result["error_msg"] = f"SWD-RTT transport error: {rtt_exec_err}"
                result["raw_log"] = f"[SWD-RTT] [ERROR] {result['error_msg']}. STATUS=FAIL\r\n"
                return result

        if not self.ser or not self.ser.is_open or not self.hardware_connected:
            msg = self.connect_error or f"Port '{self.port or 'UNASSIGNED'}' not connected to physical hardware"
            result["status"] = "BLOCKED"
            result["execution_mode"] = "blocked_no_hardware"
            result["hardware_connected"] = False
            result["error_msg"] = msg
            result["raw_log"] = f"[BLOCKED_NO_HARDWARE] {msg}. STATUS=BLOCKED\r\n"
            return result

        is_loop = self.execution_mode == "virtual_loopback" or str(getattr(self.ser, "port", "")).startswith("loop://")

        if not is_loop:
            for attr, key in [
                ("baudrate", "baudrate"),
                ("bytesize", "bytesize"),
                ("stopbits", "stopbits"),
                ("xonxoff", "xonxoff"),
                ("rtscts", "rtscts"),
            ]:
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
            self.ser.write(stimulus.encode("utf-8", errors="replace"))

            if is_loop:
                # Explicit dry-run sends back the stimulus frame tagged [VIRTUAL_DRY_RUN], NOT synthetic STATUS=PASS
                dry_echo = f"[VIRTUAL_DRY_RUN] ECHO:{stimulus.strip()}\r\n"
                self.ser.write(dry_echo.encode("utf-8", errors="replace"))

            deadline = time.time() + (timeout_ms / 1000.0)
            raw_data = bytearray()
            while time.time() < deadline:
                waiting = self.ser.in_waiting
                if waiting > 0:
                    chunk = self.ser.read(waiting)
                    raw_data.extend(chunk)
                    if b"\n" in raw_data:
                        await asyncio.sleep(0.004)
                        if self.ser.in_waiting:
                            raw_data.extend(self.ser.read(self.ser.in_waiting))
                        break
                await asyncio.sleep(0.002 if is_loop else 0.005)

            end_t = time.perf_counter()
            result["rtt_ms"] = round((end_t - start_t) * 1000, 2)
            decoded_resp = raw_data.decode("ascii", errors="replace")

            if decoded_resp:
                result["raw_log"] = f"[COM:{self.port}] {decoded_resp}"
            else:
                result["status"] = "FAIL"
                result["error_msg"] = f"Hardware timeout ({timeout_ms}ms): No response from target on {self.port}"
                result["raw_log"] = f"[COM:{self.port}] [TIMEOUT] No response within {timeout_ms}ms. STATUS=FAIL\r\n"

        except serial.SerialTimeoutException:
            result["status"] = "FAIL"
            result["error_msg"] = f"Write timeout on physical serial port {self.port}"
            result["raw_log"] = f"[COM:{self.port}] [TIMEOUT] Write timeout. STATUS=FAIL\r\n"
        except serial.SerialException as e:
            result["status"] = "FAIL"
            result["error_msg"] = f"Physical serial error on {self.port}: {e}"
            result["raw_log"] = f"[COM:{self.port}] [ERROR] Serial error: {e}. STATUS=FAIL\r\n"
            result["framing_errors"] = 1
        except Exception as e:
            result["status"] = "FAIL"
            result["error_msg"] = f"Unexpected hardware execution error: {e}"
            result["raw_log"] = f"[COM:{self.port}] [ERROR] Unexpected error: {e}. STATUS=FAIL\r\n"

        return result

    async def execute_suite(self, test_cases: List[dict], callback=None) -> List[dict]:
        """Execute all test cases sequentially against attached hardware."""
        results = []
        try:
            self.connect()
            for tc in test_cases:
                if self.hardware_connected:
                    await asyncio.sleep(0.005)
                res = await self.execute_test(tc)
                results.append(res)
                if callback:
                    await callback(tc, res)
        finally:
            self.disconnect()
        return results

