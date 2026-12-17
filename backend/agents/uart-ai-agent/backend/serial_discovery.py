"""Serial Discovery & Auto-Configuration Module.

Enumerates COM/serial ports, auto-detects baud rate with confidence scoring,
identifies MCU from boot banners and USB VID/PID.
"""
import json
import logging
import os
import re
import string
import sys
import time
from dataclasses import dataclass, field, asdict
from typing import List, Optional

import serial
import serial.tools.list_ports
import yaml

logger = logging.getLogger("uart_agent.serial_discovery")


@dataclass
class BaudCandidate:
    baud: int
    confidence: float = 0.0
    ascii_ratio: float = 0.0
    banner_match: bool = False
    framing_ok: bool = True
    raw_sample: str = ""


@dataclass
class DiscoveredPort:
    port: str
    baud: int
    confidence: float
    mcu_guess: str
    hwid: str
    description: str
    candidates: List[BaudCandidate] = field(default_factory=list)


def load_config():
    config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def load_mcu_profiles():
    config = load_config()
    profiles_path = os.path.join(os.path.dirname(__file__), config.get("profiles_path", "mcu_profiles.json"))
    with open(profiles_path, "r") as f:
        profiles = json.load(f).get("profiles", [])
    try:
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
        if root_dir not in sys.path:
            sys.path.insert(0, root_dir)
        from shared.agent_helpers import merge_custom_mcu_into_profiles
        return merge_custom_mcu_into_profiles(profiles)
    except Exception:
        return profiles


def enumerate_ports() -> List[dict]:
    """List all available physical MCU serial ports (excluding virtual Bluetooth links)."""
    ports = []
    for p in serial.tools.list_ports.comports():
        text = f"{p.device} {p.description or ''} {p.manufacturer or ''} {p.hwid or ''}".lower()
        if any(k in text for k in ['bluetooth', 'bth', 'bthenum', 'rfcomm', 'standard serial over bluetooth']):
            continue
        ports.append({
            "port": p.device,
            "description": p.description or "",
            "hwid": p.hwid or "",
            "vid": p.vid,
            "pid": p.pid,
            "manufacturer": p.manufacturer or "",
            "serial_number": p.serial_number or "",
        })
    logger.info(f"Enumerated {len(ports)} physical serial port(s)")
    return ports



def score_baud(port: str, baud: int, timeout_ms: int = 500,
               boot_patterns: Optional[List[str]] = None) -> BaudCandidate:
    """Open a port at a given baud rate and score the response."""
    candidate = BaudCandidate(baud=baud)
    timeout_s = timeout_ms / 1000.0

    try:
        ser = serial.Serial(
            port=port,
            baudrate=baud,
            timeout=timeout_s,
            write_timeout=timeout_s,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
        )
    except serial.SerialException as e:
        logger.debug(f"Cannot open {port}@{baud}: {e}")
        candidate.confidence = 0.0
        return candidate

    try:
        # Flush any stale data
        ser.reset_input_buffer()

        # Wait for data (passive listen)
        time.sleep(timeout_s)
        raw = ser.read(ser.in_waiting or 256)

        if not raw:
            candidate.confidence = 0.0
            candidate.raw_sample = ""
            return candidate

        # --- Heuristic: printable ASCII ratio ---
        printable = set(string.printable.encode("ascii"))
        ascii_count = sum(1 for b in raw if b in printable)
        candidate.ascii_ratio = ascii_count / len(raw) if raw else 0.0

        # Decode for pattern matching
        try:
            text = raw.decode("ascii", errors="replace")
        except Exception:
            text = ""
        candidate.raw_sample = text[:200]

        # --- Pattern: boot banner match ---
        if boot_patterns:
            for pattern in boot_patterns:
                try:
                    if re.search(pattern, text, re.IGNORECASE):
                        candidate.banner_match = True
                        break
                except re.error:
                    pass

        # --- Framing: check for excessive replacement chars (indicates wrong baud) ---
        garbage_ratio = text.count("\ufffd") / len(text) if text else 0.0
        candidate.framing_ok = garbage_ratio < 0.3

        # --- Composite confidence ---
        score = 0.0
        score += candidate.ascii_ratio * 0.5        # 50% weight on ASCII ratio
        score += (1.0 if candidate.banner_match else 0.0) * 0.3  # 30% on banner
        score += (1.0 if candidate.framing_ok else 0.0) * 0.2    # 20% on framing
        candidate.confidence = round(min(score, 1.0), 3)

    except serial.SerialException as e:
        logger.debug(f"Error reading {port}@{baud}: {e}")
        candidate.framing_ok = False
        candidate.confidence = 0.0
    finally:
        ser.close()

    return candidate


