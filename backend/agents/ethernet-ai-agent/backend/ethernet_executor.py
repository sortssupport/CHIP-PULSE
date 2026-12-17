"""Real Hardware & Network Execution Engine for Ethernet Agent."""
import asyncio
import logging
import os
import socket
import sys
import time
from typing import Any, Dict, List, Optional

_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from shared.dut_helpers import probe_via_mcu_bridge, probe_via_ssh
from shared.serial_executor_base import RealSerialExecutorBase

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

logger = logging.getLogger("ethernet_agent.ethernet_executor")


class EthernetExecutor:
    """Validates Ethernet link, ICMP ping RTT, TCP handshake, or MCU RMII/PHY telemetry."""

    def __init__(
        self,
        mode: str = "real",
        port: Optional[str] = None,
        baud: int = 115200,
        timeout_s: float = 2.0,
        target_ip: Optional[str] = None,
        ssh_host: Optional[str] = None,
        **kwargs,
    ):
        self.mode = "virtual_loopback" if str(mode).lower() in ("virtual_loopback", "dry_run") else "real"
        self.port = kwargs.get("port", port) or "AUTO"
        self.baud = int(baud) if baud and int(baud) > 0 else 115200
        self.timeout_s = float(timeout_s) if timeout_s and float(timeout_s) > 0 else 2.0
        self.target_ip = kwargs.get("target_ip", target_ip) or ""
        self.ssh_host = kwargs.get("ssh_host", ssh_host) or ""
        self.bridge: Optional[RealSerialExecutorBase] = None

    def connect(self):
        self.bridge = RealSerialExecutorBase(mode=self.mode, port=self.port, baud=self.baud, timeout_s=self.timeout_s, ip_name="ETH")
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
        target_ip = str(test_case.get("target_ip") or self.target_ip or "").strip()
        start_t = time.perf_counter()

        # 1. SSH Target inspection if external Linux SoC/SBC specified
        if self.ssh_host:
            ssh_res = await probe_via_ssh(self.ssh_host, "ip -brief link show; ethtool eth0 2>/dev/null || true", self.timeout_s)
            result["rtt_ms"] = ssh_res["rtt_ms"]
            result["execution_mode"] = "ssh_target"
            if ssh_res["returncode"] == 0 and ssh_res["stdout"]:
                result["raw_log"] = f"[SSH_TARGET:{self.ssh_host}] ETHERNET_LINK_PASS\n{ssh_res['stdout']}\nSTATUS=PASS"
            else:
                result["status"] = "FAIL"
                result["error_msg"] = f"SSH Ethernet probe failed: {ssh_res['stderr']}"
                result["raw_log"] = f"[HARDWARE_FAULT] SSH probe error: {ssh_res['stderr']}. STATUS=FAIL\r\n"
            return result

        # 2. MCU RMII/MII PHY telemetry over physical USB-UART bridge if connected
        if self.bridge and self.bridge.hardware_connected:
            bridge_res = await self.bridge.execute_test(test_case)
            bridge_res["execution_mode"] = "mcu_bridge" if self.bridge.execution_mode == "hardware" else self.bridge.execution_mode
            return bridge_res

        # 3. Direct ICMP Ping if an explicit target IP is supplied
        if target_ip and ("ping" in tc_name or "latency" in tc_name or "rtt" in tc_name):
            cmd = ["ping", "-n" if sys.platform == "win32" else "-c", "1", "-w", str(int(self.timeout_s * 1000)), target_ip]
            try:
                p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                stdout, _ = await asyncio.wait_for(p.communicate(), timeout=self.timeout_s + 1.0)
                result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
                result["execution_mode"] = "target_network"
                out_str = stdout.decode("ascii", errors="replace").strip()
                if p.returncode == 0:
                    result["raw_log"] = f"[TARGET_NETWORK] ETHERNET_PING_PASS: {target_ip} reachable\n{out_str}\nSTATUS=PASS"
                else:
                    result["status"] = "FAIL"
                    result["error_msg"] = f"Target {target_ip} unreachable over ICMP ping."
                    result["raw_log"] = f"[HARDWARE_FAULT] Ping to {target_ip} failed: {out_str}. STATUS=FAIL"
                return result
            except Exception as e:
                result["status"] = "FAIL"
                result["error_msg"] = f"Ping error: {e}"
                result["raw_log"] = f"[HARDWARE_FAULT] {e}. STATUS=FAIL"
                return result

        # 4. Direct TCP probe if explicit target_ip provided
        if target_ip:
            test_port = int(test_case.get("port", 80))
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(min(self.timeout_s, 1.5))
                conn_res = s.connect_ex((target_ip, test_port))
                s.close()
                result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
                result["execution_mode"] = "target_network"
                if conn_res == 0:
                    result["raw_log"] = f"[TARGET_NETWORK] ETHERNET_TCP_PASS: Connected to {target_ip}:{test_port}. STATUS=PASS"
                else:
                    result["status"] = "FAIL"
                    result["error_msg"] = f"TCP connect to {target_ip}:{test_port} failed (errno={conn_res})."
                    result["raw_log"] = f"[HARDWARE_FAULT] TCP connect error={conn_res} on {target_ip}:{test_port}. STATUS=FAIL"
                return result
            except Exception as e:
                result["status"] = "FAIL"
                result["error_msg"] = f"TCP probe exception: {e}"
                result["raw_log"] = f"[HARDWARE_FAULT] {e}. STATUS=FAIL"
                return result

        # Nothing connected to probe
        result["rtt_ms"] = round((time.perf_counter() - start_t) * 1000, 2)
        result["status"] = "BLOCKED"
        result["execution_mode"] = "blocked_no_hardware"
        result["error_msg"] = "Ethernet MAC/PHY is not present on target STM32 MCU. Requires remote Linux DUT (SSH) or RMII/SPI Ethernet bridge."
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
