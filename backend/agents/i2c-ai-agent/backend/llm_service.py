import re
"""Ollama / Groq LLM Integration Layer.

Wraps calls to a locally running Ollama instance with streaming support,
JSON-schema-constrained output, and automatic fallback to rule engine.
"""
import asyncio
import json
import logging
import os
from typing import Any, AsyncGenerator, Callable, Dict, Optional

import httpx
import yaml

logger = logging.getLogger("uart_agent.llm_service")

PROMPTS_DIR = os.path.join(os.path.dirname(__file__), "prompts")

# Errors that indicate a dead TCP socket — all trigger a client rebuild + retry
_TCP_RESET_ERRORS = (
    httpx.ReadError,
    httpx.RemoteProtocolError,
    httpx.ConnectError,
    httpx.PoolTimeout,
    ConnectionResetError,
    OSError,
)


def _load_config():
    config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    try:
        with open(config_path, "r") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


class LLMService:
    """Manages all interactions with the LLM (Groq / Ollama / Auto-Fallback)."""

    def __init__(self, host: str = None, model: str = None, timeout: int = None, protocol: str = "uart", prompts_dir: str = None):
        config = _load_config()
        self.protocol = protocol
        self.prompts_dir = prompts_dir or PROMPTS_DIR
        
        # User Preference Mode: 'auto' | 'online' | 'offline'
        self.engine_mode = "auto"
        self.active_provider = "groq"  # 'groq' | 'ollama' | 'rule_engine'
        
        # --- GROQ CONFIGURATION ---
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self.groq_host = host or "https://api.groq.com/openai/v1"
        self.groq_model = model or "openai/gpt-oss-20b"
        self.groq_available = False
        
        # --- OLLAMA CONFIGURATION ---
        ollama_cfg = config.get("ollama", {})
        self.ollama_host = str(ollama_cfg.get("host", "http://127.0.0.1:11434")).replace("http://localhost:", "http://127.0.0.1:")
        self.ollama_model = ollama_cfg.get("model", "qwen3.5:4b")
        self.ollama_available = False
        
        self.model = self.groq_model
        self.timeout = timeout or 5
        self.available = False
        
        self._groq_headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        self._groq_client = self._make_groq_client()
        ollama_timeout = float(ollama_cfg.get("timeout_seconds", 120))
        self._ollama_client = httpx.AsyncClient(timeout=httpx.Timeout(connect=2.0, read=ollama_timeout, write=10.0, pool=5.0), trust_env=False)

    def _make_groq_client(self) -> httpx.AsyncClient:
        """Create a fresh Groq AsyncClient. Called on init and after TCP resets."""
        return httpx.AsyncClient(
            timeout=httpx.Timeout(connect=10.0, read=60.0, write=10.0, pool=5.0),
            headers=self._groq_headers,
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
        )

    async def check_health(self) -> bool:
        """Check availability of Groq and Ollama based on self.engine_mode."""
        # 1. Check Groq if in auto or online mode
        self.groq_available = False
        if self.engine_mode in ("auto", "online"):
            try:
                resp = await self._groq_client.get(f"{self.groq_host}/models")
                if resp.status_code == 200:
                    data = resp.json()
                    model_names = [m.get("id", "") for m in data.get("data", [])]
                    self.groq_available = any(self.groq_model in n for n in model_names) or len(model_names) > 0
                    if self.groq_available and not any(self.groq_model in n for n in model_names):
                        preferred = ["openai/gpt-oss-20b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
                        matched = [p for p in preferred if p in model_names]
                        self.groq_model = matched[0] if matched else model_names[0]
            except Exception:
                self.groq_available = False

        # 2. Check Ollama if in auto or offline mode
        self.ollama_available = False
        if self.engine_mode in ("auto", "offline"):
            try:
                resp = await self._ollama_client.get(f"{self.ollama_host}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    model_names = [m.get("name", "") for m in data.get("models", [])]
                    self.ollama_available = len(model_names) > 0
                    if self.ollama_available:
                        qwen35 = [m for m in model_names if "qwen3.5" in m.lower() or "qwen-3.5" in m.lower()]
                        if qwen35:
                            self.ollama_model = qwen35[0]
                        elif self.ollama_model not in model_names:
                            self.ollama_model = model_names[0]
            except Exception:
                self.ollama_available = False

        # 3. Determine active provider
        if self.engine_mode == "online":
            self.active_provider = "groq" if self.groq_available else "rule_engine"
            self.available = self.groq_available
            self.model = self.groq_model
        elif self.engine_mode == "offline":
            self.active_provider = "ollama" if self.ollama_available else "rule_engine"
            self.available = self.ollama_available
            self.model = self.ollama_model
        else:  # 'auto'
            if self.groq_available:
                self.active_provider = "groq"
                self.available = True
                self.model = self.groq_model
            elif self.ollama_available:
                self.active_provider = "ollama"
                self.available = True
                self.model = self.ollama_model
            else:
                self.active_provider = "rule_engine"
                self.available = False
                self.model = "Rule Engine (Fallback)"

        return self.available

    async def get_engine_status(self) -> dict:
        """Get live AI engine status."""
        await self.check_health()
        return {
            "engine_mode": self.engine_mode,
            "active_provider": self.active_provider,
            "is_online": self.groq_available,
            "model": self.model,
            "groq_available": self.groq_available,
            "ollama_available": self.ollama_available
        }

    async def set_engine_mode(self, mode: str) -> dict:
        """Set AI Engine preference mode ('auto', 'online', 'offline')."""
        if mode in ("auto", "online", "offline"):
            self.engine_mode = mode
            logger.info(f"AI Engine mode changed to: {mode}")
        return await self.get_engine_status()

    async def list_models(self) -> list:
        """List available LLM models."""
        try:
            if self.active_provider == "groq":
                resp = await self._groq_client.get(f"{self.groq_host}/models")
                if resp.status_code == 200:
                    data = resp.json()
                    return [m.get("id", "") for m in data.get("data", [])]
            elif self.active_provider == "ollama":
                resp = await self._ollama_client.get(f"{self.ollama_host}/api/tags")
                if resp.status_code == 200:
                    return [m.get("name", "") for m in resp.json().get("models", [])]
        except Exception:
            pass
        return []

    def set_model(self, model: str):
        """Change the active model."""
        self.model = model
        if self.active_provider == "groq":
            self.groq_model = model
        else:
            self.ollama_model = model
        logger.info(f"Switched to model: {model}")

    async def _call_ollama(self, prompt: str, stream: bool = False) -> dict:
        """Make a generate call to the active LLM with JSON output format & auto-fallback.

        Groq calls are retried up to 3 times with exponential back-off when the
        remote host forcibly resets the TCP connection (wsarecv / ReadError).
        The httpx client is rebuilt on every TCP-reset so stale sockets are never
        reused.
        """
        if not self.available:
            return {"error": "LLM unavailable, using RuleEngine"}

        # ── Groq with retry ────────────────────────────────────────────────────
        if self.active_provider == "groq":
            payload = {
                "model": self.groq_model,
                "messages": [
                    {"role": "system", "content": "You are an expert embedded firmware validation AI. Always output valid raw JSON."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,
                "max_completion_tokens": 4096,
            }

            max_retries = 3
            for attempt in range(1, max_retries + 1):
                try:
                    resp = await self._groq_client.post(
                        f"{self.groq_host}/chat/completions", json=payload
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        response_text = (
                            data.get("choices", [{}])[0]
                                .get("message", {})
                                .get("content", "{}")
                        )
                        return self._parse_json_response(response_text)

                    # Non-200 is a server-side error — no point retrying same request
                    logger.warning(
                        f"Groq API HTTP {resp.status_code} (attempt {attempt}/{max_retries}). "
                        "Falling back to Ollama/RuleEngine."
                    )
                    break

                except _TCP_RESET_ERRORS as tcp_err:
                    # Rebuild the client so the dead socket is discarded
                    try:
                        await self._groq_client.aclose()
                    except Exception:
                        pass
                    self._groq_client = self._make_groq_client()

                    if attempt < max_retries:
                        wait = 2 ** (attempt - 1)          # 1s, 2s, 4s …
                        logger.warning(
                            f"Groq TCP reset ({tcp_err.__class__.__name__}: {tcp_err}). "
                            f"Retrying in {wait}s … (attempt {attempt}/{max_retries})"
                        )
                        await asyncio.sleep(wait)
                    else:
                        logger.warning(
                            f"Groq TCP reset — all {max_retries} retries exhausted. "
                            "Falling back to Ollama/RuleEngine."
                        )

                except Exception as e:
                    logger.warning(
                        f"Groq call failed ({e.__class__.__name__}: {e}) on attempt "
                        f"{attempt}/{max_retries}. Falling back."
                    )
                    break

            # Auto-mode: cascade to Ollama after Groq failure
            if self.engine_mode == "auto" and self.ollama_available:
                self.active_provider = "ollama"

        # ── Ollama (no retry — local, should be stable) ────────────────────────
        if self.active_provider == "ollama":
            payload = {
                "model": self.ollama_model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "format": "json",
                "options": {
                    "temperature": 0.3,
                    "num_predict": 16384,
                }
            }
            try:
                resp = await self._ollama_client.post(
                    f"{self.ollama_host}/api/chat", json=payload
                )
                if resp.status_code == 200:
                    data = resp.json()
                    response_text = data.get("message", {}).get("content", "{}")
                    return self._parse_json_response(response_text)
            except Exception as e:
                logger.error(f"Ollama call failed: {e}")

        return {"error": "LLM calls failed, triggering RuleEngine"}

    def _parse_json_response(self, response_text: str) -> dict:
        """Sanitizes thinking tags, markdown fencing, and extracts valid JSON."""
        response_text = re.sub(r"<think>.*?</think>", "", response_text, flags=re.DOTALL).strip()
        response_text = re.sub(r"```(?:json)?\s*(.*?)\s*```", r"\1", response_text, flags=re.DOTALL).strip()

        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            match = re.search(r'```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```', response_text, re.DOTALL | re.IGNORECASE)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    pass

            start = response_text.find('{')
            end = response_text.rfind('}')
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(response_text[start:end+1])
                except json.JSONDecodeError:
                    pass

            logger.error(f"Failed to parse LLM JSON: {response_text[:300]}")
            return {"error": "Invalid JSON from LLM", "raw": response_text[:300]}


    def _load_prompt(self, skill_name: str) -> str:
        """Load a prompt template from the prompts/ directory, with protocol support."""
        if self.protocol != "uart" and os.path.exists(os.path.join(self.prompts_dir, f"{self.protocol}_{skill_name}.txt")):
            path = os.path.join(self.prompts_dir, f"{self.protocol}_{skill_name}.txt")
        else:
            path = os.path.join(self.prompts_dir, f"{skill_name}.txt")
        with open(path, "r") as f:
            return f.read()

    # ────────── 8 LLM Skills ──────────

    async def analyze_bsp(self, driver_files: str, config_files: str, device_tree: str) -> dict:
        """Skill 1: Analyze BSP source to extract testable features."""
        template = self._load_prompt("analyze_bsp")
        prompt = template.format(
            driver_files=driver_files,
            config_files=config_files,
            device_tree=device_tree,
        )
        return await self._call_ollama(prompt)

    async def map_requirements(self, features: list) -> dict:
        """Skill 2: Map features to testable requirements with priority."""
        template = self._load_prompt("map_requirements")
        prompt = template.format(features=json.dumps(features, indent=2))
        return await self._call_ollama(prompt)

    async def generate_test_cases(self, testable_items: list, mcu_profile: dict, **kwargs) -> dict:
        """Skill 3: Generate concrete test cases."""
        template = self._load_prompt("generate_test_cases")
        
        # Pull optional formatting args or set defaults
        uart_config = kwargs.get("uart_config", "Not specified")
        telemetry_format = kwargs.get("telemetry_format", "Not specified")
        client_specification = kwargs.get("client_specification", "Not specified")
        
        # If any of these are dicts/lists, dump them nicely
        if isinstance(uart_config, (dict, list)):
            uart_config = json.dumps(uart_config, indent=2)
        if isinstance(telemetry_format, (dict, list)):
            telemetry_format = json.dumps(telemetry_format, indent=2)
        if isinstance(client_specification, (dict, list)):
            client_specification = json.dumps(client_specification, indent=2)

        prompt = template.format(
            testable_items=json.dumps(testable_items, indent=2),
            mcu_profile=json.dumps(mcu_profile, indent=2),
            uart_config=uart_config,
            telemetry_format=telemetry_format,
            client_specification=client_specification
        )
        return await self._call_ollama(prompt)

    async def prioritize_tests(self, test_cases: list, past_results: list) -> dict:
        """Skill 4: Prioritize test execution order."""
        template = self._load_prompt("prioritize_tests")
        prompt = template.format(
            test_cases=json.dumps(test_cases, indent=2),
            past_results=json.dumps(past_results[-50:], indent=2),  # Last 50
        )
        return await self._call_ollama(prompt)

    async def analyze_output(self, test_id: str, raw_log: str, expected_pattern: str,
                             timeout_ms: int) -> dict:
        """Skill 5: Analyze test output for pass/fail/blocked."""
        template = self._load_prompt("analyze_output")
        prompt = template.format(
            test_id=test_id,
            raw_log=raw_log,
            expected_pattern=expected_pattern,
            timeout_ms=timeout_ms,
        )
        return await self._call_ollama(prompt)

    async def detect_anomaly(self, metrics_timeseries: list) -> dict:
        """Skill 6: Detect anomalies in telemetry data."""
        template = self._load_prompt("detect_anomaly")
        prompt = template.format(
            metrics_timeseries=json.dumps(metrics_timeseries[-100:], indent=2),
        )
        return await self._call_ollama(prompt)

    async def root_cause_analysis(self, failed_test: dict, logs: str,
                                   mcu_profile: dict, past_failures: list) -> dict:
        """Skill 7: Root cause analysis on failed tests."""
        template = self._load_prompt("root_cause_analysis")
        prompt = template.format(
            failed_test=json.dumps(failed_test, indent=2),
            test_id=failed_test.get("id", "unknown"),
            logs=logs[:2000],
            mcu_profile=json.dumps(mcu_profile, indent=2),
            past_failures=json.dumps(past_failures[-20:], indent=2),
        )
        return await self._call_ollama(prompt)

    async def generate_report(self, all_results: dict) -> dict:
        """Skill 8: Generate a human-readable validation report."""
        template = self._load_prompt("generate_report")
        prompt = template.format(
            all_results=json.dumps(all_results, indent=2),
        )
        return await self._call_ollama(prompt)

    async def close(self):
        await self._client.aclose()