def active_probe(port: str, baud: int, timeout_ms: int = 500) -> BaudCandidate:
    """Send a benign probe byte and check for echo/ACK."""
    candidate = BaudCandidate(baud=baud)
    timeout_s = timeout_ms / 1000.0

    try:
        ser = serial.Serial(port=port, baudrate=baud, timeout=timeout_s, write_timeout=timeout_s)
    except serial.SerialException:
        candidate.confidence = 0.0
        return candidate

    try:
        ser.reset_input_buffer()

        # Toggle DTR/RTS to wake MCU
        ser.dtr = False
        ser.rts = False
        time.sleep(0.05)
        ser.dtr = True
        ser.rts = True
        time.sleep(0.1)

        # Send carriage return (common universal probe)
        ser.write(b"\r\n")
        time.sleep(timeout_s)

        raw = ser.read(ser.in_waiting or 128)
        if raw:
            try:
                text = raw.decode("ascii", errors="replace")
            except Exception:
                text = ""
            candidate.raw_sample = text[:200]
            printable = set(string.printable.encode("ascii"))
            ascii_count = sum(1 for b in raw if b in printable)
            candidate.ascii_ratio = ascii_count / len(raw) if raw else 0.0
            candidate.confidence = round(candidate.ascii_ratio * 0.7, 3)
        else:
            candidate.confidence = 0.0

    except serial.SerialException:
        candidate.confidence = 0.0
    finally:
        ser.close()

    return candidate


def detect_mcu(port_info: dict, raw_sample: str, profiles: list) -> str:
    """Guess MCU identity from USB VID/PID and boot banner text."""
    # Try VID/PID match first (from hwid)
    hwid = port_info.get("hwid", "")

    # Try boot banner match against profiles
    for profile in profiles:
        pattern = profile.get("boot_banner_regex", "")
        if pattern and raw_sample:
            try:
                if re.search(pattern, raw_sample, re.IGNORECASE):
                    return f"{profile['chip_name']} ({profile['board']})"
            except re.error:
                pass

    # Fallback: check description for common keywords
    desc = port_info.get("description", "").lower()
    if "stm32" in desc or "st-link" in desc:
        return "STM32 (from USB descriptor)"
    if "cp210" in desc:
        return "Unknown (CP2102 bridge)"
    if "ch340" in desc:
        return "Unknown (CH340 bridge)"
    if "ftdi" in desc:
        return "Unknown (FTDI bridge)"

    return "Unknown"


def discover(baud_list: Optional[List[int]] = None,
             probe_timeout_ms: int = 500,
             use_active_probe: bool = False) -> List[DiscoveredPort]:
    """Full discovery: enumerate ports, score baud rates, identify MCUs."""
    config = load_config()
    profiles = load_mcu_profiles()

    if baud_list is None:
        baud_list = config.get("serial", {}).get("baud_rates", [115200])

    timeout = probe_timeout_ms or config.get("serial", {}).get("probe_timeout_ms", 500)

    # Collect boot banner patterns from all profiles
    boot_patterns = []
    for p in profiles:
        pat = p.get("boot_banner_regex", "")
        if pat and pat != ".*":
            boot_patterns.append(pat)

    ports = enumerate_ports()
    results = []

    for port_info in ports:
        port = port_info["port"]
        logger.info(f"Scanning {port}...")
        candidates = []

        for baud in baud_list:
            c = score_baud(port, baud, timeout, boot_patterns)
            if c.confidence > 0:
                candidates.append(c)

        # If passive scan found nothing, try active probe on common bauds
        if not candidates and use_active_probe:
            for baud in [115200, 9600, 57600, 38400]:
                c = active_probe(port, baud, timeout)
                if c.confidence > 0:
                    candidates.append(c)

        if candidates:
            candidates.sort(key=lambda x: x.confidence, reverse=True)
            best = candidates[0]
            mcu_guess = detect_mcu(port_info, best.raw_sample, profiles)

            results.append(DiscoveredPort(
                port=port,
                baud=best.baud,
                confidence=best.confidence,
                mcu_guess=mcu_guess,
                hwid=port_info["hwid"],
                description=port_info["description"],
                candidates=candidates[:5],  # Top 5
            ))
        else:
            results.append(DiscoveredPort(
                port=port,
                baud=0,
                confidence=0.0,
                mcu_guess="No response",
                hwid=port_info["hwid"],
                description=port_info["description"],
            ))

    logger.info(f"Discovery complete: {len(results)} port(s) analyzed")
    return results


def discover_to_dict(results: List[DiscoveredPort]) -> List[dict]:
    """Convert discovery results to JSON-serializable dicts."""
    return [asdict(r) for r in results]
