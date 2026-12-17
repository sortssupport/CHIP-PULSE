"""Live PyOCD SWD Hardware Debugger, Core/Fault Register Inspector, CMSIS-SVD Reader,
HardFault ELF addr2line Decoder, and SEGGER RTT Console Reader.

All operations acquire a shared probe lock so background USB hot-plug scans and
interactive debugging never contend on the ST-Link / DAPLink / J-Link USB handle.
"""
import logging
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

logger = logging.getLogger("shared.swd_debugger")
logging.getLogger("pyocd").setLevel(logging.WARNING)

_SHARED_PROBE_LOCK = threading.RLock()
_LOCK_FILE_PATH = os.path.join(tempfile.gettempdir(), "mcu_swd_probe.lock")


class _CrossProcessProbeLock:
    """Thread + OS file lock serializing PyOCD USB probe access across all agent processes."""

    def __init__(self) -> None:
        self._thread_lock = _SHARED_PROBE_LOCK
        self._local_state = threading.local()

    def _get_depth(self) -> int:
        return getattr(self._local_state, "depth", 0)

    def acquire(self, blocking: bool = True, timeout: float = 45.0) -> bool:
        if not self._thread_lock.acquire(blocking=blocking):
            return False

        depth = self._get_depth()
        if depth > 0:
            self._local_state.depth = depth + 1
            return True

        fh = None
        deadline = time.monotonic() + (timeout if blocking else 0.0)
        try:
            fh = open(_LOCK_FILE_PATH, "a+b")
            while True:
                try:
                    if os.name == "nt":
                        import msvcrt
                        fh.seek(0)
                        if os.path.getsize(_LOCK_FILE_PATH) == 0:
                            fh.write(b"\x00")
                            fh.flush()
                        fh.seek(0)
                        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self._local_state.fh = fh
                    self._local_state.depth = 1
                    return True
                except OSError:
                    if not blocking or time.monotonic() >= deadline:
                        fh.close()
                        self._thread_lock.release()
                        return False
                    time.sleep(0.05)
        except Exception:
            if fh is not None:
                try:
                    fh.close()
                except Exception:
                    pass
            # Fallback to thread lock only if filesystem lock is unavailable
            self._local_state.fh = None
            self._local_state.depth = 1
            return True

    def release(self) -> None:
        depth = self._get_depth()
        if depth <= 0:
            try:
                self._thread_lock.release()
            except RuntimeError:
                pass
            return

        depth -= 1
        self._local_state.depth = depth
        if depth == 0:
            fh = getattr(self._local_state, "fh", None)
            self._local_state.fh = None
            if fh is not None:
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
        try:
            self._thread_lock.release()
        except RuntimeError:
            pass

    def __enter__(self) -> "_CrossProcessProbeLock":
        if not self.acquire(blocking=True):
            raise TimeoutError("Timed out waiting for SWD probe hardware lock")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()


_CROSS_PROCESS_LOCK = _CrossProcessProbeLock()


def get_shared_probe_lock() -> _CrossProcessProbeLock:
    """Return process- and cross-process reentrant lock guarding PyOCD probe USB sessions."""
    return _CROSS_PROCESS_LOCK


# Cortex-M Core & System Control Block (SCB) / Debug registers (architecture-standard)
CORTEX_M_DEBUG_REGS: Dict[str, int] = {
    "CPUID": 0xE000ED00,
    "ICSR": 0xE000ED04,
    "VTOR": 0xE000ED08,
    "AIRCR": 0xE000ED0C,
    "CCR": 0xE000ED14,
    "SHCSR": 0xE000ED24,
    "CFSR": 0xE000ED28,
    "HFSR": 0xE000ED2C,
    "DFSR": 0xE000ED30,
    "MMFAR": 0xE000ED34,
    "BFAR": 0xE000ED38,
    "AFSR": 0xE000ED3C,
    "DHCSR": 0xE000EDF0,
    "DEMCR": 0xE000EDFC,
    "DBGMCU_IDCODE": 0xE0042000,
}

# Built-in baseline peripheral register maps (augmented anytime by uploaded CMSIS .svd XML)
BUILTIN_PERIPHERALS: Dict[str, Dict[str, Dict[str, int]]] = {
    "STM32F1": {
        "RCC": {
            "CR": 0x40021000,
            "CFGR": 0x40021004,
            "CIR": 0x40021008,
            "APB2ENR": 0x40021018,
            "APB1ENR": 0x4002101C,
            "AHBENR": 0x40021014,
            "CSR": 0x40021024,
        },
        "GPIOA": {
            "CRL": 0x40010800,
            "CRH": 0x40010804,
            "IDR": 0x40010808,
            "ODR": 0x4001080C,
        },
        "GPIOB": {
            "CRL": 0x40010C00,
            "CRH": 0x40010C04,
            "IDR": 0x40010C08,
            "ODR": 0x40010C0C,
        },
        "GPIOC": {
            "CRL": 0x40011000,
            "CRH": 0x40011004,
            "IDR": 0x40011008,
            "ODR": 0x4001100C,
        },
        "USART1": {
            "SR": 0x40013800,
            "DR": 0x40013804,
            "BRR": 0x40013808,
            "CR1": 0x4001380C,
            "CR2": 0x40013810,
            "CR3": 0x40013814,
        },
        "USART2": {
            "SR": 0x40004400,
            "DR": 0x40004404,
            "BRR": 0x40004408,
            "CR1": 0x4000440C,
            "CR2": 0x40004410,
        },
        "ADC1": {
            "SR": 0x40012400,
            "CR1": 0x40012404,
            "CR2": 0x40012408,
            "DR": 0x4001244C,
        },
        "SPI1": {
            "CR1": 0x40013000,
            "CR2": 0x40013004,
            "SR": 0x40013008,
            "DR": 0x4001300C,
        },
        "I2C1": {
            "CR1": 0x40005400,
            "CR2": 0x40005404,
            "SR1": 0x40005414,
            "SR2": 0x40005418,
            "CCR": 0x4000541C,
        },
        "USART3": {
            "SR": 0x40004800,
            "DR": 0x40004804,
            "BRR": 0x40004808,
            "CR1": 0x4000480C,
            "CR2": 0x40004810,
            "CR3": 0x40004814,
        },
        "SPI2": {
            "CR1": 0x40003800,
            "CR2": 0x40003804,
            "SR": 0x40003808,
            "DR": 0x4000380C,
            "CRCPR": 0x40003810,
            "RXCRCR": 0x40003814,
            "TXCRCR": 0x40003818,
        },
        "I2C2": {
            "CR1": 0x40005800,
            "CR2": 0x40005804,
            "OAR1": 0x40005808,
            "OAR2": 0x4000580C,
            "DR": 0x40005810,
            "SR1": 0x40005814,
            "SR2": 0x40005818,
            "CCR": 0x4000581C,
            "TRISE": 0x40005820,
        },
        "TIM1": {
            "CR1": 0x40012C00,
            "CR2": 0x40012C04,
            "SMCR": 0x40012C08,
            "DIER": 0x40012C0C,
            "SR": 0x40012C10,
            "EGR": 0x40012C14,
            "CCMR1": 0x40012C18,
            "CCMR2": 0x40012C1C,
            "CCER": 0x40012C20,
            "CNT": 0x40012C24,
            "PSC": 0x40012C28,
            "ARR": 0x40012C2C,
            "RCR": 0x40012C30,
            "CCR1": 0x40012C34,
            "CCR2": 0x40012C38,
            "CCR3": 0x40012C3C,
            "CCR4": 0x40012C40,
            "BDTR": 0x40012C44,
        },
        "TIM2": {
            "CR1": 0x40000000,
            "CR2": 0x40000004,
            "SMCR": 0x40000008,
            "DIER": 0x4000000C,
            "SR": 0x40000010,
            "EGR": 0x40000014,
            "CCER": 0x40000020,
            "CNT": 0x40000024,
            "PSC": 0x40000028,
            "ARR": 0x4000002C,
            "CCR1": 0x40000034,
            "CCR2": 0x40000038,
            "CCR3": 0x4000003C,
            "CCR4": 0x40000040,
        },
        "TIM3": {
            "CR1": 0x40000400,
            "CR2": 0x40000404,
            "SR": 0x40000410,
            "CNT": 0x40000424,
            "PSC": 0x40000428,
            "ARR": 0x4000042C,
            "CCR1": 0x40000434,
        },
        "TIM4": {
            "CR1": 0x40000800,
            "SR": 0x40000810,
            "CNT": 0x40000824,
            "ARR": 0x4000082C,
            "CCR1": 0x40000834,
        },
        "DAC1": {
            "CR": 0x40007400,
            "SWTRIGR": 0x40007404,
            "DHR12R1": 0x40007408,
            "DHR12L1": 0x4000740C,
            "DHR8R1": 0x40007410,
            "DHR12R2": 0x40007414,
            "DHR12L2": 0x40007418,
            "DHR8R2": 0x4000741C,
            "DOR1": 0x4000742C,
            "DOR2": 0x40007430,
        },
        "CAN1": {
            "MCR": 0x40006400,
            "MSR": 0x40006404,
            "TSR": 0x40006408,
            "RF0R": 0x4000640C,
            "RF1R": 0x40006410,
            "IER": 0x40006414,
            "ESR": 0x40006418,
            "BTR": 0x4000641C,
        },
        "AFIO": {
            "EVCR": 0x40010000,
            "MAPR": 0x40010004,
            "EXTICR1": 0x40010008,
            "EXTICR2": 0x4001000C,
            "EXTICR3": 0x40010010,
            "EXTICR4": 0x40010014,
        },
    },
    "STM32F4": {
        "RCC": {
            "CR": 0x40023800,
            "PLLCFGR": 0x40023804,
            "CFGR": 0x40023808,
            "AHB1ENR": 0x40023830,
            "APB1ENR": 0x40023840,
            "APB2ENR": 0x40023844,
        },
        "GPIOA": {
            "MODER": 0x40020000,
            "IDR": 0x40020010,
            "ODR": 0x40020014,
        },
        "GPIOC": {
            "MODER": 0x40020800,
            "IDR": 0x40020810,
            "ODR": 0x40020814,
        },
        "USART1": {
            "SR": 0x40011000,
            "DR": 0x40011004,
            "BRR": 0x40011008,
            "CR1": 0x4001100C,
        },
        "USART2": {
            "SR": 0x40004400,
            "DR": 0x40004404,
            "BRR": 0x40004408,
            "CR1": 0x4000440C,
        },
        "ADC1": {
            "SR": 0x40012000,
            "CR1": 0x40012004,
            "CR2": 0x40012008,
            "DR": 0x4001204C,
        },
    },
}


