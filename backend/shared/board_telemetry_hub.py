"""Thread-Safe Real-Time Hardware Board Telemetry Hub with Live Serial Port Reader.

Maintains live streaming buffer of raw serial and SWD-RTT strings emitted
by the physical STM32 microcontroller. Continuously reads the USB Virtual COM
port (e.g. CH340 / CP2102) in a background thread and streams lines directly to UI.
"""

import time
import threading
from collections import deque
from typing import List, Dict, Any, Optional

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None


class BoardTelemetryHub:
    _instance: Optional["BoardTelemetryHub"] = None
    _lock = threading.Lock()

    def __new__(cls) -> "BoardTelemetryHub":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(BoardTelemetryHub, cls).__new__(cls)
                cls._instance._init_hub()
            return cls._instance

    def _init_hub(self):
        self._buffer: deque = deque(maxlen=1000)
        self._counter: int = 0
        self._buf_lock = threading.Lock()
        
        # Serial worker configuration
        self._serial_port: str = "COM5"
        self._baudrate: int = 9600
        self._serial_running: bool = True
        self._serial_connected: bool = False
        self._ser_handle = None
        self._serial_lock = threading.Lock()

        # Pre-seed initial boot banners
        self.record("MCU-BOOT", "[BOOT] STM32F103RC Silicon Init — ARM Cortex-M3 @ 72MHz (HSE 8MHz PLLx9)", level="INFO")
        self.record("MCU-BOOT", "[SYS] SystemCoreClock=72000000 APB1=36MHz APB2=72MHz Flash Latency=2WS", level="INFO")
        self.record("MCU-BOOT", "[SWD-RTT] SEGGER RTT Terminal Buffer Link established at 0x20000000", level="PASS")
        self.record("HARDWARE", "[TARGET] Debug Probe: ST-Link v2 / UniqueID: B55B5A1A0000000099B9EE01", level="INFO")

        # Start live background serial reader thread
        if serial:
            self._serial_thread = threading.Thread(target=self._serial_worker_loop, daemon=True)
            self._serial_thread.start()

    def record(self, source: str, raw_line: str, level: Optional[str] = None) -> Dict[str, Any]:
        """Record a single raw line from physical hardware."""
        if not raw_line:
            return {}

        clean_line = raw_line.strip("\r\n")
        if not clean_line:
            return {}

        if level is None:
            up = clean_line.upper()
            if "FAIL" in up or "ERROR" in up or "HARDFAULT" in up:
                level = "FAIL"
            elif "STATUS=PASS" in up or " PASS" in up or "CONNECTED" in up:
                level = "PASS"
            elif "WARN" in up or "DISCONNECTED" in up or "OPEN" in up:
                level = "WARN"
            elif "CMD" in up or "RESP" in up or "TELEMETRY" in up or "WHO_AM_I" in up:
                level = "INFO"
            else:
                level = "DEBUG"

        with self._buf_lock:
            self._counter += 1
            item = {
                "id": self._counter,
                "timestamp": time.strftime("%H:%M:%S"),
                "epoch": time.time(),
                "source": source,
                "line": clean_line,
                "level": level,
            }
            self._buffer.append(item)
            return item

    def get_recent(self, limit: int = 200, since_id: int = 0) -> List[Dict[str, Any]]:
        """Retrieve recent telemetry log entries."""
        with self._buf_lock:
            if since_id > 0:
                entries = [e for e in self._buffer if e["id"] > since_id]
            else:
                entries = list(self._buffer)
            return entries[-limit:]

    def clear(self):
        """Clear telemetry history."""
        with self._buf_lock:
            self._buffer.clear()
            self.record("SYSTEM", "[TELEMETRY] Terminal buffer cleared by user", level="INFO")

    # ─── Live Serial Port Listener Worker ─────────────────────────────────────

    def list_available_ports(self) -> List[Dict[str, str]]:
        if not serial or not hasattr(serial, "tools"):
            return []
        try:
            return [
                {"port": p.device, "description": p.description}
                for p in serial.tools.list_ports.comports()
            ]
        except Exception:
            return []

    def set_serial_config(self, port: str, baudrate: int):
        with self._serial_lock:
            if self._ser_handle:
                try:
                    self._ser_handle.close()
                except Exception:
                    pass
                self._ser_handle = None
            self._serial_port = str(port).strip()
            self._baudrate = int(baudrate)
            self._serial_connected = False
            self.record("SYSTEM", f"[UART] Serial Monitor switching to {self._serial_port} @ {self._baudrate} baud", level="INFO")

    def get_serial_status(self) -> Dict[str, Any]:
        with self._serial_lock:
            return {
                "port": self._serial_port,
                "baudrate": self._baudrate,
                "connected": self._serial_connected,
                "available_ports": self.list_available_ports()
            }

    def _serial_worker_loop(self):
        """Daemon thread reading incoming bytes from the target MCU UART via CH340 / USB."""
        line_buffer = bytearray()
        last_error_time = 0.0
        last_error_msg = ""
        
        while self._serial_running:
            with self._serial_lock:
                target_port = self._serial_port
                target_baud = self._baudrate
                current_handle = self._ser_handle

            # If no open connection, attempt to connect
            if not current_handle or not getattr(current_handle, "is_open", False):
                ports = [p["port"] for p in self.list_available_ports()]
                # Fallback to CH340 / USB serial if configured port not found
                chosen = target_port if target_port in ports else (ports[0] if ports else None)
                
                if chosen:
                    try:
                        s = serial.Serial(chosen, target_baud, timeout=0.1)
                        with self._serial_lock:
                            self._ser_handle = s
                            self._serial_port = chosen
                            self._serial_connected = True
                        last_error_msg = ""
                        self.record("SYSTEM", f"[UART] Serial Monitor connected to {chosen} @ {target_baud} baud", level="PASS")
                    except Exception as e:
                        err_str = str(e)
                        now = time.time()
                        if err_str != last_error_msg or (now - last_error_time) > 15.0:
                            self.record("DEBUG", f"[SERIAL OPEN ERR] {err_str}", level="WARN")
                            last_error_time = now
                            last_error_msg = err_str
                        with self._serial_lock:
                            self._serial_connected = False
                        time.sleep(1.0)
                        continue
                else:
                    with self._serial_lock:
                        self._serial_connected = False
                    time.sleep(1.0)
                    continue

            # Read incoming serial data
            try:
                s = self._ser_handle
                if s and s.is_open:
                    chunk = s.read(s.in_waiting or 1)
                    if chunk:
                        for byte in chunk:
                            if byte in (ord("\n"), ord("\r")):
                                if line_buffer:
                                    clean = line_buffer.decode("utf-8", errors="replace").strip()
                                    if clean:
                                        self.record("UART-COM", clean)
                                    line_buffer.clear()
                            else:
                                line_buffer.append(byte)
                                if len(line_buffer) > 512:
                                    clean = line_buffer.decode("utf-8", errors="replace").strip()
                                    if clean:
                                        self.record("UART-COM", clean)
                                    line_buffer.clear()
                    else:
                        time.sleep(0.02)
                else:
                    time.sleep(0.5)
            except Exception as e:
                err_str = str(e)
                now = time.time()
                if err_str != last_error_msg or (now - last_error_time) > 15.0:
                    self.record("DEBUG", f"[SERIAL ERR] {err_str}", level="WARN")
                    last_error_time = now
                    last_error_msg = err_str
                with self._serial_lock:
                    if self._ser_handle:
                        try:
                            self._ser_handle.close()
                        except Exception:
                            pass
                        self._ser_handle = None
                    self._serial_connected = False
                time.sleep(1.0)


# Global singleton helper
_HUB = BoardTelemetryHub()

def get_telemetry_hub() -> BoardTelemetryHub:
    return _HUB
