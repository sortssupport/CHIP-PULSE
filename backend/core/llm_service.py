"""Shared LLM client for all IP agents (Groq cloud -> Ollama local -> rule engine).

One implementation replaces the per-agent ``llm_service.py`` copies. Each agent
passes its own directory so it keeps its own ``config.yaml`` and ``prompts/``.

Config (agent ``config.yaml``)::

    llm:
      skill_timeout_seconds: 45   # max wait for one LLM skill before rule-engine fallback
    ollama:
      host: "http://localhost:11434"
      model: "qwen3.5:4b"
      timeout_seconds: 120

Environment: ``GROQ_API_KEY`` (Groq is skipped entirely when it is unset),
``MCU_LLM_SKILL_TIMEOUT`` overrides ``skill_timeout_seconds``.
"""
import asyncio
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

import httpx
import yaml

DEFAULT_SKILL_TIMEOUT_S = 45.0
GROQ_HOST = "https://api.groq.com/openai/v1"
GROQ_DEFAULT_MODEL = "openai/gpt-oss-20b"
GROQ_PREFERRED_MODELS = ["openai/gpt-oss-20b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant"]

# Prompt-size guards: keep requests under provider payload limits (Groq HTTP 413).
MAX_CASES_IN_PROMPT = 120
MAX_RESULTS_IN_PROMPT = 120

# Errors that indicate a dead TCP socket; they trigger a client rebuild + retry.
_TCP_RESET_ERRORS = (
    httpx.ReadError,
    httpx.RemoteProtocolError,
    httpx.ConnectError,
    httpx.PoolTimeout,
    ConnectionResetError,
    OSError,
)


def load_agent_config(agent_dir: str) -> Dict[str, Any]:
    path = os.path.join(agent_dir, "config.yaml")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


def _compact_case(tc: Dict[str, Any]) -> Dict[str, Any]:
    keys = ("id", "name", "category", "severity", "risk_score", "requirement_id", "instance")
    return {k: tc[k] for k in keys if k in tc}


def _compact_result(r: Dict[str, Any]) -> Dict[str, Any]:
    keys = ("test_id", "test_name", "status", "rtt_ms", "confidence", "execution_mode", "error_msg")
    out = {k: r[k] for k in keys if k in r}
    if r.get("status") == "FAIL" and r.get("raw_log"):
        out["raw_log"] = str(r["raw_log"])[:160]
    return out


