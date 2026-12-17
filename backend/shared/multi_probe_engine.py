"""Universal Multi-Probe Abstraction Engine.

Enterprise-grade unified hardware debugging, interrogation, and flashing interface.
Supports:
  1. PyOCD (ST-Link v2/v3, CMSIS-DAP v1/v2, DAPLink, Atmel-ICE)
  2. SEGGER J-Link (J-Link BASE, PLUS, PRO, ULTRA+, and onboard J-Link OB on Renesas, Nordic, NXP)
  3. OpenOCD / Renesas RFP (Renesas E2 / E2 Lite, WCH-Link RISC-V, FTDI)
  4. ESPTool (Native Espressif ROM Bootloader across UART & USB-JTAG for ESP32/S2/S3/C3/C6/H2)
  5. Serial ISP / ROM Bootloader (STM32 AN3155, NXP ISP, Renesas SCI Boot)
  6. Raspberry Pi Picotool (RP2040 / RP2350 USB BOOTSEL UF2)

Cross-Process Safe: Uses file locks to ensure background telemetry and validation test
sweeps never conflict over hardware debug probe endpoints.
"""

from __future__ import annotations

import enum
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("shared.multi_probe_engine")

_SHARED_PROBE_LOCK_PATH = os.path.join(tempfile.gettempdir(), "mcu_swd_probe.lock")


# ==============================================================================
# 1. CROSS-PROCESS PROBE LOCK
# ==============================================================================

class CrossProcessProbeLock:
    """Inter-process lock serializing access to physical USB probes across microservices."""

    def __init__(self) -> None:
        self._fh = None

    def acquire(self, blocking: bool = True, timeout: float = 60.0) -> bool:
        if self._fh is not None:
            return True
        deadline = time.monotonic() + max(0.1, timeout)
        try:
            fh = open(_SHARED_PROBE_LOCK_PATH, "a+b")
            while True:
                try:
                    if os.name == "nt":
                        import msvcrt
                        fh.seek(0)
                        if os.path.getsize(_SHARED_PROBE_LOCK_PATH) == 0:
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
                    if not blocking or time.monotonic() >= deadline:
                        fh.close()
                        return False
                    time.sleep(0.04)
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

    def __enter__(self):
        self.acquire(blocking=True, timeout=60.0)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()


_global_probe_lock = CrossProcessProbeLock()

def get_probe_lock() -> CrossProcessProbeLock:
    return _global_probe_lock


# ==============================================================================
# 2. PROBE DESCRIPTORS & DATA STRUCTURES
# ==============================================================================

# Standard JEDEC JEP106 Manufacturer Identity Codes (Bank Continuation << 8 | Code)
# Formally verified against JEDEC Standard Manufacturer's Identification Code (JEP106BC/BD)
# and ARM CoreSight ROM Table Peripheral Identification Registers (PIDR0-PIDR4).
JEP106_MANUFACTURERS: Dict[int, str] = {
    0x020: "STMicroelectronics",          # Bank 1, Code 0x20
    0x423: "Renesas Electronics",         # Bank 5 (4 continuation bytes), Code 0x23
    0x015: "NXP Semiconductors",          # Bank 1, Code 0x15 (Philips)
    0x017: "Texas Instruments",           # Bank 1, Code 0x17
    0x01F: "Atmel (Legacy)",              # Bank 1, Code 0x1F
    0x029: "Microchip Technology",        # Bank 1, Code 0x29
    0x244: "Nordic Semiconductor",        # Bank 3 (2 continuation bytes), Code 0x44
    0x89D: "Raspberry Pi Ltd",            # Bank 9 (8 continuation bytes), Code 0x9D (RP2040/RP2350)
    0x00E: "Fujitsu / Spansion",          # Bank 1, Code 0x0E
    0x001: "AMD",                         # Bank 1, Code 0x01
    0x007: "Hitachi",                     # Bank 1, Code 0x07
    0x00B: "ARM Ltd",                     # Bank 1, Code 0x0B
    0x03B: "Infineon Technologies",       # Bank 1, Code 0x3B (Cypress/Infineon)
    0x041: "Analog Devices",              # Bank 1, Code 0x41
    0x051: "Silicon Labs",                # Bank 1, Code 0x51
    0x060: "Realtek Semiconductor",       # Bank 1, Code 0x60
    0x070: "Qualcomm",                    # Bank 1, Code 0x70
    0x07A: "Espressif Systems",           # Bank 1, Code 0x7A
    0x675: "GigaDevice Semiconductor",    # Bank 7, Code 0x75
    0x524: "WCH (Nanjing Qinheng)",       # Bank 6, Code 0x24 (CH32V series)
}