def decode_cfsr(cfsr: int, hfsr: int = 0) -> List[str]:
    """Decode ARM Cortex-M Configurable & HardFault Status Register bitflags."""
    flags = []
    # MemManage Faults (bits 0..7)
    if cfsr & (1 << 0): flags.append("MMFSR.IACCVIOL (Instruction access violation)")
    if cfsr & (1 << 1): flags.append("MMFSR.DACCVIOL (Data access violation)")
    if cfsr & (1 << 3): flags.append("MMFSR.MUNSTKERR (Unstacking MemManage fault)")
    if cfsr & (1 << 4): flags.append("MMFSR.MSTKERR (Stacking MemManage fault)")
    if cfsr & (1 << 7): flags.append("MMFSR.MMARVALID (MMFAR holds faulting address)")
    # BusFaults (bits 8..15)
    if cfsr & (1 << 8): flags.append("BFSR.IBUSERR (Instruction bus error)")
    if cfsr & (1 << 9): flags.append("BFSR.PRECISERR (Precise data bus error — check BFAR/PC)")
    if cfsr & (1 << 10): flags.append("BFSR.IMPRECISERR (Imprecise data bus error)")
    if cfsr & (1 << 11): flags.append("BFSR.UNSTKERR (BusFault on exception return)")
    if cfsr & (1 << 12): flags.append("BFSR.STKERR (BusFault on exception entry)")
    if cfsr & (1 << 15): flags.append("BFSR.BFARVALID (BFAR holds faulting address)")
    # UsageFaults (bits 16..31)
    if cfsr & (1 << 16): flags.append("UFSR.UNDEFINSTR (Undefined instruction executed)")
    if cfsr & (1 << 17): flags.append("UFSR.INVSTATE (Invalid EPSR/Thumb bit cleared)")
    if cfsr & (1 << 18): flags.append("UFSR.INVPC (Invalid PC / EXC_RETURN load)")
    if cfsr & (1 << 19): flags.append("UFSR.NOCP (Coprocessor / FPU disabled or absent)")
    if cfsr & (1 << 24): flags.append("UFSR.UNALIGNED (Unaligned memory access)")
    if cfsr & (1 << 25): flags.append("UFSR.DIVBYZERO (Divide by zero)")
    # HardFaults
    if hfsr & (1 << 1): flags.append("HFSR.VECTTBL (Vector table BusFault on fetch)")
    if hfsr & (1 << 30): flags.append("HFSR.FORCED (Escalated configurable fault)")
    if hfsr & (1 << 31): flags.append("HFSR.DEBUGEVT (Debug event triggered HardFault)")
    return flags


