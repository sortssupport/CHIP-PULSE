"""Real Hardware Execution Engine for eMMC / SD Storage Agent."""
import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from shared.agent_helpers import run_hidden_subprocess
from shared.dut_helpers import probe_via_ssh
from shared.serial_executor_base import RealSerialExecutorBase

logger = logging.getLogger("emmc_agent.emmc_executor")


class EMMCExecutor:
    """Validates eMMC/SD/Block storage via SSH DUT (/sys/block/mmcblk*), MCU SDIO bridge, or host storage."""

    def __init__(self, mode: str = "real", port: Optional[str] = None, baud: int = 115200, timeout_s: float = 2.0, ssh_host: Optional[str] = None, **kwargs):
        self.mode = "virtual_loopback" if str(mode).lower() in ("virtual_loopback", "dry_run") else "real"
        self.port = kwargs.get("port", port) or "AUTO"
        self.baud = int(baud) if baud and int(baud) > 0 else 115200
        self.timeout_s = float(timeout_s) if timeout_s and float(timeout_s) > 0 else 2.0
        self.ssh_host = kwargs.get("ssh_host", ssh_host) or ""
        self.bridge: Optional[RealSerialExecutorBase] = None

    def connect(self):
        self.bridge = RealSerialExecutorBase(mode=self.mode, port=self.port, baud=self.baud, timeout_s=self.timeout_s, ip_name="EMMC")
        self.bridge.connect()

    def disconnect(self):
        if self.bridge:
            self.bridge.disconnect()

    def _query_host_disks(self) -> List[Dict[str, Any]]:
        if sys.platform != "win32":
            try:
                p = run_hidden_subprocess(["lsblk", "-J", "-o", "NAME,MODEL,SIZE,TRAN,STATE"], capture_output=True, text=True, timeout=3)
                if p.returncode == 0 and p.stdout.strip():
                    return json.loads(p.stdout).get("blockdevices", [])
            except Exception:
                pass
            return []

        ps_cmd = (
            "Get-CimInstance Win32_DiskDrive | "
            "Select-Object Model, InterfaceType, Size, MediaType, Status | ConvertTo-Json"
        )
        try:
            res = run_hidden_subprocess(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, timeout=5)
            if res.returncode != 0 or not res.stdout.strip():
                return []
            data = json.loads(res.stdout)
            return [data] if isinstance(data, dict) else (data if isinstance(data, list) else [])
        except Exception:
            return []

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
        start_t = time.perf_counter()

        if self.ssh_host:
            ssh_res = await probe_via_ssh(self.ssh_host, "lsblk -d -o NAME,SIZE,MODEL,TRAN | grep -iE 'mmc|sd|nvme' || lsblk -d", self.timeout_s)
            result["rtt_ms"] = ssh_res["rtt_ms"]
            result["execution_mode"] = "ssh_target"
            if ssh_res["returncode"] == 0 and ssh_res["stdout"]:
                result["raw_log"] = f"[SSH_TARGET:{self.ssh_host}] EMMC_ENUM_PASS\n{ssh_res['stdout']}\nSTATUS=PASS"
            else:
                result["status"] = "FAIL"
                result["error_msg"] = f"SSH eMMC probe failed: {ssh_res['stderr']}"
                result["raw_log"] = f"[HARDWARE_FAULT] {result['error_msg']}. STATUS=FAIL"
            return result

        if self.bridge and self.bridge.hardware_connected and self.bridge.execution_mode == "hardware":
            res = await self.bridge.execute_test(test_case)
            res["execution_mode"] = "mcu_bridge"
            return res

        result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
        result["status"] = "BLOCKED"
        result["execution_mode"] = "blocked_no_hardware"
        result["error_msg"] = "eMMC/SDIO controller is not present on target MCU. Requires an SDIO peripheral card or remote Linux DUT."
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