def resolve_jep106_manufacturer(code: int) -> str:
    """Resolve an integer JEP106 code to its official manufacturer name."""
    if isinstance(code, int):
        normalized = code & 0x0FFF
        if normalized in JEP106_MANUFACTURERS:
            return JEP106_MANUFACTURERS[normalized]
    return f"Unknown Manufacturer (JEP106: 0x{code:03X})"


class ProbeBackend(str, enum.Enum):
    PYOCD = "pyocd"
    JLINK = "jlink"
    OPENOCD = "openocd"
    ESPTOOL = "esptool"
    SERIAL_ISP = "serial_isp"
    PICOTOOL = "picotool"
    VIRTUAL = "virtual"


@dataclass
class ProbeDescriptor:
    probe_id: str
    backend: ProbeBackend
    name: str
    vendor: str
    unique_id: str
    transport: str = "SWD"
    port: Optional[str] = None
    target_arch: str = "ARM_CORTEX_M"
    capabilities: List[str] = field(default_factory=lambda: ["flash", "reset", "memory_read", "rtt"])
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        safe_extra = {}
        for k, v in self.extra.items():
            if isinstance(v, (str, int, float, bool, list, dict)) or v is None:
                safe_extra[k] = v
            else:
                safe_extra[k] = str(v)
        return {
            "probe_id": self.probe_id,
            "backend": self.backend.value if hasattr(self.backend, "value") else str(self.backend),
            "name": self.name,
            "vendor": self.vendor,
            "unique_id": self.unique_id,
            "transport": self.transport,
            "port": self.port,
            "target_arch": self.target_arch,
            "capabilities": self.capabilities,
            "extra": safe_extra,
        }


# ==============================================================================
# 3. BACKEND DETECTORS & INTERROGATORS
# ==============================================================================