def _convert_loader_peripherals(loader_periphs: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Convert cmsis_pack_loader peripheral tree into SWDDebugger's indexed dict schema."""
    out: Dict[str, Dict[str, Any]] = {}
    for p_name, p_data in loader_periphs.items():
        regs: Dict[str, Dict[str, Any]] = {}
        for reg in p_data.get("registers", []):
            fields = []
            for f in reg.get("fields", []):
                fields.append({
                    "name": f["name"],
                    "bitOffset": int(f.get("offset", 0)),
                    "bitWidth": int(f.get("width", 1)),
                    "description": f.get("description", ""),
                    "enums": f.get("enums", []),
                })
            regs[reg["name"]] = {
                "address": reg["address"],
                "access": reg.get("access", "read-write"),
                "description": (reg.get("description") or "")[:140],
                "fields": fields,
            }
        if regs:
            out[p_name] = {
                "base_address": p_data.get("base_address", 0),
                "registers": regs,
            }
    return out


def parse_svd_xml(svd_bytes: bytes) -> Dict[str, Dict[str, Any]]:
    """Parse a CMSIS-SVD XML file into peripheral -> registers -> address/fields metadata."""
    try:
        from .cmsis_pack_loader import parse_svd_bytes
    except ImportError:
        from cmsis_pack_loader import parse_svd_bytes  # type: ignore

    parsed = parse_svd_bytes(svd_bytes)
    return _convert_loader_peripherals(parsed.get("peripherals", {}))


def find_arm_addr2line() -> Optional[str]:
    """Locate arm-none-eabi-addr2line binary."""
    hit = shutil.which("arm-none-eabi-addr2line")
    if hit:
        return hit
    candidates = [
        r"C:\Program Files\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin\arm-none-eabi-addr2line.exe",
        r"C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi\bin\arm-none-eabi-addr2line.exe",
        "/usr/bin/arm-none-eabi-addr2line",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def close_pyocd_session_safely(session: Any) -> None:
    """Close a PyOCD session cleanly, releasing target, ST-Link debug mode, and USB handles."""
    if session is None:
        return
    try:
        # StlinkProbe.wire_protocol is a read-only @property; call session.close()
        # directly so board.uninit(), probe.disconnect() (enter_idle), and USB release all run.
        session.close()
    except Exception:
        try:
            probe = getattr(session, "_probe", None)
            if probe is not None and getattr(probe, "is_open", False):
                probe.close()
                return
            link = getattr(probe, "_link", None) if probe is not None else None
            if link is not None:
                link.close()
        except Exception:
            pass


class SWDDebugger:
    """Thread-safe interactive PyOCD hardware debugger and SVD register inspector."""

    def __init__(self):
        self._custom_svd: Dict[str, Dict[str, Any]] = {}
        self._svd_device_name: Optional[str] = None
        self._rtt_cb_addr: Optional[int] = None

    def load_svd(self, svd_bytes: bytes, device_name: Optional[str] = None) -> Dict[str, Any]:
        parsed = parse_svd_xml(svd_bytes)
        self._custom_svd = parsed
        self._svd_device_name = device_name or "Custom CMSIS-SVD"
        return {
            "loaded": True,
            "device": self._svd_device_name,
            "peripheral_count": len(parsed),
            "peripherals": list(parsed.keys()),
        }

    def load_pack_or_svd(self, filename: str, raw_bytes: bytes, **kwargs: Any) -> Dict[str, Any]:
        """Ingest a .svd or .pack archive, persist to custom_mcus.json, and activate its SVD tree."""
        try:
            from .cmsis_pack_loader import load_svd_or_pack
        except ImportError:
            from cmsis_pack_loader import load_svd_or_pack  # type: ignore

        result = load_svd_or_pack(filename, raw_bytes, **kwargs)
        periphs_converted = _convert_loader_peripherals(result.get("peripherals", {}))
        if periphs_converted:
            self._custom_svd = periphs_converted
            self._svd_device_name = result.get("primary_mcu") or filename
        return {
            "loaded": True,
            "device": self._svd_device_name,
            "source_type": result.get("source_type"),
            "primary_mcu": result.get("primary_mcu"),
            "devices": result.get("devices", []),
            "peripheral_count": len(periphs_converted),
            "peripherals": list(periphs_converted.keys()),
            "registers_count": result.get("registers_count", 0),
        }

    def _open_session(self, connect_mode: str = "attach"):
        from pyocd.core.helpers import ConnectHelper

        probes = ConnectHelper.get_all_connected_probes(unique_id=None, blocking=False)
        if not probes:
            return None, None, "No SWD debug probe (ST-Link / DAPLink / J-Link) detected on USB."

        probe = probes[0]
        probe_info = {
            "description": getattr(probe, "description", "SWD Probe"),
            "unique_id": str(getattr(probe, "unique_id", "")),
            "vendor_name": getattr(probe, "vendor_name", ""),
            "product_name": getattr(probe, "product_name", ""),
        }

        last_err = None
        for attempt in range(3):
            for cm in ([connect_mode, "normal"] if connect_mode != "normal" else ["normal"]):
                try:
                    opts = {"no_init": True} if cm == "attach" else {"frequency": 1000000}
                    session = ConnectHelper.session_with_chosen_probe(
                        unique_id=probe_info["unique_id"],
                        blocking=False,
                        target_override="cortex_m",
                        connect_mode=cm,
                        options=opts,
                    )
                    if session:
                        session.open()
                        return session, probe_info, None
                except Exception as e:
                    last_err = f"{type(e).__name__}: {e}"
            time.sleep(0.3)
        return None, probe_info, (
            f"SWD probe '{probe_info['description']}' connected, but target MCU did not respond ({last_err}). "
            f"Check SWDIO/SWCLK/GND/3V3 wiring or target power."
        )

    def get_status(self) -> Dict[str, Any]:
        """Probe real SWD hardware status without mutating target execution."""
        lock = get_shared_probe_lock()
        with lock:
            try:
                from pyocd.core.helpers import ConnectHelper

                probes = ConnectHelper.get_all_connected_probes(unique_id=None, blocking=False)
                probe_list = [
                    {
                        "description": getattr(p, "description", "SWD Probe"),
                        "unique_id": str(getattr(p, "unique_id", "")),
                        "product_name": getattr(p, "product_name", ""),
                    }
                    for p in probes
                ]
                if not probes:
                    return {
                        "probe_connected": False,
                        "target_connected": False,
                        "probes": [],
                        "custom_svd": self._svd_device_name,
                        "error": "No USB SWD debug probe detected.",
                    }

                session, probe_info, err = self._open_session("attach")
                if not session:
                    return {
                        "probe_connected": True,
                        "target_connected": False,
                        "probe": probe_info,
                        "probes": probe_list,
                        "custom_svd": self._svd_device_name,
                        "error": err,
                    }
                try:
                    t = session.board.target
                    dhcsr = t.read32(CORTEX_M_DEBUG_REGS["DHCSR"])
                    cpuid = t.read32(CORTEX_M_DEBUG_REGS["CPUID"])
                    idcode = t.read32(CORTEX_M_DEBUG_REGS["DBGMCU_IDCODE"])
                    halted = bool(dhcsr & (1 << 17))  # S_HALT
                    pc = t.read_core_register("pc") if halted else None
                    return {
                        "probe_connected": True,
                        "target_connected": True,
                        "probe": probe_info,
                        "probes": probe_list,
                        "halted": halted,
                        "dhcsr": f"0x{dhcsr:08X}",
                        "cpuid": f"0x{cpuid:08X}",
                        "idcode": f"0x{idcode:08X}",
                        "pc": f"0x{pc:08X}" if pc is not None else None,
                        "custom_svd": self._svd_device_name,
                        "available_peripherals": self.list_peripherals(idcode=idcode),
                    }
                finally:
                    close_pyocd_session_safely(session)
            except Exception as e:
                return {
                    "probe_connected": False,
                    "target_connected": False,
                    "probes": [],
                    "error": f"PyOCD inspection failed: {e}",
                }

    def list_peripherals(self, idcode: Optional[int] = None) -> List[str]:
        if self._custom_svd:
            return list(self._custom_svd.keys())
        dev_id = (idcode & 0xFFF) if idcode else 0
        family = "STM32F4" if dev_id in (0x413, 0x423, 0x433, 0x431, 0x441, 0x419, 0x421, 0x463) else "STM32F1"
        return list(BUILTIN_PERIPHERALS.get(family, {}).keys())

    def control_target(self, action: str) -> Dict[str, Any]:
        """Execute halt / resume / reset / step on the physical target MCU via SWD."""
        act = str(action or "").strip().lower()
        if act not in ("halt", "resume", "reset", "reset_halt", "step"):
            return {"success": False, "error": f"Unsupported debug action '{action}'."}

        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"success": False, "probe": probe_info, "error": err}
            try:
                t = session.board.target
                if act == "halt":
                    t.halt()
                elif act == "resume":
                    t.resume()
                elif act == "reset":
                    t.reset()
                elif act == "reset_halt":
                    t.reset_and_halt()
                elif act == "step":
                    t.halt()
                    t.step()

                dhcsr = t.read32(CORTEX_M_DEBUG_REGS["DHCSR"])
                halted = bool(dhcsr & (1 << 17))
                pc = t.read_core_register("pc") if halted else None
                lr = t.read_core_register("lr") if halted else None
                sp = t.read_core_register("sp") if halted else None
                return {
                    "success": True,
                    "action": act,
                    "halted": halted,
                    "pc": f"0x{pc:08X}" if pc is not None else None,
                    "lr": f"0x{lr:08X}" if lr is not None else None,
                    "sp": f"0x{sp:08X}" if sp is not None else None,
                    "dhcsr": f"0x{dhcsr:08X}",
                }
            except Exception as e:
                return {"success": False, "action": act, "error": f"SWD control '{act}' failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def read_registers(
        self,
        peripheral: Optional[str] = None,
        halt_for_core: bool = True,
        halt: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Read live Cortex-M core, SCB fault, and requested peripheral registers over SWD."""
        if halt is not None:
            halt_for_core = bool(halt)
        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "error": err}
            try:
                t = session.board.target
                idcode = t.read32(CORTEX_M_DEBUG_REGS["DBGMCU_IDCODE"])
                dhcsr_before = t.read32(CORTEX_M_DEBUG_REGS["DHCSR"])
                was_halted = bool(dhcsr_before & (1 << 17))

                core_regs: Dict[str, str] = {}
                if halt_for_core and not was_halted:
                    t.halt()
                dhcsr_now = t.read32(CORTEX_M_DEBUG_REGS["DHCSR"])
                is_halted = bool(dhcsr_now & (1 << 17))

                if is_halted:
                    for rn in ["r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9", "r10", "r11", "r12", "sp", "lr", "pc", "xpsr", "msp", "psp"]:
                        try:
                            val = t.read_core_register(rn)
                            core_regs[rn.upper()] = f"0x{val:08X}"
                        except Exception:
                            pass

                scb_regs: Dict[str, str] = {}
                raw_cfsr = 0
                raw_hfsr = 0
                for name, addr in CORTEX_M_DEBUG_REGS.items():
                    try:
                        val = t.read32(addr)
                        scb_regs[name] = f"0x{val:08X}"
                        if name == "CFSR":
                            raw_cfsr = val
                        elif name == "HFSR":
                            raw_hfsr = val
                    except Exception:
                        pass

                # Read selected peripheral registers (custom SVD first, else built-in STM32 map)
                periph_values: Dict[str, Any] = {}
                periph_names = self.list_peripherals(idcode=idcode)
                target_periphs = [peripheral] if peripheral else periph_names[:4]

                if self._custom_svd:
                    for p in target_periphs:
                        p_data = self._custom_svd.get(p)
                        if not p_data:
                            continue
                        regs_out = []
                        for r_name, meta in p_data["registers"].items():
                            try:
                                raw_val = t.read32(meta["address"])
                                field_vals = {}
                                field_details = []
                                for f in meta.get("fields", []):
                                    mask = (1 << f["bitWidth"]) - 1
                                    fval = (raw_val >> f["bitOffset"]) & mask
                                    field_vals[f["name"]] = fval
                                    enum_label = None
                                    for ev in f.get("enums", []):
                                        if ev.get("value") == fval:
                                            enum_label = ev.get("name")
                                            break
                                    field_details.append({
                                        "name": f["name"],
                                        "bit_offset": f["bitOffset"],
                                        "bit_width": f["bitWidth"],
                                        "value": fval,
                                        "hex": f"0x{fval:X}",
                                        "enum_name": enum_label,
                                        "description": f.get("description", ""),
                                    })
                                regs_out.append({
                                    "name": r_name,
                                    "address": f"0x{meta['address']:08X}",
                                    "access": meta.get("access", "read-write"),
                                    "value": f"0x{raw_val:08X}",
                                    "binary": f"{raw_val:032b}",
                                    "fields": field_vals,
                                    "field_details": field_details,
                                    "description": meta.get("description", ""),
                                })
                            except Exception as re_err:
                                regs_out.append({"name": r_name, "address": f"0x{meta['address']:08X}", "error": str(re_err)})
                        periph_values[p] = regs_out
                else:
                    dev_id = idcode & 0xFFF
                    family = "STM32F4" if dev_id in (0x413, 0x423, 0x433, 0x431, 0x441, 0x419, 0x421, 0x463) else "STM32F1"
                    fam_map = BUILTIN_PERIPHERALS.get(family, {})
                    try:
                        from .svd_bitfield_defs import decode_register_bitfields
                    except ImportError:
                        try:
                            from svd_bitfield_defs import decode_register_bitfields
                        except ImportError:
                            decode_register_bitfields = None

                    for p in target_periphs:
                        if p not in fam_map:
                            continue
                        regs_out = []
                        for r_name, addr in fam_map[p].items():
                            try:
                                raw_val = t.read32(addr)
                                field_details = []
                                field_vals = {}
                                if decode_register_bitfields:
                                    field_details = decode_register_bitfields(p, r_name, raw_val)
                                    field_vals = {f["name"]: f["value"] for f in field_details}

                                regs_out.append({
                                    "name": r_name,
                                    "address": f"0x{addr:08X}",
                                    "value": f"0x{raw_val:08X}",
                                    "binary": f"{raw_val:032b}",
                                    "fields": field_vals,
                                    "field_details": field_details,
                                    "description": f"{p} {r_name} live register"
                                })
                            except Exception as re_err:
                                regs_out.append({"name": r_name, "address": f"0x{addr:08X}", "error": str(re_err)})
                        periph_values[p] = regs_out

                # Resume only if caller paused temporarily and it wasn't originally halted
                if halt_for_core and not was_halted:
                    try:
                        t.resume()
                        is_halted = False
                    except Exception:
                        pass

                return {
                    "target_connected": True,
                    "probe": probe_info,
                    "halted": is_halted,
                    "idcode": f"0x{idcode:08X}",
                    "core_registers": core_regs,
                    "scb_registers": scb_regs,
                    "fault_flags": decode_cfsr(raw_cfsr, raw_hfsr),
                    "available_peripherals": periph_names,
                    "peripherals": periph_values,
                }
            except Exception as e:
                return {"target_connected": False, "probe": probe_info, "error": f"Register read failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def _resolve_elf_addresses(self, elf_path: Optional[str], addresses: List[int]) -> Dict[str, str]:
        """Resolve Cortex-M flash addresses to function + source file:line via arm-none-eabi-addr2line."""
        if not elf_path or not os.path.exists(elf_path) or not addresses:
            return {}
        addr2line = find_arm_addr2line()
        if not addr2line:
            return {}

        hex_addrs = [f"0x{a & 0xFFFFFFFE:08x}" for a in addresses if a and a != 0xFFFFFFFF]
        if not hex_addrs:
            return {}
        try:
            try:
                from .agent_helpers import run_hidden_subprocess
            except ImportError:
                from shared.agent_helpers import run_hidden_subprocess
            proc = run_hidden_subprocess(
                [addr2line, "-e", elf_path, "-f", "-C", "-p", *hex_addrs],
                capture_output=True,
                text=True,
                timeout=5,
            )
            lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
            return {addr: lines[i] for i, addr in enumerate(hex_addrs) if i < len(lines)}
        except Exception as e:
            logger.debug(f"addr2line failed: {e}")
            return {}

    def analyze_hardfault(self, elf_path: Optional[str] = None) -> Dict[str, Any]:
        """Inspect live Cortex-M fault registers + exception stack frame and decode via ELF addr2line."""
        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "error": err}
            try:
                t = session.board.target
                dhcsr = t.read32(CORTEX_M_DEBUG_REGS["DHCSR"])
                was_halted = bool(dhcsr & (1 << 17))
                if not was_halted:
                    t.halt()

                cfsr = t.read32(CORTEX_M_DEBUG_REGS["CFSR"])
                hfsr = t.read32(CORTEX_M_DEBUG_REGS["HFSR"])
                mmfar = t.read32(CORTEX_M_DEBUG_REGS["MMFAR"])
                bfar = t.read32(CORTEX_M_DEBUG_REGS["BFAR"])
                dfsr = t.read32(CORTEX_M_DEBUG_REGS["DFSR"])
                icsr = t.read32(CORTEX_M_DEBUG_REGS["ICSR"])
                pc = t.read_core_register("pc")
                lr = t.read_core_register("lr")
                sp = t.read_core_register("sp")
                msp = t.read_core_register("msp")
                psp = t.read_core_register("psp")

                # Check if inside exception handler (VECTACTIVE in ICSR[8:0] > 0)
                vectactive = icsr & 0x1FF
                stacked_frame: Dict[str, str] = {}
                addrs_to_resolve = [pc, lr]

                if vectactive > 0:
                    # Bit 2 of EXC_RETURN (lr) chooses PSP vs MSP
                    frame_sp = psp if (lr & 0x04) else msp
                    if 0x20000000 <= frame_sp <= 0x20100000:
                        try:
                            words = t.read_memory_block32(frame_sp, 8)
                            if len(words) == 8:
                                stacked_frame = {
                                    "FRAME_SP": f"0x{frame_sp:08X}",
                                    "STACKED_R0": f"0x{words[0]:08X}",
                                    "STACKED_R1": f"0x{words[1]:08X}",
                                    "STACKED_R2": f"0x{words[2]:08X}",
                                    "STACKED_R3": f"0x{words[3]:08X}",
                                    "STACKED_R12": f"0x{words[4]:08X}",
                                    "STACKED_LR": f"0x{words[5]:08X}",
                                    "STACKED_PC": f"0x{words[6]:08X}",
                                    "STACKED_XPSR": f"0x{words[7]:08X}",
                                }
                                addrs_to_resolve.extend([words[6], words[5]])
                        except Exception:
                            pass

                resolved = self._resolve_elf_addresses(elf_path, addrs_to_resolve)
                flags = decode_cfsr(cfsr, hfsr)
                has_fault = bool(flags or vectactive in (3, 4, 5, 6))

                # Build actionable primary fault location + summary
                fault_pc_hex = stacked_frame.get("STACKED_PC") or f"0x{pc:08X}"
                fault_loc = resolved.get(fault_pc_hex) or resolved.get(f"0x{pc:08X}")
                fault_summary = (
                    f"{'; '.join(flags)} @ {fault_pc_hex}"
                    + (f" ({fault_loc})" if fault_loc else "")
                    if flags
                    else ("Active Exception Vector " + str(vectactive) if vectactive in (3, 4, 5, 6) else "No HardFault active")
                )

                if not was_halted:
                    try:
                        t.resume()
                    except Exception:
                        pass

                return {
                    "target_connected": True,
                    "probe": probe_info,
                    "fault_detected": has_fault,
                    "fault_summary": fault_summary,
                    "fault_location": fault_loc,
                    "vectactive": vectactive,
                    "pc": f"0x{pc:08X}",
                    "lr": f"0x{lr:08X}",
                    "sp": f"0x{sp:08X}",
                    "cfsr": f"0x{cfsr:08X}",
                    "hfsr": f"0x{hfsr:08X}",
                    "mmfar": f"0x{mmfar:08X}",
                    "bfar": f"0x{bfar:08X}",
                    "dfsr": f"0x{dfsr:08X}",
                    "fault_flags": flags,
                    "stacked_frame": stacked_frame,
                    "elf_path": elf_path if (elf_path and os.path.exists(elf_path)) else None,
                    "resolved_locations": resolved,
                }
            except Exception as e:
                return {"target_connected": False, "probe": probe_info, "error": f"HardFault inspection failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def read_memory(self, address: Any, word_count: int = 16) -> Dict[str, Any]:
        """Read 32-bit words directly from target memory map over SWD."""
        try:
            addr_u32 = (int(address, 0) if isinstance(address, str) else int(address)) & 0xFFFFFFFF
        except (TypeError, ValueError) as conv_err:
            return {"target_connected": False, "error": f"Invalid memory address '{address}': {conv_err}"}
        count = max(1, min(int(word_count), 128))
        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "error": err}
            try:
                words = session.board.target.read_memory_block32(addr_u32, count)
                return {
                    "target_connected": True,
                    "address": f"0x{addr_u32:08X}",
                    "words": [
                        {"addr": f"0x{addr_u32 + i * 4:08X}", "hex": f"0x{w:08X}", "dec": w}
                        for i, w in enumerate(words)
                    ],
                }
            except Exception as e:
                return {"target_connected": False, "error": f"Memory read @ 0x{addr_u32:08X} failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def read_rtt_console(self, search_addr: int = 0x20000000, search_size: int = 0x5000) -> Dict[str, Any]:
        """Scan target SRAM for SEGGER RTT Control Block ('SEGGER RTT') and read UpBuffer[0]."""
        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "rtt_found": False, "error": err}
            try:
                t = session.board.target
                magic = b"SEGGER RTT\x00\x00\x00\x00\x00\x00"[:10]
                cb_addr = self._rtt_cb_addr

                if cb_addr is None:
                    # Scan SRAM in 1KB blocks
                    for offset in range(0, min(search_size, 0x10000), 1024):
                        try:
                            chunk = bytes(t.read_memory_block8(search_addr + offset, 1024))
                            idx = chunk.find(magic)
                            if idx != -1:
                                cb_addr = search_addr + offset + idx
                                self._rtt_cb_addr = cb_addr
                                break
                        except Exception:
                            break

                if cb_addr is None:
                    return {
                        "target_connected": True,
                        "probe": probe_info,
                        "rtt_found": False,
                        "data": "",
                        "message": "Target SRAM scanned; no SEGGER RTT control block initialized in running firmware.",
                    }

                # Parse SEGGER_RTT_CB header: 16B acID, 4B MaxNumUpBuffers, 4B MaxNumDownBuffers, followed by UpBuffer[0] (24B)
                cb_bytes = bytes(t.read_memory_block8(cb_addr, 48))
                if not cb_bytes.startswith(b"SEGGER RTT"):
                    self._rtt_cb_addr = None
                    return {"target_connected": True, "rtt_found": False, "data": ""}

                max_up = struct.unpack_from("<I", cb_bytes, 16)[0]
                if max_up == 0 or max_up > 16:
                    return {"target_connected": True, "rtt_found": False, "data": ""}

                # UpBuffer[0]: sName(4), pBuffer(4), SizeOfBuffer(4), WrOff(4), RdOff(4), Flags(4)
                _, p_buf, buf_size, wr_off, rd_off, _ = struct.unpack_from("<IIIIII", cb_bytes, 24)
                if not p_buf or buf_size == 0 or buf_size > 65536:
                    return {"target_connected": True, "rtt_found": True, "cb_addr": f"0x{cb_addr:08X}", "data": ""}

                text_out = ""
                if wr_off != rd_off and wr_off < buf_size and rd_off < buf_size:
                    if wr_off > rd_off:
                        raw = bytes(t.read_memory_block8(p_buf + rd_off, wr_off - rd_off))
                    else:
                        part1 = bytes(t.read_memory_block8(p_buf + rd_off, buf_size - rd_off))
                        part2 = bytes(t.read_memory_block8(p_buf, wr_off))
                        raw = part1 + part2
                    # Advance RdOff in target RAM (offset 24 + 16 = 40)
                    t.write32(cb_addr + 40, wr_off)
                    text_out = raw.decode("utf-8", errors="replace")

                return {
                    "target_connected": True,
                    "probe": probe_info,
                    "rtt_found": True,
                    "cb_addr": f"0x{cb_addr:08X}",
                    "buffer_size": buf_size,
                    "data": text_out,
                }
            except Exception as e:
                return {"target_connected": False, "rtt_found": False, "error": f"RTT read failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def write_register(self, address: int, value: int, verify: bool = True) -> Dict[str, Any]:
        """Write a 32-bit word to an MMIO or SRAM address over SWD and optionally read back."""
        addr_u32 = int(address) & 0xFFFFFFFF
        val_u32 = int(value) & 0xFFFFFFFF
        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "error": err}
            try:
                t = session.board.target
                before = t.read32(addr_u32)
                t.write32(addr_u32, val_u32)
                readback = t.read32(addr_u32) if verify else val_u32
                return {
                    "target_connected": True,
                    "probe": probe_info,
                    "address": f"0x{addr_u32:08X}",
                    "previous_value": f"0x{before:08X}",
                    "written_value": f"0x{val_u32:08X}",
                    "readback_value": f"0x{readback:08X}",
                    "readback_binary": f"{readback:032b}",
                    "verified": (readback == val_u32) if verify else True,
                }
            except Exception as e:
                return {
                    "target_connected": False,
                    "address": f"0x{addr_u32:08X}",
                    "error": f"Register write @ 0x{addr_u32:08X} failed: {e}",
                }
            finally:
                close_pyocd_session_safely(session)

    def write_rtt_console(self, text: str, search_addr: int = 0x20000000, search_size: int = 0x5000) -> Dict[str, Any]:
        """Write commands into SEGGER RTT DownBuffer[0] in target SRAM over SWD."""
        payload = (text or "").encode("utf-8", errors="replace")
        if not payload:
            return {"target_connected": True, "rtt_found": bool(self._rtt_cb_addr), "bytes_written": 0}

        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "rtt_found": False, "error": err}
            try:
                t = session.board.target
                magic = b"SEGGER RTT"
                cb_addr = self._rtt_cb_addr
                if cb_addr is None:
                    for offset in range(0, min(search_size, 0x10000), 1024):
                        try:
                            chunk = bytes(t.read_memory_block8(search_addr + offset, 1024))
                            idx = chunk.find(magic)
                            if idx != -1:
                                cb_addr = search_addr + offset + idx
                                self._rtt_cb_addr = cb_addr
                                break
                        except Exception:
                            break

                if cb_addr is None:
                    return {
                        "target_connected": True,
                        "probe": probe_info,
                        "rtt_found": False,
                        "bytes_written": 0,
                        "error": "SEGGER RTT Control Block not found in SRAM.",
                    }

                header = bytes(t.read_memory_block8(cb_addr, 24))
                if not header.startswith(magic):
                    self._rtt_cb_addr = None
                    return {"target_connected": True, "rtt_found": False, "bytes_written": 0, "error": "RTT CB invalidated"}

                max_up, max_down = struct.unpack_from("<II", header, 16)
                if max_down == 0 or max_down > 16 or max_up > 16:
                    return {
                        "target_connected": True,
                        "rtt_found": True,
                        "bytes_written": 0,
                        "error": f"No RTT DownBuffer[0] configured (MaxNumDownBuffers={max_down}).",
                    }

                down_desc_addr = cb_addr + 24 + (max_up * 24)
                down_bytes = bytes(t.read_memory_block8(down_desc_addr, 24))
                _, p_buf, buf_size, wr_off, rd_off, _ = struct.unpack_from("<IIIIII", down_bytes, 0)
                if not p_buf or buf_size < 2 or buf_size > 65536:
                    return {"target_connected": True, "rtt_found": True, "bytes_written": 0, "error": "Invalid RTT DownBuffer[0]"}

                # Compute ring free space cleanly (leave 1 byte empty per RTT spec)
                free_space = (rd_off - wr_off - 1) if rd_off > wr_off else (buf_size - (wr_off - rd_off) - 1)
                to_write = payload[: max(0, free_space)]
                if not to_write:
                    return {"target_connected": True, "rtt_found": True, "bytes_written": 0, "error": "RTT DownBuffer[0] full"}

                end_chunk = min(len(to_write), buf_size - wr_off)
                t.write_memory_block8(p_buf + wr_off, list(to_write[:end_chunk]))
                if end_chunk < len(to_write):
                    t.write_memory_block8(p_buf, list(to_write[end_chunk:]))
                new_wr = (wr_off + len(to_write)) % buf_size
                t.write32(down_desc_addr + 12, new_wr)

                return {
                    "target_connected": True,
                    "probe": probe_info,
                    "rtt_found": True,
                    "cb_addr": f"0x{cb_addr:08X}",
                    "bytes_written": len(to_write),
                    "new_wr_off": new_wr,
                }
            except Exception as e:
                return {"target_connected": False, "rtt_found": False, "bytes_written": 0, "error": f"RTT write failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def _locate_rtt_cb(self, t, search_addr: int = 0x20000000, search_size: int = 0x5000) -> Optional[int]:
        """Locate SEGGER RTT Control Block in SRAM and cache its address."""
        magic = b"SEGGER RTT"
        cb_addr = self._rtt_cb_addr
        if cb_addr is not None:
            try:
                hdr = bytes(t.read_memory_block8(cb_addr, 16))
                if hdr.startswith(magic):
                    return cb_addr
            except Exception:
                pass
            self._rtt_cb_addr = None

        for offset in range(0, min(search_size, 0x10000), 1024):
            try:
                chunk = bytes(t.read_memory_block8(search_addr + offset, 1024))
                idx = chunk.find(magic)
                if idx != -1:
                    self._rtt_cb_addr = search_addr + offset + idx
                    return self._rtt_cb_addr
            except Exception:
                break
        return None

    @staticmethod
    def _drain_up_buffer(t, cb_addr: int) -> str:
        """Read and consume any pending bytes in RTT UpBuffer[0] using an open target handle."""
        cb_bytes = bytes(t.read_memory_block8(cb_addr, 48))
        if not cb_bytes.startswith(b"SEGGER RTT"):
            return ""
        max_up = struct.unpack_from("<I", cb_bytes, 16)[0]
        if max_up == 0 or max_up > 16:
            return ""
        _, p_buf, buf_size, wr_off, rd_off, _ = struct.unpack_from("<IIIIII", cb_bytes, 24)
        if not p_buf or buf_size == 0 or buf_size > 65536 or wr_off == rd_off:
            return ""
        if wr_off >= buf_size or rd_off >= buf_size:
            return ""
        if wr_off > rd_off:
            raw = bytes(t.read_memory_block8(p_buf + rd_off, wr_off - rd_off))
        else:
            part1 = bytes(t.read_memory_block8(p_buf + rd_off, buf_size - rd_off))
            part2 = bytes(t.read_memory_block8(p_buf, wr_off))
            raw = part1 + part2
        t.write32(cb_addr + 40, wr_off)
        return raw.decode("utf-8", errors="replace")

    @staticmethod
    def _write_down_buffer(t, cb_addr: int, payload: bytes) -> int:
        """Write payload bytes into RTT DownBuffer[0] using an open target handle."""
        header = bytes(t.read_memory_block8(cb_addr, 24))
        max_up, max_down = struct.unpack_from("<II", header, 16)
        if max_down == 0 or max_down > 16 or max_up > 16:
            return 0
        down_desc_addr = cb_addr + 24 + (max_up * 24)
        down_bytes = bytes(t.read_memory_block8(down_desc_addr, 24))
        _, p_buf, buf_size, wr_off, rd_off, _ = struct.unpack_from("<IIIIII", down_bytes, 0)
        if not p_buf or buf_size < 2 or buf_size > 65536:
            return 0
        free_space = (rd_off - wr_off - 1) if rd_off > wr_off else (buf_size - (wr_off - rd_off) - 1)
        to_write = payload[: max(0, free_space)]
        if not to_write:
            return 0
        end_chunk = min(len(to_write), buf_size - wr_off)
        t.write_memory_block8(p_buf + wr_off, list(to_write[:end_chunk]))
        if end_chunk < len(to_write):
            t.write_memory_block8(p_buf, list(to_write[end_chunk:]))
        new_wr = (wr_off + len(to_write)) % buf_size
        t.write32(down_desc_addr + 12, new_wr)
        return len(to_write)

    def open_rtt_session(self) -> Dict[str, Any]:
        """Acquire cross-process probe lock and open a persistent PyOCD session for fast RTT tests."""
        lock = get_shared_probe_lock()
        if not lock.acquire(blocking=True, timeout=60.0):
            return {"target_connected": False, "rtt_found": False, "error": "Timed out waiting for SWD probe lock"}
        session, probe_info, err = None, None, None
        for _ in range(4):
            session, probe_info, err = self._open_session("attach")
            if session:
                break
            time.sleep(0.35)
        if not session:
            lock.release()
            return {"target_connected": False, "probe": probe_info, "rtt_found": False, "error": err}
        try:
            t = session.board.target
            # Auto-recover target if running or halted in ROM bootloader (e.g. BOOT0 jumper set to 1)
            try:
                was_halted = t.is_halted()
                if not was_halted:
                    t.halt()
                pc = t.read_core_register('pc')
                if 0x1FFF0000 <= pc < 0x20000000 or pc < 0x08000000:
                    sp = t.read32(0x08000000)
                    flash_pc = t.read32(0x08000004)
                    if sp != 0 and sp != 0xFFFFFFFF and flash_pc != 0 and flash_pc != 0xFFFFFFFF:
                        t.write32(0xE000ED08, 0x08000000)
                        t.write_core_register('sp', sp)
                        t.write_core_register('pc', flash_pc)
                t.resume()
                time.sleep(0.08)
            except Exception:
                try:
                    t.resume()
                except Exception:
                    pass

            cb_addr = self._locate_rtt_cb(t)
            if cb_addr is None:
                time.sleep(0.1)
                cb_addr = self._locate_rtt_cb(t)
            if cb_addr is None:
                close_pyocd_session_safely(session)
                lock.release()
                return {"target_connected": True, "probe": probe_info, "rtt_found": False, "error": "No SEGGER RTT block in SRAM"}
            return {
                "target_connected": True,
                "rtt_found": True,
                "probe": probe_info,
                "cb_addr": cb_addr,
                "cb_hex": f"0x{cb_addr:08X}",
                "session": session,
                "lock": lock,
            }
        except Exception as e:
            try:
                close_pyocd_session_safely(session)
            except Exception:
                pass
            lock.release()
            return {"target_connected": False, "probe": probe_info, "rtt_found": False, "error": str(e)}

    def close_rtt_session(self, rtt_handle: Optional[Dict[str, Any]]) -> None:
        """Close persistent RTT PyOCD session and release the cross-process lock."""
        if not rtt_handle:
            return
        sess = rtt_handle.get("session")
        if sess is not None:
            try:
                close_pyocd_session_safely(sess)
            except Exception:
                pass
            rtt_handle["session"] = None
            time.sleep(0.3)
        lock = rtt_handle.get("lock")
        if lock is not None:
            try:
                lock.release()
            except Exception:
                pass
            rtt_handle["lock"] = None

    def rtt_exchange(self, text: str, timeout_s: float = 0.4, rtt_handle: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Write one command over RTT DownBuffer[0] and wait for response line in one session."""
        payload = (text or "").encode("utf-8", errors="replace")
        if not payload:
            return {"target_connected": True, "rtt_found": True, "data": ""}

        if rtt_handle and rtt_handle.get("session") and rtt_handle.get("cb_addr"):
            t = rtt_handle["session"].board.target
            cb_addr = rtt_handle["cb_addr"]
            try:
                self._drain_up_buffer(t, cb_addr)
                written = self._write_down_buffer(t, cb_addr, payload)
                if written == 0:
                    return {"target_connected": True, "rtt_found": True, "bytes_written": 0, "data": "", "error": "RTT DownBuffer[0] full"}
                deadline = time.perf_counter() + max(0.05, float(timeout_s))
                chunks: List[str] = []
                while time.perf_counter() < deadline:
                    part = self._drain_up_buffer(t, cb_addr)
                    if part:
                        chunks.append(part)
                        if "\n" in part:
                            time.sleep(0.004)
                            tail = self._drain_up_buffer(t, cb_addr)
                            if tail:
                                chunks.append(tail)
                            break
                    time.sleep(0.004)
                return {"target_connected": True, "rtt_found": True, "bytes_written": written, "data": "".join(chunks)}
            except Exception as e:
                return {"target_connected": False, "rtt_found": False, "bytes_written": 0, "data": "", "error": f"RTT exchange failed: {e}"}

        # One-shot session when caller does not hold a persistent handle
        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "rtt_found": False, "data": "", "error": err}
            try:
                t = session.board.target
                # Auto-recover target if running or halted in ROM bootloader
                try:
                    was_halted = t.is_halted()
                    if not was_halted:
                        t.halt()
                    pc = t.read_core_register('pc')
                    if 0x1FFF0000 <= pc < 0x20000000 or pc < 0x08000000:
                        sp = t.read32(0x08000000)
                        flash_pc = t.read32(0x08000004)
                        if sp != 0 and sp != 0xFFFFFFFF and flash_pc != 0 and flash_pc != 0xFFFFFFFF:
                            t.write32(0xE000ED08, 0x08000000)
                            t.write_core_register('sp', sp)
                            t.write_core_register('pc', flash_pc)
                    t.resume()
                    time.sleep(0.08)
                except Exception:
                    try:
                        t.resume()
                    except Exception:
                        pass

                cb_addr = self._locate_rtt_cb(t)
                if cb_addr is None:
                    return {"target_connected": True, "probe": probe_info, "rtt_found": False, "data": "", "error": "SEGGER RTT Control Block not found in SRAM."}
                self._drain_up_buffer(t, cb_addr)
                written = self._write_down_buffer(t, cb_addr, payload)
                if written == 0:
                    return {"target_connected": True, "probe": probe_info, "rtt_found": True, "bytes_written": 0, "data": "", "error": "RTT DownBuffer[0] full"}
                deadline = time.perf_counter() + max(0.05, float(timeout_s))
                chunks = []
                while time.perf_counter() < deadline:
                    part = self._drain_up_buffer(t, cb_addr)
                    if part:
                        chunks.append(part)
                        if "\n" in part:
                            time.sleep(0.005)
                            tail = self._drain_up_buffer(t, cb_addr)
                            if tail:
                                chunks.append(tail)
                            break
                    time.sleep(0.005)
                return {"target_connected": True, "probe": probe_info, "rtt_found": True, "bytes_written": written, "data": "".join(chunks)}
            except Exception as e:
                return {"target_connected": False, "rtt_found": False, "bytes_written": 0, "data": "", "error": f"RTT exchange failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def sample_signals(
        self,
        addresses: Optional[List[int]] = None,
        sample_count: int = 32,
        interval_ms: float = 5.0,
        bit_mask: int = 0xFFFF,
        bit_names: Optional[Dict[int, str]] = None,
    ) -> Dict[str, Any]:
        """
        Capture high-speed real-time MMIO samples over SWD without halting CPU execution.
        Returns raw numeric register values plus per-bit logic channels (0/1) for logic scope rendering.
        """
        target_addrs = [int(a) & 0xFFFFFFFF for a in (addresses or [0x40010808, 0x4001100C])][:4]
        count = max(2, min(int(sample_count), 256))
        sleep_s = max(0.0, min(float(interval_ms) / 1000.0, 0.25))

        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "error": err}
            try:
                t = session.board.target
                t0 = time.perf_counter()
                samples: List[Dict[str, Any]] = []
                active_bits: List[int] = [b for b in range(32) if (bit_mask & (1 << b))]
                if not active_bits:
                    active_bits = list(range(16))

                primary_addr = target_addrs[0]
                for i in range(count):
                    now_us = round((time.perf_counter() - t0) * 1_000_000)
                    row_vals: Dict[str, int] = {}
                    for addr in target_addrs:
                        row_vals[f"0x{addr:08X}"] = t.read32(addr)

                    primary_val = row_vals[f"0x{primary_addr:08X}"]
                    row: Dict[str, Any] = {
                        "idx": i,
                        "t_us": now_us,
                        "t_ms": round(now_us / 1000.0, 3),
                        "values": row_vals,
                        "primary_val": primary_val,
                    }
                    # Expose logic channels CH<bit> and optional custom label
                    for bit in active_bits:
                        bit_state = 1 if (primary_val & (1 << bit)) else 0
                        row[f"CH{bit}"] = bit_state
                        if bit_names and bit in bit_names:
                            row[bit_names[bit]] = bit_state

                    samples.append(row)
                    if sleep_s > 0 and i < count - 1:
                        time.sleep(sleep_s)

                channels = [
                    {
                        "bit": b,
                        "key": f"CH{b}",
                        "label": (bit_names or {}).get(b, f"CH{b}"),
                    }
                    for b in active_bits[:16]
                ]
                return {
                    "target_connected": True,
                    "probe": probe_info,
                    "addresses": [f"0x{a:08X}" for a in target_addrs],
                    "primary_address": f"0x{primary_addr:08X}",
                    "sample_count": len(samples),
                    "channels": channels,
                    "samples": samples,
                }
            except Exception as e:
                return {"target_connected": False, "probe": probe_info, "error": f"Signal capture failed: {e}"}
            finally:
                close_pyocd_session_safely(session)

    def inspect_swo_itm(
        self,
        enable_itm: bool = False,
        baud_hz: int = 2_000_000,
        sysclk_hz: int = 72_000_000,
    ) -> Dict[str, Any]:
        """Inspect CoreSight DEMCR/TPIU/ITM SWO trace hardware state over SWD."""
        TPIU_ACPR = 0xE0040010
        TPIU_SPPR = 0xE00400F0
        TPIU_FFCR = 0xE0040304
        ITM_TER0 = 0xE0000E00
        ITM_TCR = 0xE0000E80
        DEMCR = CORTEX_M_DEBUG_REGS["DEMCR"]

        with get_shared_probe_lock():
            session, probe_info, err = self._open_session("attach")
            if not session:
                return {"target_connected": False, "probe": probe_info, "error": err}
            try:
                t = session.board.target
                demcr = t.read32(DEMCR)
                if enable_itm:
                    demcr |= (1 << 24)  # TRCENA
                    t.write32(DEMCR, demcr)
                    prescaler = max(0, (sysclk_hz // max(1, baud_hz)) - 1)
                    t.write32(TPIU_ACPR, prescaler)
                    t.write32(TPIU_SPPR, 2)  # Async SWO (NRZ)
                    t.write32(TPIU_FFCR, 0x100)
                    t.write32(ITM_TCR, (1 << 0) | (1 << 3) | (1 << 16))  # ITMENA | TXENA | TraceBusID=1
                    t.write32(ITM_TER0, 0x00000001)  # Stimulus port 0

                demcr_now = t.read32(DEMCR)
                tpiu_acpr = t.read32(TPIU_ACPR)
                tpiu_sppr = t.read32(TPIU_SPPR)
                itm_tcr = t.read32(ITM_TCR)
                itm_ter0 = t.read32(ITM_TER0)

                probe_has_swo = bool(getattr(session.probe, "has_swo", False) or hasattr(session.probe, "swo_start"))
                trcena = bool(demcr_now & (1 << 24))
                itmena = bool(itm_tcr & 0x01)

                return {
                    "target_connected": True,
                    "probe": probe_info,
                    "trcena": trcena,
                    "itm_enabled": itmena,
                    "stimulus_port_0_enabled": bool(itm_ter0 & 0x01),
                    "probe_swo_stream_supported": probe_has_swo,
                    "registers": {
                        "DEMCR": f"0x{demcr_now:08X}",
                        "TPIU_ACPR": f"0x{tpiu_acpr:08X}",
                        "TPIU_SPPR": f"0x{tpiu_sppr:08X}",
                        "ITM_TCR": f"0x{itm_tcr:08X}",
                        "ITM_TER0": f"0x{itm_ter0:08X}",
                    },
                    "note": (
                        "CoreSight ITM/TPIU active on chip; 4-pin SWD cables without PB3/SWO wire cannot receive SWO bytes on host (use SEGGER RTT for 2-wire streaming)."
                        if not probe_has_swo
                        else "Probe reports hardware SWO streaming capability."
                    ),
                }
            except Exception as e:
                return {"target_connected": False, "probe": probe_info, "error": f"SWO/ITM check failed: {e}"}
            finally:
                close_pyocd_session_safely(session)


swd_debugger = SWDDebugger()

