"""AI Root Cause Analysis & Interactive Debugging Chat Engine.

Supports both Local LLM (Ollama) and Online LLM (Groq / OpenAI compatible).
Analyzes hardware validation failures, application runtime exceptions, and serial telemetry errors,
providing actionable step-by-step remediation suggestions and an interactive debugging chat.
"""

import os
import re
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional
import httpx
from pydantic import BaseModel

logger = logging.getLogger("flasher_agent.ai_rca")

# Resolve root .env for API keys
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ENV_PATH = os.path.join(ROOT_DIR, ".env")

def _get_groq_key() -> str:
    key = os.getenv("GROQ_API_KEY", "")
    if not key:
        env_candidates = [
            ENV_PATH,
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".env")),
            os.path.join(os.getcwd(), ".env"),
        ]
        for ep in env_candidates:
            if not os.path.exists(ep):
                continue
            try:
                with open(ep, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip().startswith("GROQ_API_KEY="):
                            key = line.strip().split("=", 1)[1].strip().strip('"').strip("'")
                            if key:
                                break
            except Exception:
                pass
            if key:
                break
    return key or ""

class RCARequest(BaseModel):
    error_message: str
    error_log: Optional[str] = ""
    context: Optional[Dict[str, Any]] = None
    target_mcu: Optional[str] = None
    affected_ip: Optional[str] = None
    engine_preference: Optional[str] = None  # 'auto' | 'online' | 'local'

class ChatMessage(BaseModel):
    role: str  # 'user' | 'assistant' | 'system'
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    system_context: Optional[str] = ""
    engine_preference: Optional[str] = None

class ModeRequest(BaseModel):
    mode: str  # 'auto' | 'online' | 'local'
    model: Optional[str] = None

class AIRCAEngine:
    def __init__(self):
        self.mode = "auto"  # 'auto', 'online', 'local'
        self.groq_api_key = _get_groq_key()
        self.groq_host = "https://api.groq.com/openai/v1"
        self.groq_model = "openai/gpt-oss-20b"
        
        self.ollama_host = "http://127.0.0.1:11434"
        self.ollama_model = "qwen3.5:4b"
        
        self._groq_client: Optional[httpx.AsyncClient] = None
        self._ollama_client: Optional[httpx.AsyncClient] = None

    def _get_groq_client(self) -> httpx.AsyncClient:
        if self._groq_client is None or self._groq_client.is_closed:
            self._groq_client = httpx.AsyncClient(
                timeout=httpx.Timeout(connect=3.0, read=10.0, write=4.0, pool=3.0),
                headers={
                    "Authorization": f"Bearer {self.groq_api_key}",
                    "Content-Type": "application/json"
                },
                limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)
            )
        return self._groq_client

    def _get_ollama_client(self) -> httpx.AsyncClient:
        if self._ollama_client is None or self._ollama_client.is_closed:
            self._ollama_client = httpx.AsyncClient(
                timeout=httpx.Timeout(connect=1.5, read=120.0, write=10.0, pool=5.0),
                trust_env=False
            )
        return self._ollama_client

    async def check_status(self) -> Dict[str, Any]:
        """Check availability of Online (Groq) and Local (Ollama) providers."""
        groq_ok = False
        groq_models: List[str] = []
        ollama_ok = False
        ollama_models: List[str] = []

        async def _check_groq():
            nonlocal groq_ok, groq_models
            if self.mode == "local":
                return
            try:
                client = self._get_groq_client()
                r = await client.get(f"{self.groq_host}/models")
                if r.status_code == 200:
                    groq_ok = True
                    data = r.json()
                    groq_models = [
                        m.get("id") for m in data.get("data", [])
                        if "llama" in m.get("id", "").lower()
                        or "mixtral" in m.get("id", "").lower()
                        or "gemma" in m.get("id", "").lower()
                    ][:8]
                    if self.groq_model not in groq_models and groq_models:
                        groq_models.insert(0, self.groq_model)
            except Exception:
                groq_ok = False

        async def _check_ollama():
            nonlocal ollama_ok, ollama_models
            if self.mode == "online":
                return
            try:
                client = self._get_ollama_client()
                r = await client.get(f"{self.ollama_host}/api/tags")
                if r.status_code == 200:
                    ollama_ok = True
                    data = r.json()
                    ollama_models = [m.get("name") for m in data.get("models", [])]
                    if ollama_models:
                        qwen35_match = [m for m in ollama_models if "qwen3.5" in m.lower() or "qwen-3.5" in m.lower()]
                        if qwen35_match:
                            self.ollama_model = qwen35_match[0]
                        elif self.ollama_model not in ollama_models:
                            self.ollama_model = ollama_models[0]
            except Exception:
                ollama_ok = False

        await asyncio.gather(_check_groq(), _check_ollama())

        # Active provider determination
        if self.mode == "online":
            active_provider = "groq" if groq_ok else "fallback_rule"
            active_model = self.groq_model
        elif self.mode == "local":
            active_provider = "ollama" if ollama_ok else "fallback_rule"
            active_model = self.ollama_model
        else:  # auto
            if groq_ok:
                active_provider = "groq"
                active_model = self.groq_model
            elif ollama_ok:
                active_provider = "ollama"
                active_model = self.ollama_model
            else:
                active_provider = "fallback_rule"
                active_model = "Rule-Based Expert System"

        normalized_mode = "offline" if self.mode == "local" else self.mode
        return {
            "mode": self.mode,
            "engine_mode": normalized_mode,
            "active_provider": active_provider,
            "active_model": active_model,
            "model": active_model,
            "is_online": groq_ok,
            "groq_available": groq_ok,
            "ollama_available": ollama_ok,
            "groq": {
                "available": groq_ok,
                "current_model": self.groq_model,
                "available_models": groq_models,
            },
            "ollama": {
                "available": ollama_ok,
                "host": self.ollama_host,
                "current_model": self.ollama_model,
                "available_models": ollama_models,
            }
        }

    async def call_llm(self, system_prompt: str, user_prompt: str, preference: Optional[str] = None, json_mode: bool = True) -> Dict[str, Any]:
        """Calls the LLM with automatic failover between Groq (Online) and Ollama (Local)."""
        target_mode = preference or self.mode

        providers_to_try = []
        if target_mode == "online":
            providers_to_try = ["groq"]
        elif target_mode == "local":
            providers_to_try = ["ollama"]
        else: # auto
            providers_to_try = ["groq", "ollama"]

        last_error = None
        for provider in providers_to_try:
            if provider == "groq":
                try:
                    payload = {
                        "model": self.groq_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        "temperature": 0.2 if json_mode else 0.5,
                        "max_completion_tokens": 4096,
                    }
                    if json_mode:
                        payload["response_format"] = {"type": "json_object"}

                    client = self._get_groq_client()
                    resp = await client.post(f"{self.groq_host}/chat/completions", json=payload)
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        return {
                            "content": content,
                            "provider": "Groq Online",
                            "model": self.groq_model
                        }
                    else:
                        logger.warning(f"Groq returned {resp.status_code}: {resp.text}")
                except Exception as e:
                    logger.warning(f"Groq call failed: {e}")
                    last_error = e

            elif provider == "ollama":
                try:
                    payload = {
                        "model": self.ollama_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        "stream": False,
                        "think": False,
                        "options": {
                            "temperature": 0.2 if json_mode else 0.5,
                            "num_predict": 2048
                        }
                    }
                    if json_mode:
                        payload["format"] = "json"

                    client = self._get_ollama_client()
                    resp = await client.post(f"{self.ollama_host}/api/chat", json=payload)
                    if resp.status_code == 200:
                        content = resp.json()["message"]["content"]
                        return {
                            "content": content,
                            "provider": "Local Ollama",
                            "model": self.ollama_model
                        }
                    else:
                        logger.warning(f"Ollama returned {resp.status_code}: {resp.text}")
                except Exception as e:
                    logger.warning(f"Ollama call failed: {e}")
                    last_error = e

        return {
            "content": None,
            "error": str(last_error or "All LLM providers unavailable"),
            "provider": "RuleEngine Fallback",
            "model": "Deterministic Expert Knowledge"
        }

    async def analyze_error(self, req: RCARequest) -> Dict[str, Any]:
        """Performs comprehensive Root Cause Analysis on an error or failure log."""
        system_prompt = (
            "You are a Principal Embedded Systems & BSP Validation Debugger. "
            "Analyze the given error log/exception from real hardware testing. "
            "Identify the root cause, severity, affected hardware/software component, and provide concrete, "
            "executable step-by-step suggestions and copyable code or commands to solve the issue. "
            "You MUST output raw JSON matching this schema:\n"
            "{\n"
            '  "detected_issue": "Short descriptive title of the error",\n'
            '  "root_cause": "Detailed technical explanation of what caused this failure",\n'
            '  "severity": "Critical" | "High" | "Medium" | "Low",\n'
            '  "affected_component": "e.g. UART Driver, PyOCD SWD, Socket Network, HAL",\n'
            '  "confidence": 95,\n'
            '  "suggested_fix": "Clear 1-2 sentence primary recommendation",\n'
            '  "actionable_steps": ["Step 1: ...", "Step 2: ...", "Step 3: ..."],\n'
            '  "suggested_code_or_command": "Executable CLI command, C code, or Python fix",\n'
            '  "related_logs": ["key log snippet 1", "key log snippet 2"]\n'
            "}"
        )

        user_prompt = (
            f"TARGET MCU: {req.target_mcu or 'STM32F103xE'}\n"
            f"AFFECTED IP: {req.affected_ip or 'Embedded System / Peripheral'}\n"
            f"PRIMARY ERROR:\n{req.error_message}\n\n"
            f"FULL LOG / STACK TRACE:\n{req.error_log or 'No stack trace provided'}\n\n"
            f"CONTEXT DATA: {json.dumps(req.context or {})}\n"
        )

        llm_res = await self.call_llm(system_prompt, user_prompt, preference=req.engine_preference, json_mode=True)
        
        parsed = None
        if llm_res.get("content"):
            content = llm_res["content"].strip()
            # Sanitize thinking tags and markdown fencing
            content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
            content = re.sub(r"```(?:json)?\s*(.*?)\s*```", r"\1", content, flags=re.DOTALL).strip()
            try:
                parsed = json.loads(content)
            except Exception:
                start = content.find('{')
                end = content.rfind('}')
                if start != -1 and end != -1:
                    try:
                        parsed = json.loads(content[start:end+1])
                    except Exception:
                        pass

        # Fallback to rule engine if LLM failed or output couldn't parse
        if not parsed:
            parsed = self._rule_based_rca(req.error_message, req.error_log or "")

        parsed["engine_used"] = f"{llm_res.get('provider', 'Local')} ({llm_res.get('model', 'Expert System')})"
        return parsed

    def _rule_based_rca(self, error_message: str, error_log: str) -> Dict[str, Any]:
        """Deterministic rule-based expert RCA fallback."""
        err_combined = f"{error_message} {error_log}".lower()

        # 1. loop:// virtual port error on Windows
        if "loop://" in err_combined or "oserror(22" in err_combined or "the filename, directory name" in err_combined:
            return {
                "detected_issue": "Virtual Loopback Port Syntax Incompatible with Windows Serial Subsystem",
                "root_cause": "pyserial on Windows does not support 'loop://' URL syntax as a native COM port; Win32 CreateFile() rejects URL paths with WinError 123.",
                "severity": "High",
                "affected_component": "UART Driver Serial Layer (serial_discovery.py / pyserial)",
                "confidence": 98,
                "suggested_fix": "Configure a physical COM port (e.g., COM3) or configure pyserial.serial_for_url() / mock serial loopback stream for simulation.",
                "actionable_steps": [
                    "Plug in USB-to-UART adapter (CP2102/CH340/FTDI) and connect TX (PA9) to RX (PA10).",
                    "Verify active COM port in Device Manager or click 'Scan Connected Board'.",
                    "If running in simulation mode without hardware, use Python's io.BytesIO or simulated virtual socket bridge instead of raw serial.Serial('loop://')."
                ],
                "suggested_code_or_command": "$port = (Get-WmiObject Win32_SerialPort).DeviceID\nWrite-Host \"Detected COM port: $port\"",
                "related_logs": [
                    "could not open port 'loop://': OSError(22, 'The filename, directory name, or volume label syntax is incorrect.', None, 123)"
                ]
            }

        # 2. Socket WinError 10013 / 10048 permission or port bind conflict
        if "10013" in err_combined or "10048" in err_combined or "forbidden by its access permissions" in err_combined:
            return {
                "detected_issue": "TCP Socket Port Conflict or Windows Permission Restriction",
                "root_cause": "WinError 10048 occurs when another background agent process is already bound to the port. WinError 10013 occurs when Windows Reserved Port ranges (Hyper-V / NAT) block the socket.",
                "severity": "Critical",
                "affected_component": "FastAPI Network Listener / Socket Subsystem",
                "confidence": 96,
                "suggested_fix": "Kill orphaned background python processes holding ports 8000-8012 and restart the multi-agent launcher.",
                "actionable_steps": [
                    "Run Stop-Process on all orphaned python processes.",
                    "Verify free ports 8000-8012 with Get-NetTCPConnection.",
                    "Relaunch start_all_agents.py."
                ],
                "suggested_code_or_command": "Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force\npython start_all_agents.py --mode real",
                "related_logs": [
                    "ERROR: [Errno 10048] error while attempting to bind on address ('0.0.0.0', 8010)",
                    "ERROR: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions"
                ]
            }

        # 3. SWD / PyOCD Probe Transfer Fault
        if "swd" in err_combined or "memory transfer fault" in err_combined or "idcode" in err_combined:
            return {
                "detected_issue": "SWD Debug Probe Bus Communication Fault",
                "root_cause": "The ST-Link/DAPLink probe failed to read CoreSight debug registers, typically caused by target MCU sleep mode, missing VDD power, or loose SWCLK/SWDIO wiring.",
                "severity": "High",
                "affected_component": "PyOCD / ST-Link SWD Interface",
                "confidence": 90,
                "suggested_fix": "Check 3.3V power to MCU, ensure NRST is connected, and hold reset briefly while connecting.",
                "actionable_steps": [
                    "Verify ST-Link SWDIO and SWCLK jumper wires are firmly connected.",
                    "Check that the target MCU 3.3V LED is illuminated.",
                    "Click 'Scan Connected Board' to trigger hardware re-detection."
                ],
                "suggested_code_or_command": "pyocd cmd -t stm32f103rc -c read32 0xE0042000",
                "related_logs": [
                    "Memory transfer fault (read) @ 0xe000ed00-0xe000ed03"
                ]
            }

        # Generic embedded error fallback
        return {
            "detected_issue": "Hardware Validation Execution Anomaly",
            "root_cause": error_message[:180],
            "severity": "Medium",
            "affected_component": "Target Peripheral Driver / HAL",
            "confidence": 85,
            "suggested_fix": "Inspect register configurations, verify clock gating (RCC), and check pin multiplexing.",
            "actionable_steps": [
                "Review the real-time telemetry logs for prior warnings.",
                "Check MCU datasheet for peripheral clock frequency constraints.",
                "Test in Simulation Mode to isolate hardware defects from driver logic."
            ],
            "suggested_code_or_command": "// Check peripheral enable\nRCC->APB2ENR |= RCC_APB2ENR_IOPAEN;",
            "related_logs": [error_message[:120]]
        }

    async def chat(self, req: ChatRequest) -> Dict[str, Any]:
        """Interactive chat with the Embedded AI Validation Assistant."""
        system_prompt = (
            "You are the MCU BSP AI Assistant — an expert in embedded systems, ARM Cortex-M/SoC hardware validation, "
            "register-level drivers, RTOS/Linux BSPs, serial buses (UART, SPI, I2C, CAN, USB, Ethernet), and debug tools (PyOCD, OpenOCD, ST-Link). "
            "Assist the engineer with root-cause debugging, code fixes, explanations of application logs, and test advice. "
            "Use clear, professional markdown formatting, bullet points, and copyable C/Python/Shell code blocks where relevant.\n"
            f"Active Context: {req.system_context or 'Platform active in real hardware mode.'}"
        )

        # Convert chat history into prompt or message list
        target_mode = req.engine_preference or self.mode
        providers = ["groq"] if target_mode == "online" else (["ollama"] if target_mode == "local" else ["groq", "ollama"])

        last_error = None
        for provider in providers:
            if provider == "groq":
                try:
                    msgs = [{"role": "system", "content": system_prompt}]
                    for m in req.messages:
                        msgs.append({"role": m.role, "content": m.content})

                    payload = {
                        "model": self.groq_model,
                        "messages": msgs,
                        "temperature": 0.6,
                        "max_completion_tokens": 3000,
                    }
                    client = self._get_groq_client()
                    resp = await client.post(f"{self.groq_host}/chat/completions", json=payload)
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        return {
                            "response": content,
                            "provider": "Groq Online",
                            "model": self.groq_model
                        }
                except Exception as e:
                    last_error = e

            elif provider == "ollama":
                try:
                    msgs = [{"role": "system", "content": system_prompt}]
                    for m in req.messages:
                        msgs.append({"role": m.role, "content": m.content})

                    payload = {
                        "model": self.ollama_model,
                        "messages": msgs,
                        "stream": False,
                        "think": False,
                        "options": {"temperature": 0.6, "num_predict": 2048}
                    }
                    client = self._get_ollama_client()
                    resp = await client.post(f"{self.ollama_host}/api/chat", json=payload)
                    if resp.status_code == 200:
                        content = resp.json()["message"]["content"]
                        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                        return {
                            "response": content,
                            "provider": "Local Ollama",
                            "model": self.ollama_model
                        }
                except Exception as e:
                    last_error = e

        return {
            "response": (
                "**AI Assistant Offline**: Could not connect to Online (Groq) or Local (Ollama) AI models.\n\n"
                f"*Error details*: `{str(last_error)}`\n\n"
                "**Quick Suggestions**:\n"
                "1. If using Local AI, ensure Ollama is running: `ollama run qwen3.5:4b`\n"
                "2. If using Online AI, verify your internet connection and `GROQ_API_KEY` in `.env`."
            ),
            "provider": "Offline System",
            "model": "Fallback"
        }

# Global singleton
ai_rca_engine = AIRCAEngine()