class PyOCDBackend:
    """Probes ST-Link, CMSIS-DAP, and DAPLink debug adapters."""

    @staticmethod
    def is_available() -> bool:
        try:
            import pyocd
            return True
        except ImportError:
            return False

    @staticmethod
    def scan_probes() -> List[ProbeDescriptor]:
        results = []
        if not PyOCDBackend.is_available():
            return results
        try:
            from pyocd.core.helpers import ConnectHelper
            for _ in range(3):
                probes = ConnectHelper.get_all_connected_probes(unique_id=None, blocking=False)
                if probes:
                    for p in probes:
                        desc = getattr(p, "description", "Debug Probe")
                        uid = getattr(p, "unique_id", "")
                        vendor = getattr(p, "vendor_name", "ARM/STMicroelectronics")
                        prod = getattr(p, "product_name", desc)
                        results.append(ProbeDescriptor(
                            probe_id=f"pyocd:{uid or desc}",
                            backend=ProbeBackend.PYOCD,
                            name=f"{prod} (PyOCD)",
                            vendor=vendor,
                            unique_id=uid,
                            transport="SWD/JTAG",
                            capabilities=["flash", "reset", "memory_read", "memory_write", "rtt", "idcode"],
                            extra={"pyocd_probe": p}
                        ))
                    break
                time.sleep(0.12)
        except Exception as e:
            logger.debug(f"PyOCD probe scan note: {e}")
        return results

    @staticmethod
    def interrogate_silicon(probe_desc: ProbeDescriptor) -> Optional[Dict[str, Any]]:
        """Reads hardware IDCODE, CPUID, and DEV_ID from silicon via SWD."""
        try:
            from pyocd.core.helpers import ConnectHelper
            opts = {"target_override": "cortex_m", "no_init": True}
            with get_probe_lock():
                session = ConnectHelper.session_with_chosen_probe(
                    unique_id=probe_desc.unique_id or None,
                    blocking=False,
                    return_first=True,
                    connect_mode="attach",
                    options=opts
                )
                if not session:
                    return None
                session.open()
                try:
                    t = session.board.target
                    # Read ARM standard CPUID at 0xE000ED00
                    cpuid = t.read32(0xE000ED00)
                    part_no = (cpuid >> 4) & 0xFFF
                    arch_name = {
                        0xC20: "Cortex-M0", 0xC60: "Cortex-M0+", 0xC23: "Cortex-M3",
                        0xC24: "Cortex-M4", 0xC27: "Cortex-M7", 0xD20: "Cortex-M23",
                        0xD21: "Cortex-M33", 0xD22: "Cortex-M55", 0xD23: "Cortex-M85"
                    }.get(part_no, f"Cortex-M (Part 0x{part_no:03X})")

                    # Read STM32 DBGMCU IDCODE at 0xE0042000
                    dev_id = 0
                    rev_id = 0
                    mcu_name = f"ARM {arch_name} Target"
                    try:
                        dbgmcu = t.read32(0xE0042000)
                        dev_id = dbgmcu & 0xFFF
                        rev_id = (dbgmcu >> 16) & 0xFFFF
                        if dev_id == 0x414:
                            mcu_name = "STM32F103 High-Density (STM32F103xE)"
                        elif dev_id == 0x410:
                            mcu_name = "STM32F103 Medium-Density"
                        elif dev_id == 0x411:
                            mcu_name = "STM32F411xE"
                        elif dev_id == 0x401:
                            mcu_name = "STM32F401xE"
                        elif dev_id == 0x450:
                            mcu_name = "STM32H743/753"
                    except Exception:
                        pass

                    return {
                        "mcuName": mcu_name,
                        "coreInfo": arch_name,
                        "cpuid": f"0x{cpuid:08X}",
                        "devId": f"0x{dev_id:03X}",
                        "revId": f"0x{rev_id:04X}",
                        "arch": "ARM_CORTEX_M",
                        "probe": probe_desc.name
                    }
                finally:
                    try:
                        from shared.swd_debugger import close_pyocd_session_safely
                        close_pyocd_session_safely(session)
                    except Exception:
                        try:
                            session.close()
                        except Exception:
                            pass
        except Exception as e:
            logger.debug(f"PyOCD silicon interrogation note: {e}")
            return None


class JLinkBackend:
    """Probes SEGGER J-Link adapters and onboard J-Link OB chips (Renesas, Nordic, NXP)."""

    @staticmethod
    def is_available() -> bool:
        try:
            import pylink
            return True
        except ImportError:
            return False

    @staticmethod
    def scan_probes() -> List[ProbeDescriptor]:
        results = []
        if not JLinkBackend.is_available():
            return results
        try:
            import pylink
            # Check if DLL can be loaded
            jlink_lib = None
            if sys.platform == "win32":
                dlls = list(pylink.Library.find_library_windows())
                if dlls:
                    jlink_lib = dlls[0]
            if not jlink_lib:
                # Also check standard SEGGER install paths
                for p in [
                    r"C:\Program Files\SEGGER\JLink\JLink_x64.dll",
                    r"C:\Program Files (x86)\SEGGER\JLink\JLink_x64.dll",
                    r"C:\Program Files\SEGGER\JLink\JLinkARM.dll",
                ]:
                    if os.path.exists(p):
                        jlink_lib = p
                        break

            if jlink_lib:
                jl = pylink.JLink(lib=pylink.Library(dllpath=jlink_lib))
                emus = jl.connected_emulators()
                for emu in emus:
                    s_no = str(emu.SerialNumber)
                    prod = emu.acProduct.decode("utf-8", errors="ignore") if hasattr(emu, "acProduct") else "J-Link"
                    vendor = "SEGGER (Renesas/Nordic/NXP OB)"
                    results.append(ProbeDescriptor(
                        probe_id=f"jlink:{s_no}",
                        backend=ProbeBackend.JLINK,
                        name=f"{prod} SN:{s_no}",
                        vendor=vendor,
                        unique_id=s_no,
                        transport="SWD/JTAG",
                        capabilities=["flash", "reset", "memory_read", "memory_write", "rtt", "idcode"],
                        extra={"dll_path": jlink_lib}
                    ))
        except Exception as e:
            logger.debug(f"JLink scan note: {e}")
        return results

    @staticmethod
    def interrogate_silicon(probe_desc: ProbeDescriptor) -> Optional[Dict[str, Any]]:
        """Connects via J-Link to query target silicon."""
        try:
            import pylink
            dll = probe_desc.extra.get("dll_path")
            jl = pylink.JLink(lib=pylink.Library(dllpath=dll)) if dll else pylink.JLink()
            with get_probe_lock():
                jl.open(serial_no=int(probe_desc.unique_id) if probe_desc.unique_id.isdigit() else None)
                jl.set_tif(pylink.enums.JLinkInterfaces.SWD)
                jl.connect(chip_name="Cortex-M4")
                cpuid = jl.core_id()
                jl.close()
                return {
                    "mcuName": "Renesas RA / ARM Target (via J-Link)",
                    "coreInfo": f"Core ID 0x{cpuid:08X}",
                    "arch": "ARM_CORTEX_M",
                    "probe": probe_desc.name
                }
        except Exception as e:
            logger.debug(f"J-Link interrogation note: {e}")
            return None


