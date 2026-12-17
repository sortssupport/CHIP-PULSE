"""Shared helpers across protocol AI agents (multi-instance expansion, real numeric signal extraction, custom MCU profile merging)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional

try:
    from . import cmsis_pack_loader, pinmux_scheduler
except ImportError:
    import cmsis_pack_loader  # type: ignore
    import pinmux_scheduler  # type: ignore


_DEFAULT_PROTOCOL_INSTANCES: Dict[str, List[str]] = {
    "uart": ["USART1", "USART2", "USART3"],
    "spi": ["SPI1", "SPI2"],
    "i2c": ["I2C1", "I2C2"],
    "can": ["CAN1"],
    "adc": ["ADC1"],
    "dac": ["DAC"],
    "pwm": ["TIM2", "TIM3"],
    "gpio": ["GPIOA", "GPIOB", "GPIOC"],
}

_TELEMETRY_NUMERIC_PATTERNS: List[tuple] = [
    ("voltage_mv", re.compile(r"\bVOLTAGE_MV=(-?\d+(?:\.\d+)?)\b", re.IGNORECASE)),
    ("voltage_mv", re.compile(r"\bV=(-?\d+(?:\.\d+)?)mV\b", re.IGNORECASE)),
    ("adc_raw", re.compile(r"\bADC_RAW=(\d+)\b", re.IGNORECASE)),
    ("dac_mv", re.compile(r"\bDAC_MV=(-?\d+(?:\.\d+)?)\b", re.IGNORECASE)),
    ("freq_hz", re.compile(r"\bFREQ_HZ=(-?\d+(?:\.\d+)?)\b", re.IGNORECASE)),
    ("duty_pct", re.compile(r"\bDUTY_PCT=(-?\d+(?:\.\d+)?)\b", re.IGNORECASE)),
    ("temp_c", re.compile(r"\bTEMP_C=(-?\d+(?:\.\d+)?)\b", re.IGNORECASE)),
    ("elapsed_us", re.compile(r"\bELAPSED=(\d+)us\b", re.IGNORECASE)),
]


def parse_numeric_telemetry(raw_log: str) -> Dict[str, float]:
    """Extract only real hardware-emitted numeric telemetry values (never fabricates mock defaults)."""
    text = str(raw_log or "")
    if not text:
        return {}
    metrics: Dict[str, float] = {}
    for key, regex in _TELEMETRY_NUMERIC_PATTERNS:
        if key in metrics:
            continue
        m = regex.search(text)
        if m:
            try:
                metrics[key] = float(m.group(1))
            except ValueError:
                pass
    return metrics


def build_telemetry_sample(idx: int, tc: Dict[str, Any], res: Dict[str, Any], ts: float) -> Dict[str, Any]:
    """Construct a structured real-time telemetry sample from an executed test result."""
    exec_mode = res.get("execution_mode", "real")
    sample: Dict[str, Any] = {
        "idx": idx,
        "test_id": tc.get("id", f"TC-{idx}"),
        "instance": res.get("instance") or tc.get("instance") or tc.get("peripheral"),
        "rtt_ms": float(res.get("rtt_ms", 0) or 0),
        "tx_bytes": len(str(tc.get("stimulus", "")).encode("utf-8", errors="replace")),
        "rx_bytes": len(str(res.get("raw_log", "")).encode("utf-8", errors="replace")),
        "execution_mode": exec_mode,
        "timestamp": ts,
    }
    numeric = parse_numeric_telemetry(str(res.get("raw_log", "")))
    if numeric:
        sample.update(numeric)
    return sample


def get_protocol_instances(protocol: str, mcu: str = "STM32F103xE") -> List[str]:
    """Discover physical IP instances from uploaded custom SVD when present, else built-in MCU map."""
    proto = (protocol or "").strip().lower()
    periphs = cmsis_pack_loader.get_custom_svd_peripherals(mcu)
    if periphs:
        found: List[str] = []
        for pname in periphs.keys():
            pu = pname.upper()
            if proto == "uart" and ("USART" in pu or "UART" in pu):
                found.append(pname)
            elif proto == "spi" and "SPI" in pu:
                found.append(pname)
            elif proto == "i2c" and "I2C" in pu:
                found.append(pname)
            elif proto == "can" and "CAN" in pu:
                found.append(pname)
            elif proto == "adc" and "ADC" in pu:
                found.append(pname)
            elif proto == "dac" and "DAC" in pu:
                found.append(pname)
            elif proto == "pwm" and ("TIM" in pu or "PWM" in pu):
                found.append(pname)
            elif proto == "gpio" and "GPIO" in pu:
                found.append(pname)
        if found:
            return found

    return list(_DEFAULT_PROTOCOL_INSTANCES.get(proto, [proto.upper()]))


def expand_cases_for_instances(
    cases: List[Dict[str, Any]],
    instances: Optional[List[str]] = None,
    protocol: str = "uart",
    mcu: str = "STM32F103xE",
) -> List[Dict[str, Any]]:
    """
    Replicate test cases across selected hardware IP instances (e.g., ['USART2', 'USART3'])
    while preserving single-instance test IDs cleanly when <= 1 instance is chosen.
    """
    clean_insts = [str(i).strip().upper() for i in (instances or []) if str(i).strip()]
    if not clean_insts:
        return cases

    pin_map = pinmux_scheduler.get_family_pin_map(mcu)

    if len(clean_insts) == 1:
        inst = clean_insts[0]
        pins_dict = pin_map.get(inst)
        pins_str = "/".join(pins_dict.keys()) if pins_dict else None
        out = []
        for tc in cases:
            copy_tc = dict(tc)
            copy_tc["instance"] = inst
            copy_tc["peripheral"] = inst
            if pins_str:
                copy_tc["pins"] = pins_str
            out.append(copy_tc)
        return out

    expanded: List[Dict[str, Any]] = []
    for inst in clean_insts:
        pins_dict = pin_map.get(inst)
        pins_str = "/".join(pins_dict.keys()) if pins_dict else None
        for tc in cases:
            copy_tc = dict(tc)
            orig_id = str(tc.get("id", "TC"))
            copy_tc["id"] = f"{orig_id}-{inst}"
            copy_tc["name"] = f"[{inst}] {tc.get('name', orig_id)}"
            copy_tc["instance"] = inst
            copy_tc["peripheral"] = inst
            if pins_str:
                copy_tc["pins"] = pins_str
            expanded.append(copy_tc)
    return expanded


def merge_custom_mcu_into_profiles(profiles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Append custom uploaded CMSIS-SVD/Pack MCUs into agent discovery profile lists."""
    existing = {str(p.get("name", "")).upper() for p in profiles}
    merged = list(profiles)
    for name, spec in cmsis_pack_loader.load_custom_mcus().items():
        if name.upper() in existing:
            continue
        merged.append({
            "name": name,
            "arch": spec.get("arch", "ARM Cortex-M"),
            "flash_kb": spec.get("flash_kb", 256),
            "ram_kb": spec.get("ram_kb", 48),
            "freq_mhz": spec.get("freq_mhz", 72),
            "boot_banner_regex": re.escape(name),
            "custom": True,
        })
    return merged


