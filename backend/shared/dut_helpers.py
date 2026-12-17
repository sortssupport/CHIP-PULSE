"""Shared real-time probing helpers for high-speed bus & display executors (SSH DUT, MCU UART bridge, Host bus)."""
import asyncio
import json
import logging
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

from shared.agent_helpers import hidden_subprocess_kwargs, run_hidden_subprocess
from shared.serial_executor_base import RealSerialExecutorBase

logger = logging.getLogger("shared.dut_helpers")


async def probe_via_mcu_bridge(
    ip_name: str,
    port: Optional[str],
    baud: int,
    stimulus: str,
    timeout_s: float = 1.5,
) -> Optional[Dict[str, Any]]:
    """Send real telemetry stimulus to an attached MCU over physical USB-UART COM port (no loop://)."""
    ex = RealSerialExecutorBase(mode="real", port=port, baud=baud, timeout_s=timeout_s, ip_name=ip_name)
    ex.connect()
    try:
        if not ex.hardware_connected:
            return None
        res = await ex.execute_test({"id": "BRIDGE", "name": ip_name, "stimulus": stimulus, "timeout_ms": int(timeout_s * 1000)})
        res["execution_mode"] = "mcu_bridge"
        return res
    finally:
        ex.disconnect()


async def probe_via_ssh(ssh_host: str, remote_cmd: str, timeout_s: float = 3.0) -> Optional[Dict[str, Any]]:
    """Execute a real non-interactive SSH hardware inspection command on a Linux SoC / target SBC."""
    if not ssh_host:
        return None
    start_t = time.perf_counter()
    try:
        proc = await asyncio.create_subprocess_exec(
            "ssh",
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=2",
            ssh_host,
            remote_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            **({"creationflags": hidden_subprocess_kwargs()["creationflags"]} if sys.platform == "win32" else {}),
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_s + 1.0)
        rtt_ms = round((time.perf_counter() - start_t) * 1000, 2)
        return {
            "returncode": proc.returncode,
            "stdout": stdout.decode("utf-8", errors="replace").strip(),
            "stderr": stderr.decode("utf-8", errors="replace").strip(),
            "rtt_ms": rtt_ms,
        }
    except Exception as e:
        return {"returncode": -1, "stdout": "", "stderr": str(e), "rtt_ms": round((time.perf_counter() - start_t) * 1000, 2)}


def query_win32_video_controllers() -> List[Dict[str, Any]]:
    """Query genuine Win32_VideoController adapters without fabricating fallback resolutions."""
    if sys.platform != "win32":
        return []
    ps_cmd = (
        "Get-CimInstance Win32_VideoController | "
        "Select-Object Name, VideoProcessor, CurrentHorizontalResolution, CurrentVerticalResolution, "
        "CurrentRefreshRate, CurrentBitsPerPixel, AdapterRAM, Status | ConvertTo-Json"
    )
    try:
        res = run_hidden_subprocess(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, timeout=5)
        if res.returncode != 0 or not res.stdout.strip():
            return []
        data = json.loads(res.stdout)
        if isinstance(data, dict):
            return [data]
        return data if isinstance(data, list) else []
    except Exception as e:
        logger.debug(f"Win32_VideoController query notice: {e}")
        return []