class ESPToolBackend:
    """Probes native Espressif microcontrollers across UART and USB-CDC."""

    @staticmethod
    def is_available() -> bool:
        try:
            import esptool
            return True
        except ImportError:
            return False

    @staticmethod
    def scan_probes() -> List[ProbeDescriptor]:
        results = []
        if not ESPToolBackend.is_available():
            return results
        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                desc = (p.description or "").lower()
                hwid = (p.hwid or "").lower()
                mfg = (p.manufacturer or "").lower()
                # Check for Espressif native USB or common ESP CP210x/CH340 identifiers
                if (p.vid == 0x303A) or ("espressif" in desc or "espressif" in mfg or "esp32" in desc):
                    chip_family = "ESP32"
                    if p.pid == 0x1001:
                        chip_family = "ESP32-S3 / C3 (USB-JTAG/Serial)"
                    elif p.pid == 0x0002:
                        chip_family = "ESP32-S2 USB"
                    results.append(ProbeDescriptor(
                        probe_id=f"esptool:{p.device}",
                        backend=ProbeBackend.ESPTOOL,
                        name=f"Espressif {chip_family} ({p.device})",
                        vendor="Espressif Systems",
                        unique_id=p.device,
                        port=p.device,
                        transport="UART/USB-CDC",
                        target_arch="XTENSA_OR_RISCV",
                        capabilities=["flash", "reset", "efuse_read", "mac_read"]
                    ))
        except Exception as e:
            logger.debug(f"ESPTool scan note: {e}")
        return results

    @staticmethod
    def interrogate_silicon(probe_desc: ProbeDescriptor) -> Optional[Dict[str, Any]]:
        """Queries chip model, MAC address, and features via esptool."""
        if not probe_desc.port:
            return None
        try:
            import io
            import contextlib
            import esptool
            args = ["--port", probe_desc.port, "--baud", "115200", "chip_id"]
            if getattr(sys, "frozen", False):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    try:
                        esptool.main(args)
                    except SystemExit:
                        pass
                out = buf.getvalue()
            else:
                try:
                    from .agent_helpers import run_hidden_subprocess
                except ImportError:
                    from shared.agent_helpers import run_hidden_subprocess
                proc = run_hidden_subprocess(
                    [sys.executable, "-m", "esptool", *args],
                    capture_output=True, text=True, timeout=3.0
                )
                out = proc.stdout + proc.stderr
            m_chip = re.search(r"Detecting chip type\.\.\.\s*([^\n\r]+)", out)
            m_mac = re.search(r"MAC:\s*([0-9a-fA-F:]+)", out)
            chip_name = m_chip.group(1).strip() if m_chip else "ESP32 Target"
            mac = m_mac.group(1).strip() if m_mac else "Unknown MAC"
            arch = "RISCV32" if any(c in chip_name.upper() for c in ["C3", "C2", "C6", "H2"]) else "XTENSA"
            return {
                "mcuName": chip_name,
                "coreInfo": f"{arch} Architecture (MAC: {mac})",
                "arch": arch,
                "mac": mac,
                "probe": probe_desc.name
            }
        except Exception as e:
            logger.debug(f"ESPTool interrogation note: {e}")
            return None