def resolve_fallback_board_context(protocol: str, default_pins: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Build board context fallback when Flasher agent (8012) is unreachable.
    Prefers any custom uploaded CMSIS-SVD/Pack MCU before defaulting to STM32F103xE.
    """
    custom_mcus = cmsis_pack_loader.load_custom_mcus()
    if custom_mcus:
        cname, cspec = next(iter(reversed(list(custom_mcus.items()))))
        instances = get_protocol_instances(protocol, cname)
        inst_key = instances[0] if instances else protocol.upper()
        pin_map = pinmux_scheduler.get_family_pin_map(cname).get(inst_key, {})
        pin_str = ", ".join(f"{k}({v})" for k, v in pin_map.items()) if pin_map else f"{inst_key} (from SVD)"
        return {
            "boardName": f"{cname} (Custom SVD/Pack)",
            "targetMcu": cname,
            "arch": cspec.get("arch", "ARM Cortex-M"),
            "freq_mhz": cspec.get("freq_mhz", 72),
            "flash_kb": cspec.get("flash_kb", 256),
            "comPort": "",
            "status": "disconnected",
            "instances": instances,
            "pinMap": {f"{protocol.upper()} Agent": pin_str},
        }
    return {
        "boardName": "STM32F103xE Blue-Pill (default)",
        "targetMcu": "STM32F103xE",
        "comPort": "",
        "status": "disconnected",
        "instances": get_protocol_instances(protocol, "STM32F103xE"),
        "pinMap": default_pins or {},
    }


def hidden_subprocess_kwargs(detach: bool = False) -> Dict[str, Any]:
    """Return platform-safe subprocess kwargs that suppress console window popups on Windows."""
    if sys.platform != "win32" and os.name != "nt":
        return {}
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    if detach:
        flags |= getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
    kwargs: Dict[str, Any] = {"creationflags": flags}
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 0x00000001)
        si.wShowWindow = 0  # SW_HIDE
        kwargs["startupinfo"] = si
    except Exception:
        pass
    return kwargs


def run_hidden_subprocess(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess:
    """Wrapper around subprocess.run that never flashes a Windows console window."""
    if sys.platform == "win32" or os.name == "nt":
        hk = hidden_subprocess_kwargs()
        kwargs["creationflags"] = int(kwargs.get("creationflags", 0)) | hk.get("creationflags", 0)
        if "startupinfo" not in kwargs and "startupinfo" in hk:
            kwargs["startupinfo"] = hk["startupinfo"]
    return subprocess.run(*args, **kwargs)


_PYOCD_PATCHED = False


def patch_third_party_hidden_subprocesses() -> None:
    """Prevent third-party libraries (e.g., PyOCD Windows ST-Link MSD check) from flashing cmd.exe windows."""
    global _PYOCD_PATCHED
    if _PYOCD_PATCHED or (sys.platform != "win32" and os.name != "nt"):
        return
    _PYOCD_PATCHED = True
    try:
        from pyocd.probe.stlink.detect.base import StlinkDetectBase

        @staticmethod
        def _silent_run_cli_process(cmd, shell=True):
            p = subprocess.Popen(
                cmd,
                shell=shell,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                **hidden_subprocess_kwargs(),
            )
            out, err = p.communicate()
            return out, err, p.returncode

        StlinkDetectBase._run_cli_process = _silent_run_cli_process
    except Exception:
        pass


def ensure_ollama_running(wait_seconds: float = 2.0) -> bool:
    """Start local Ollama background daemon automatically if installed and not already listening."""
    import shutil
    import socket
    import time

    def _is_listening() -> bool:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.35)
                return s.connect_ex(("127.0.0.1", 11434)) == 0
        except Exception:
            return False

    if _is_listening():
        return True

    candidates = []
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        prog_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        if local_app:
            candidates.append(os.path.join(local_app, "Programs", "Ollama", "ollama.exe"))
        candidates.append(os.path.join(prog_files, "Ollama", "ollama.exe"))
    which_ollama = shutil.which("ollama")
    if which_ollama:
        candidates.append(which_ollama)

    ollama_exe = next((p for p in candidates if p and os.path.isfile(p)), None)
    if not ollama_exe:
        return False

    try:
        kwargs: Dict[str, Any] = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "stdin": subprocess.DEVNULL,
        }
        if os.name == "nt":
            kwargs.update(hidden_subprocess_kwargs(detach=True))
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen([ollama_exe, "serve"], **kwargs)
    except Exception:
        return False

    deadline = time.monotonic() + max(0.2, wait_seconds)
    while time.monotonic() < deadline:
        if _is_listening():
            return True
        time.sleep(0.2)
    return _is_listening()