class LLMService:
    """Manages all interactions with the LLM (Groq / Ollama / rule-engine fallback)."""

    def __init__(self, agent_dir: str, protocol: str, prompts_dir: Optional[str] = None,
                 logger_name: Optional[str] = None):
        config = load_agent_config(agent_dir)
        self.protocol = protocol
        self.prompts_dir = prompts_dir or os.path.join(agent_dir, "prompts")
        self.log = logging.getLogger(logger_name or f"{protocol}_agent.llm")

        llm_cfg = config.get("llm", {}) or {}
        env_timeout = os.environ.get("MCU_LLM_SKILL_TIMEOUT", "").strip()
        try:
            self.skill_timeout = float(env_timeout or llm_cfg.get("skill_timeout_seconds", DEFAULT_SKILL_TIMEOUT_S))
        except ValueError:
            self.skill_timeout = DEFAULT_SKILL_TIMEOUT_S

        # User preference: 'auto' | 'online' | 'offline'
        self.engine_mode = "auto"
        self.active_provider = "rule_engine"  # 'groq' | 'ollama' | 'rule_engine'

        self.groq_api_key = os.getenv("GROQ_API_KEY", "").strip()
        self.groq_host = GROQ_HOST
        self.groq_model = GROQ_DEFAULT_MODEL
        self.groq_available = False

        ollama_cfg = config.get("ollama", {}) or {}
        self.ollama_host = str(ollama_cfg.get("host", "http://127.0.0.1:11434")).replace(
            "http://localhost:", "http://127.0.0.1:")
        self.ollama_model = ollama_cfg.get("model", "qwen3.5:4b")
        self.ollama_available = False

        self.model = "Rule Engine (Fallback)"
        self.available = False

        self._groq_client = self._make_groq_client()
        ollama_timeout = float(ollama_cfg.get("timeout_seconds", 120))
        self._ollama_client = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=2.0, read=ollama_timeout, write=10.0, pool=5.0),
            trust_env=False,
        )

    # ── Providers ────────────────────────────────────────────────────────────

    def _make_groq_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=httpx.Timeout(connect=10.0, read=60.0, write=10.0, pool=5.0),
            headers={"Authorization": f"Bearer {self.groq_api_key}", "Content-Type": "application/json"},
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
        )

    async def check_health(self) -> bool:
        """Probe Groq and Ollama according to ``engine_mode`` and pick the active provider."""
        self.groq_available = False
        if self.engine_mode in ("auto", "online") and self.groq_api_key:
            try:
                resp = await self._groq_client.get(f"{self.groq_host}/models")
                if resp.status_code == 200:
                    names = [m.get("id", "") for m in resp.json().get("data", [])]
                    self.groq_available = bool(names)
                    if names and self.groq_model not in names:
                        matched = [p for p in GROQ_PREFERRED_MODELS if p in names]
                        self.groq_model = matched[0] if matched else names[0]
            except Exception:
                self.groq_available = False

        self.ollama_available = False
        if self.engine_mode in ("auto", "offline"):
            try:
                resp = await self._ollama_client.get(f"{self.ollama_host}/api/tags")
                if resp.status_code == 200:
                    names = [m.get("name", "") for m in resp.json().get("models", [])]
                    self.ollama_available = bool(names)
                    if names:
                        qwen35 = [m for m in names if "qwen3.5" in m.lower() or "qwen-3.5" in m.lower()]
                        if qwen35:
                            self.ollama_model = qwen35[0]
                        elif self.ollama_model not in names:
                            self.ollama_model = names[0]
            except Exception:
                self.ollama_available = False

        if self.engine_mode == "online":
            use_groq, use_ollama = self.groq_available, False
        elif self.engine_mode == "offline":
            use_groq, use_ollama = False, self.ollama_available
        else:
            use_groq = self.groq_available
            use_ollama = not use_groq and self.ollama_available

        if use_groq:
            self.active_provider, self.model, self.available = "groq", self.groq_model, True
        elif use_ollama:
            self.active_provider, self.model, self.available = "ollama", self.ollama_model, True
        else:
            self.active_provider, self.model, self.available = "rule_engine", "Rule Engine (Fallback)", False
        return self.available

    async def get_engine_status(self) -> dict:
        await self.check_health()
        return {
            "engine_mode": self.engine_mode,
            "active_provider": self.active_provider,
            "is_online": self.groq_available,
            "model": self.model,
            "groq_available": self.groq_available,
            "groq_configured": bool(self.groq_api_key),
            "ollama_available": self.ollama_available,
            "skill_timeout_seconds": self.skill_timeout,
        }

    async def set_engine_mode(self, mode: str) -> dict:
        if mode in ("auto", "online", "offline"):
            self.engine_mode = mode
            self.log.info(f"AI engine mode changed to: {mode}")
        return await self.get_engine_status()

    async def list_models(self) -> list:
        try:
            if self.active_provider == "groq":
                resp = await self._groq_client.get(f"{self.groq_host}/models")
                if resp.status_code == 200:
                    return [m.get("id", "") for m in resp.json().get("data", [])]
            elif self.active_provider == "ollama":
                resp = await self._ollama_client.get(f"{self.ollama_host}/api/tags")
                if resp.status_code == 200:
                    return [m.get("name", "") for m in resp.json().get("models", [])]
        except Exception as e:
            self.log.warning(f"Listing models failed: {e}")
        return []

    def set_model(self, model: str):
        self.model = model
        if self.active_provider == "groq":
            self.groq_model = model
        else:
            self.ollama_model = model
        self.log.info(f"Switched to model: {model}")

    # ── Core call ────────────────────────────────────────────────────────────

    async def _call_llm(self, prompt: str) -> dict:
        """Call the active provider and return parsed JSON, or a dict with ``error``."""
        if not self.available:
            return {"error": "LLM unavailable, using rule engine"}

        provider = self.active_provider
        if provider == "groq":
            result = await self._call_groq(prompt)
            if "error" not in result:
                return result
            if self.engine_mode == "auto" and self.ollama_available:
                provider = "ollama"  # cascade for this call only
            else:
                return result

        if provider == "ollama":
            return await self._call_ollama(prompt)
        return {"error": f"Unknown provider {provider}"}

    async def _call_groq(self, prompt: str) -> dict:
        payload = {
            "model": self.groq_model,
            "messages": [
                {"role": "system", "content": "You are an expert embedded firmware validation AI. Always output valid raw JSON."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_completion_tokens": 4096,
        }
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                resp = await self._groq_client.post(f"{self.groq_host}/chat/completions", json=payload)
                if resp.status_code == 200:
                    text = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "{}")
                    return self._parse_json_response(text)
                self.log.warning(f"Groq HTTP {resp.status_code}: {resp.text[:200]}")
                return {"error": f"Groq HTTP {resp.status_code}"}
            except _TCP_RESET_ERRORS as tcp_err:
                try:
                    await self._groq_client.aclose()
                except Exception:
                    pass
                self._groq_client = self._make_groq_client()
                if attempt < max_retries:
                    wait = 2 ** (attempt - 1)
                    self.log.warning(f"Groq connection reset ({tcp_err.__class__.__name__}); retry in {wait}s")
                    await asyncio.sleep(wait)
            except Exception as e:
                self.log.warning(f"Groq call failed: {e.__class__.__name__}: {e}")
                return {"error": str(e)}
        return {"error": "Groq retries exhausted"}

    async def _call_ollama(self, prompt: str) -> dict:
        payload = {
            "model": self.ollama_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.3, "num_predict": 16384},
        }
        try:
            resp = await self._ollama_client.post(f"{self.ollama_host}/api/chat", json=payload)
            if resp.status_code == 200:
                return self._parse_json_response(resp.json().get("message", {}).get("content", "{}"))
            return {"error": f"Ollama HTTP {resp.status_code}"}
        except Exception as e:
            self.log.error(f"Ollama call failed: {e}")
            return {"error": str(e)}

    def _parse_json_response(self, text: str) -> dict:
        """Strip <think> blocks and markdown fences, then extract the JSON object."""
        text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()
        text = re.sub(r"```(?:json)?\s*(.*?)\s*```", r"\1", text, flags=re.DOTALL).strip()
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {"items": parsed}
        except json.JSONDecodeError:
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end > start:
                try:
                    return json.loads(text[start:end + 1])
                except json.JSONDecodeError:
                    pass
        self.log.error(f"Failed to parse LLM JSON: {text[:300]}")
        return {"error": "Invalid JSON from LLM", "raw": text[:300]}

    def _load_prompt(self, skill_name: str) -> str:
        """Load ``<protocol>_<skill>.txt`` if present, else ``<skill>.txt``."""
        specific = os.path.join(self.prompts_dir, f"{self.protocol}_{skill_name}.txt")
        path = specific if os.path.exists(specific) else os.path.join(self.prompts_dir, f"{skill_name}.txt")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    # ── The 8 skills ─────────────────────────────────────────────────────────

    async def analyze_bsp(self, driver_files: str, config_files: str, device_tree: str) -> dict:
        prompt = self._load_prompt("analyze_bsp").format(
            driver_files=driver_files, config_files=config_files, device_tree=device_tree)
        return await self._call_llm(prompt)

    async def map_requirements(self, features: list) -> dict:
        prompt = self._load_prompt("map_requirements").format(features=json.dumps(features, indent=2))
        return await self._call_llm(prompt)

    async def generate_test_cases(self, testable_items: list, mcu_profile: dict, **kwargs) -> dict:
        def _txt(v):
            return json.dumps(v, indent=2) if isinstance(v, (dict, list)) else str(v)
        prompt = self._load_prompt("generate_test_cases").format(
            testable_items=json.dumps(testable_items, indent=2),
            mcu_profile=json.dumps(mcu_profile, indent=2),
            uart_config=_txt(kwargs.get("uart_config", "Not specified")),
            telemetry_format=_txt(kwargs.get("telemetry_format", "Not specified")),
            client_specification=_txt(kwargs.get("client_specification") or "Not specified"),
        )
        return await self._call_llm(prompt)

    async def prioritize_tests(self, test_cases: list, past_results: list) -> dict:
        prompt = self._load_prompt("prioritize_tests").format(
            test_cases=json.dumps([_compact_case(t) for t in test_cases[:MAX_CASES_IN_PROMPT]]),
            past_results=json.dumps([_compact_result(r) for r in past_results[-50:]]),
        )
        return await self._call_llm(prompt)

    async def analyze_output(self, test_id: str, raw_log: str, expected_pattern: str, timeout_ms: int) -> dict:
        prompt = self._load_prompt("analyze_output").format(
            test_id=test_id, raw_log=raw_log, expected_pattern=expected_pattern, timeout_ms=timeout_ms)
        return await self._call_llm(prompt)

    async def detect_anomaly(self, metrics_timeseries: list) -> dict:
        prompt = self._load_prompt("detect_anomaly").format(
            metrics_timeseries=json.dumps([_compact_result(r) for r in metrics_timeseries[-MAX_RESULTS_IN_PROMPT:]]))
        return await self._call_llm(prompt)

    async def root_cause_analysis(self, failed_test: dict, logs: str, mcu_profile: dict, past_failures: list) -> dict:
        prompt = self._load_prompt("root_cause_analysis").format(
            failed_test=json.dumps(failed_test, indent=2),
            test_id=failed_test.get("id", "unknown"),
            logs=(logs or "")[:2000],
            mcu_profile=json.dumps(mcu_profile, indent=2),
            past_failures=json.dumps([_compact_result(r) for r in past_failures[-20:]]),
        )
        return await self._call_llm(prompt)

    async def generate_report(self, all_results: dict) -> dict:
        tests: List[dict] = list(all_results.get("tests", [])) if isinstance(all_results, dict) else []
        summary = {
            "total": len(tests),
            "passed": sum(1 for t in tests if t.get("status") == "PASS"),
            "failed": sum(1 for t in tests if t.get("status") == "FAIL"),
            "blocked": sum(1 for t in tests if t.get("status") == "BLOCKED"),
            "failures": [_compact_result(t) for t in tests if t.get("status") == "FAIL"][:40],
        }
        prompt = self._load_prompt("generate_report").format(all_results=json.dumps(summary, indent=2))
        return await self._call_llm(prompt)

    async def close(self):
        await self._groq_client.aclose()
        await self._ollama_client.aclose()