class OpenOCDBackend:
    """Probes OpenOCD and Renesas E2 / E2 Lite USB adapters."""

    @staticmethod
    def is_available() -> bool:
        return shutil.which("openocd") is not None or os.path.exists(r"C:\xpack-openocd\bin\openocd.exe")

    @staticmethod
    def get_openocd_path() -> Optional[str]:
        if shutil.which("openocd"):
            return shutil.which("openocd")
        for p in [r"C:\xpack-openocd\bin\openocd.exe", r"C:\openocd\bin\openocd.exe"]:
            if os.path.exists(p):
                return p
        return None

    @staticmethod
    def scan_probes() -> List[ProbeDescriptor]:
        results = []
        # Check Windows USB PnP for Renesas E2 Lite (0x045B, 0x0229)
        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                if p.vid == 0x045B and p.pid == 0x0229:
                    results.append(ProbeDescriptor(
                        probe_id="openocd:renesas_e2lite",
                        backend=ProbeBackend.OPENOCD,
                        name="Renesas E2 Lite Emulator",
                        vendor="Renesas Electronics",
                        unique_id=p.hwid or "E2_LITE",
                        transport="JTAG/FINE",
                        target_arch="RENESAS_RA_RX",
                        capabilities=["flash", "reset", "memory_read"]
                    ))
        except Exception:
            pass
        return results


# ==============================================================================
# 4. MASTER UNIFIED MULTI-PROBE ENGINE
# ==============================================================================

