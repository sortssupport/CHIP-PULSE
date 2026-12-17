"""Tests for the shared IP-agent framework (backend/core) using the UART plugin.

Run:  python -m pytest tests/test_core_agent.py -q
No hardware, network, or real knowledge-base files are used.
"""
import asyncio
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "backend")
UART_DIR = os.path.join(BACKEND, "agents", "uart-ai-agent", "backend")
for p in (BACKEND, UART_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi.testclient import TestClient  # noqa: E402

from core.agent import BSPFile, IPAgent, IPSpec, PipelineRun, RunRequest, safe_upload_name  # noqa: E402
from rule_engine import RuleEngine  # noqa: E402  (UART)
from uart_executor import UARTExecutor  # noqa: E402

LEGACY_UART_ROUTES = {
    "/api/uart/upload", "/api/uart/discover", "/api/uart/models", "/api/uart/models/select",
    "/api/uart/engine/status", "/api/uart/engine/mode", "/api/uart/status", "/api/uart/pipeline-state",
    "/api/uart/run", "/api/uart/stop", "/api/uart/kb/stats", "/api/uart/results/summary",
    "/api/uart/results/tests", "/api/uart/analysis", "/api/uart/test-cases", "/ws/pipeline",
}


class FakeKB:
    def __init__(self):
        self.saved_results = []

    async def init_db(self):
        pass

    async def save_test_cases(self, cases):
        pass

    async def get_recent_results(self, limit=50):
        return []

    async def save_results(self, results, run_id, mcu):
        self.saved_results.extend(results)

    async def get_stats(self):
        return {"runs": 0}


class FakeLearning:
    async def get_active_rules(self):
        return []


class FakeLLM:
    """LLM double: 'available' controls whether skills are attempted; 'hang' simulates a slow model."""

    def __init__(self, available=False, hang=False, skill_timeout=0.2):
        self.available = available
        self.hang = hang
        self.skill_timeout = skill_timeout
        self.active_provider = "ollama" if available else "rule_engine"
        self.model = "fake"
        self.calls = []

    async def check_health(self):
        return self.available

    async def get_engine_status(self):
        return {"active_provider": self.active_provider}

    async def set_engine_mode(self, mode):
        return {"engine_mode": mode}

    async def list_models(self):
        return []

    def __getattr__(self, skill):
        async def _skill(*args, **kwargs):
            self.calls.append(skill)
            if self.hang:
                await asyncio.sleep(10)
            if skill == "analyze_bsp":
                return {"features": [{"id": "FEAT-AI", "name": "AI-found feature"}]}
            return {"error": "not implemented in fake"}
        return _skill


def make_agent(tmp_path, llm=None):
    spec = IPSpec(
        slug="uart", name="UART", agent_dir=str(tmp_path), rule_engine=RuleEngine,
        make_executor=lambda run: UARTExecutor(run.mode, run.port, run.baud),
        bsp_files=[
            BSPFile("targets/stm32f1/uart_hal.c", "void hal_uart_init(uint32_t baud){}"),
            BSPFile("hal/hal_uart.h", "#define BAUD_RATE 115200"),
            BSPFile("targets/stm32f1/board_config.h", "#define BOARD_MCU_NAME \"STM32F103xE\""),
        ],
        default_pins="PA2(TX)/PA3(RX) USART2",
        error_counters=["framing_errors", "parity_errors"],
    )
    agent = IPAgent(spec, llm=llm or FakeLLM(), kb_db=FakeKB(), learning_loop=FakeLearning())
    agent.firmware_dir = os.path.join(ROOT, "firmware")
    agent.fetch_board_context = lambda: {"boardName": "Test Board", "targetMcu": "STM32F103xE", "comPort": "N/A"}
    return agent


def test_safe_upload_name_strips_directories():
    assert safe_upload_name("../../evil.txt") == "evil.txt"
    assert safe_upload_name("..\\..\\Windows\\evil.bat") == "evil.bat"
    assert safe_upload_name("C:\\Users\\x\\spec.pdf") == "spec.pdf"
    assert safe_upload_name("") == "upload.bin"
    assert safe_upload_name(None) == "upload.bin"


def test_routes_match_legacy_contract(tmp_path):
    paths = {getattr(r, "path", None) for r in make_agent(tmp_path).app.routes}
    missing = LEGACY_UART_ROUTES - paths
    assert not missing, f"routes missing vs legacy agent: {missing}"


def test_upload_cannot_escape_uploads_dir(tmp_path):
    client = TestClient(make_agent(tmp_path).app)
    r = client.post("/api/uart/upload", files={"file": ("../../escape.txt", b"x")})
    assert r.json() == {"status": "success", "filename": "escape.txt"}
    assert (tmp_path / "uploads" / "escape.txt").exists()
    assert not (tmp_path.parent.parent / "escape.txt").exists()


def test_cors_rejects_foreign_origin(tmp_path):
    client = TestClient(make_agent(tmp_path).app)
    ok = client.get("/api/uart/status", headers={"Origin": "http://localhost:5173"})
    bad = client.get("/api/uart/status", headers={"Origin": "https://evil.example"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in bad.headers


def _run_pipeline(agent):
    messages = []

    async def capture(msg):
        messages.append(msg)

    agent.broadcast = capture
    run = PipelineRun(agent, RunRequest(mode="virtual_loopback", port="loop://"))
    run.is_running = True
    asyncio.run(run.run())
    return run, messages


def test_full_pipeline_rule_engine(tmp_path):
    agent = make_agent(tmp_path)
    run, msgs = _run_pipeline(agent)
    seen = {(m["stage"], m["substage"], m["status"]) for m in msgs}
    for stage in [("planning", "bsp_analysis", "done"), ("planning", "test_generation", "done"),
                  ("execution", "executor", "done"), ("evaluation", "coverage", "done"),
                  ("results", "report", "done")]:
        assert stage in seen, f"missing pipeline event {stage}"
    assert ("pipeline", "global", "error") not in seen
    assert agent.counters["total"] == len(agent.executed_tests) > 0
    assert agent.counters["execution_mode"] == "virtual_loopback"
    assert set(run.engines.values()) == {"rule_engine"}
    assert not run.is_running


def test_bsp_rule_engine_sees_full_source(tmp_path):
    """Regression: the fallback used to analyze only the first 6000 chars sent to the LLM."""
    agent = make_agent(tmp_path)
    c_code, h_code, cfg = agent.read_bsp_files()
    full = RuleEngine.analyze_bsp(c_code, h_code, cfg)["features"]
    _, msgs = _run_pipeline(agent)
    bsp = next(m for m in msgs if m["substage"] == "bsp_analysis" and m["status"] == "done")
    assert len(bsp["data"]["features"]) == len(full)


def test_ai_result_used_and_tagged(tmp_path):
    agent = make_agent(tmp_path, llm=FakeLLM(available=True))
    run, msgs = _run_pipeline(agent)
    bsp = next(m for m in msgs if m["substage"] == "bsp_analysis" and m["status"] == "done")
    assert bsp["data"]["engine"] == "ai:ollama"
    assert any(f["id"] == "FEAT-AI" for f in bsp["data"]["features"])
    # Skills the fake cannot answer fall back and are tagged as such
    assert run.engines["generate_report"] == "rule_engine"


def test_slow_llm_falls_back_after_timeout(tmp_path):
    agent = make_agent(tmp_path, llm=FakeLLM(available=True, hang=True, skill_timeout=0.05))
    run, msgs = _run_pipeline(agent)
    assert run.engines["analyze_bsp"] == "rule_engine"
    assert ("results", "report", "done") in {(m["stage"], m["substage"], m["status"]) for m in msgs}


def test_stop_interrupts_pipeline(tmp_path):
    agent = make_agent(tmp_path)
    msgs = []

    async def capture(msg):
        msgs.append(msg)
        if msg["substage"] == "test_generation" and msg["status"] == "done":
            run.stop()

    agent.broadcast = capture
    run = PipelineRun(agent, RunRequest(mode="virtual_loopback", port="loop://"))
    asyncio.run(run.run())
    assert msgs[-1]["data"] == {"message": "Stopped by user"}
    assert not any(m["stage"] == "execution" for m in msgs)


FRAMEWORK_AGENTS = ["uart", "spi", "i2c", "can", "gpio", "adc", "dac", "pwm"]

_LOAD_SNIPPET = r"""
import importlib.util, json, os, sys
sys.argv = ["main.py"]
spec = importlib.util.spec_from_file_location("agent_main", "main.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(json.dumps({"slug": mod.agent.spec.slug,
                  "paths": sorted(p for p in (getattr(r, "path", None) for r in mod.app.routes) if p)}))
"""


@pytest.mark.parametrize("slug", FRAMEWORK_AGENTS)
def test_framework_agent_loads_with_legacy_routes(slug):
    """Each migrated agent's main.py builds an IPAgent exposing the legacy route set."""
    import json
    import subprocess

    agent_dir = os.path.join(BACKEND, "agents", f"{slug}-ai-agent", "backend")
    proc = subprocess.run([sys.executable, "-X", "utf8", "-c", _LOAD_SNIPPET], cwd=agent_dir,
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-2000:]
    info = json.loads(proc.stdout.strip().splitlines()[-1])
    assert info["slug"] == slug
    expected = {p.replace("/api/uart/", f"/api/{slug}/") for p in LEGACY_UART_ROUTES}
    assert expected <= set(info["paths"]), expected - set(info["paths"])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