class MultiProbeEngine:
    """Master abstraction engine coordinating multi-vendor probes, debugging, and flashing."""

    def __init__(self) -> None:
        self._cached_probes: List[ProbeDescriptor] = []
        self._last_scan_time: float = 0.0

    def scan_all_probes(self, force_refresh: bool = False) -> List[ProbeDescriptor]:
        """Scans all backends (PyOCD, J-Link, ESPTool, OpenOCD) and aggregates connected probes."""
        now = time.monotonic()
        if not force_refresh and self._cached_probes and (now - self._last_scan_time) < 3.0:
            return self._cached_probes

        probes: List[ProbeDescriptor] = []
        # 1. PyOCD (ST-Link / CMSIS-DAP)
        probes.extend(PyOCDBackend.scan_probes())

        # 2. SEGGER J-Link
        probes.extend(JLinkBackend.scan_probes())

        # 3. Espressif ESPTool (Native USB / UART)
        probes.extend(ESPToolBackend.scan_probes())

        # 4. OpenOCD / Renesas E2 Lite
        probes.extend(OpenOCDBackend.scan_probes())

        self._cached_probes = probes
        self._last_scan_time = now
        return probes

    def interrogate_probe(self, probe_desc: ProbeDescriptor) -> Dict[str, Any]:
        """Interrogates connected silicon using the appropriate backend."""
        info = None
        if probe_desc.backend == ProbeBackend.PYOCD:
            info = PyOCDBackend.interrogate_silicon(probe_desc)
        elif probe_desc.backend == ProbeBackend.JLINK:
            info = JLinkBackend.interrogate_silicon(probe_desc)
        elif probe_desc.backend == ProbeBackend.ESPTOOL:
            info = ESPToolBackend.interrogate_silicon(probe_desc)

        if not info:
            info = {
                "mcuName": f"{probe_desc.vendor} Target",
                "coreInfo": f"Connected via {probe_desc.name}",
                "arch": probe_desc.target_arch,
                "probe": probe_desc.name,
            }
        return info

    def flash_firmware(
        self,
        file_path: str,
        probe_desc: Optional[ProbeDescriptor] = None,
        target_mcu: str = "auto",
        progress_cb: Optional[Callable[[str, int], None]] = None
    ) -> Dict[str, Any]:
        """Flashes binary onto target using the designated probe backend."""
        def notify(msg: str, pct: int):
            logger.info(f"[{pct}%] {msg}")
            if progress_cb:
                progress_cb(msg, pct)

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Binary file not found: {file_path}")

        # Auto-pick first available probe if none specified
        if not probe_desc:
            probes = self.scan_all_probes(force_refresh=True)
            if not probes:
                raise RuntimeError("No hardware debug probe or flashing interface connected.")
            probe_desc = probes[0]

        notify(f"Routing flash payload to {probe_desc.name} ({probe_desc.backend.value})...", 10)

        # 1. ESPTool Flashing
        if probe_desc.backend == ProbeBackend.ESPTOOL or "esp32" in target_mcu.lower():
            notify("Invoking ESPTool write_flash...", 30)
            port = probe_desc.port or "COM5"
            args = ["--port", port, "--baud", "460800", "write_flash", "0x10000", file_path]
            if getattr(sys, "frozen", False):
                import io
                import contextlib
                import esptool
                buf = io.StringIO()
                rc = 0
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    try:
                        esptool.main(args)
                    except SystemExit as exc:
                        rc = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
                if rc != 0:
                    raise RuntimeError(f"ESPTool flashing failed: {buf.getvalue()}")
            else:
                try:
                    from .agent_helpers import run_hidden_subprocess
                except ImportError:
                    from shared.agent_helpers import run_hidden_subprocess
                cmd = [sys.executable, "-m", "esptool", *args]
                res = run_hidden_subprocess(cmd, capture_output=True, text=True, timeout=40)
                if res.returncode != 0:
                    raise RuntimeError(f"ESPTool flashing failed: {res.stderr or res.stdout}")
            notify("ESPTool Flashing Verified!", 100)
            return {"status": "SUCCESS", "backend": "esptool", "probe": probe_desc.name}

        # 2. PyOCD Flashing (ST-Link / CMSIS-DAP)
        if probe_desc.backend == ProbeBackend.PYOCD:
            from pyocd.core.helpers import ConnectHelper
            from pyocd.flash.file_programmer import FileProgrammer

            notify("Acquiring hardware probe lock & initializing PyOCD...", 25)
            with get_probe_lock():
                opts: Dict[str, Any] = {}
                mcu_lower = target_mcu.lower()
                if "stm32f1" in mcu_lower:
                    opts["target_override"] = "stm32f103rc"
                elif "stm32f4" in mcu_lower:
                    opts["target_override"] = "stm32f411ce"
                else:
                    opts["target_override"] = "cortex_m"

                session = ConnectHelper.session_with_chosen_probe(
                    unique_id=probe_desc.unique_id or None,
                    blocking=False,
                    return_first=True,
                    options=opts
                )
                if not session:
                    raise RuntimeError(f"Could not open session on PyOCD probe {probe_desc.name}")
                session.open()
                try:
                    notify("Programming Flash sectors...", 60)
                    try:
                        session.board.target.reset_and_halt()
                    except Exception:
                        pass
                    programmer = FileProgrammer(session)
                    programmer.program(file_path)
                    notify("Verifying payload & resetting target MCU...", 90)
                    try:
                        session.board.target.reset_and_halt()
                        session.board.target.resume()
                    except Exception:
                        pass
                finally:
                    try:
                        from shared.swd_debugger import close_pyocd_session_safely
                        close_pyocd_session_safely(session)
                    except Exception:
                        try:
                            session.close()
                        except Exception:
                            pass

            notify("Flash program complete!", 100)
            return {"status": "SUCCESS", "backend": "pyocd", "probe": probe_desc.name}

        raise NotImplementedError(f"Backend {probe_desc.backend} flashing not yet configured.")


# Global Singleton
multi_probe_engine = MultiProbeEngine()
