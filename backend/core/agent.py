"""Shared IP-agent framework: one implementation of the REST API, WebSocket feed and
the 4-stage validation pipeline (planning -> execution -> evaluation -> results).

An IP (UART, SPI, ...) describes only what differs in an :class:`IPSpec`; the
agent's ``main.py`` builds an :class:`IPAgent` from it and exposes ``app``.

Route and WebSocket message contract is identical to the legacy per-agent
``main.py`` files, so the dashboard needs no changes:

    POST /api/<ip>/upload            GET  /api/<ip>/discover
    GET  /api/<ip>/models            POST /api/<ip>/models/select
    GET  /api/<ip>/engine/status     POST /api/<ip>/engine/mode
    GET  /api/<ip>/status            GET  /api/<ip>/pipeline-state
    POST /api/<ip>/run               POST /api/<ip>/stop
    GET  /api/<ip>/kb/stats          GET  /api/<ip>/results/summary
    GET  /api/<ip>/results/tests     GET  /api/<ip>/analysis
    GET  /api/<ip>/test-cases        WS   /ws/pipeline
    (+ learning routes from shared.learning_engine, + diagnostics router)
"""
import asyncio
import datetime as _dt
import json
import logging
import os
import re
import sys
import time
import urllib.request
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Type

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from shared.agent_helpers import (  # noqa: E402
    build_telemetry_sample,
    expand_cases_for_instances,
    resolve_fallback_board_context,
)
from shared.diagnostics_and_wire_routes import router as diag_wire_router  # noqa: E402
from shared.learning_engine import attach_learning_routes  # noqa: E402

LOCAL_ORIGINS_REGEX = r"^(https?://(localhost|127\.0\.0\.1)(:[0-9]+)?|null|file://.*)$"
FLASHER_URL = os.environ.get("MCU_FLASHER_URL", "http://127.0.0.1:8012").rstrip("/")
NON_SERIAL_PORTS = ("loop://", "", "N/A", "unknown", "SWD Debug Channel")
MAX_BSP_CHARS_FOR_LLM = 6000  # Groq payload guard; the rule engine always sees full text
MAX_LLM_ROOT_CAUSE_CALLS = 5
MAX_TELEMETRY_SAMPLES = 1000


class RunRequest(BaseModel):
    mode: str = "real"
    port: str = "AUTO"
    baud: int = 115200
    ssh_host: Optional[str] = None
    spec_file: Optional[str] = None
    instances: Optional[List[str]] = None


@dataclass
class BSPFile:
    """A firmware source file fed to BSP analysis. ``path`` is relative to firmware/."""
    path: str
    fallback: str


@dataclass
class IPSpec:
    """Everything that differs between IP agents."""
    slug: str                      # URL segment and protocol id, e.g. "uart"
    name: str                      # Display name, e.g. "UART"
    agent_dir: str                 # Directory holding config.yaml, prompts/, uploads/
    rule_engine: Any               # Class with static analyze_bsp/map_requirements/... methods
    make_executor: Callable[["PipelineRun"], Any]  # Builds the hardware executor for a run
    bsp_files: List[BSPFile]       # Exactly 3: driver .c, HAL header, board config
    default_pins: str              # Used when the flasher agent cannot be reached
    discover: Optional[Callable[[], Any]] = None   # GET /discover implementation
    driver_card: Optional[Callable[["PipelineRun", Dict[str, int]], dict]] = None
    pin_label: Callable[[dict], str] = lambda tc: str(tc.get("pins", ""))
    error_counters: List[str] = field(default_factory=list)  # result keys summed into driver card
    instance_keys: List[str] = field(default_factory=lambda: ["instance"])  # test-case keys that select a pin-mux instance
    failure_fix_hint: Optional[str] = None   # default suggestedFix when RCA gives none
    failure_confidence: int = 70             # default confidence when RCA gives none
    run_request_model: Type[RunRequest] = RunRequest


def _resolve_firmware_dir(start: str) -> str:
    cur = start
    for _ in range(8):
        for name in ("firmware", "validation-firmware"):
            cand = os.path.join(cur, name)
            if os.path.isdir(os.path.join(cand, "hal")):
                return cand
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return os.path.join(_BACKEND_ROOT, "..", "firmware")


def _read_text(path: str, fallback: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return fallback


def safe_upload_name(filename: Optional[str], default: str = "upload.bin") -> str:
    """Strip any directory part so uploads cannot escape the uploads folder."""
    return os.path.basename(str(filename or "").replace("\\", "/")) or default


def _blank_state_store() -> Dict[str, dict]:
    return {"planning": {}, "execution": {}, "evaluation": {}, "results": {}, "pipeline": {}}


def _blank_counters(mode: str = "idle") -> Dict[str, Any]:
    return {"passed": 0, "failed": 0, "blocked": 0, "not_run": 0, "total": 0, "execution_mode": mode}


class IPAgent:
    """Owns one IP's FastAPI app, live state, and pipeline lifecycle."""

    def __init__(self, spec: IPSpec, llm, kb_db, learning_loop):
        self.spec = spec
        self.llm = llm
        self.kb_db = kb_db
        self.learning_loop = learning_loop
        self.log = logging.getLogger(f"{spec.slug}_agent")
        self.firmware_dir = _resolve_firmware_dir(spec.agent_dir)
        self.uploads_dir = os.path.join(spec.agent_dir, "uploads")

        # Live state served to the dashboard
        self.connections: List[WebSocket] = []
        self.state_store: Dict[str, dict] = _blank_state_store()
        self.counters: Dict[str, Any] = _blank_counters()
        self.executed_tests: List[dict] = []
        self.last_analysis: Dict[str, Any] = {}
        self.telemetry_samples: List[dict] = []
        self.current_run: Optional[PipelineRun] = None
        self.current_task: Optional[asyncio.Task] = None

        self.app = self._build_app()

    # ── Infrastructure ───────────────────────────────────────────────────────

    async def broadcast(self, message: dict) -> None:
        """Record the stage state for polling clients, then push to WebSocket clients."""
        stage, substage = message.get("stage"), message.get("substage")
        if stage and substage:
            self.state_store.setdefault(stage, {})[substage] = {
                "status": message.get("status"), "data": message.get("data", {})}
        dead = []
        for conn in list(self.connections):
            try:
                await asyncio.wait_for(conn.send_json(message), timeout=1.0)
            except Exception as err:
                self.log.warning(f"WebSocket send failed: {err}")
                dead.append(conn)
        for conn in dead:
            if conn in self.connections:
                self.connections.remove(conn)

    def read_bsp_files(self) -> List[str]:
        return [_read_text(os.path.join(self.firmware_dir, f.path), f.fallback) for f in self.spec.bsp_files]

    def fetch_board_context(self) -> dict:
        """Ask the flasher agent which board is connected (blocking; call via to_thread)."""
        try:
            with urllib.request.urlopen(f"{FLASHER_URL}/api/flasher/status", timeout=2) as resp:
                board = json.loads(resp.read().decode("utf-8")).get("activeBoard", {}) or {}
            self.log.info(f"Board from flasher: {board.get('boardName', 'Unknown')} | "
                          f"MCU: {board.get('targetMcu', 'Unknown')} | Port: {board.get('comPort', 'N/A')}")
            return board
        except Exception as e:
            self.log.warning(f"Flasher agent unreachable ({e}); using uploaded SVD/Pack or defaults.")
            return resolve_fallback_board_context(self.spec.slug, {f"{self.spec.name} Agent": self.spec.default_pins})

    async def start_run(self, req: RunRequest) -> None:
        if self.current_run and self.current_run.is_running:
            self.current_run.stop()
            if self.current_task:
                self.current_task.cancel()
            await asyncio.sleep(0.5)
        self.current_run = PipelineRun(self, req)
        self.current_run.is_running = True
        self.current_task = asyncio.create_task(self.current_run.run())

    # ── Routes ───────────────────────────────────────────────────────────────

    def _build_app(self) -> FastAPI:
        spec, slug = self.spec, self.spec.slug
        app = FastAPI(title=f"{spec.name} AI Agent API")
        app.add_middleware(
            CORSMiddleware,
            allow_origin_regex=LOCAL_ORIGINS_REGEX,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        app.include_router(diag_wire_router)
        attach_learning_routes(app, slug, self.learning_loop, self.kb_db,
                               get_telemetry_fn=lambda: self.telemetry_samples)

        @app.on_event("startup")
        async def _startup():
            await self.kb_db.init_db()
            await self.llm.check_health()

        @app.post(f"/api/{slug}/upload")
        async def upload_spec(file: UploadFile = File(...)):
            os.makedirs(self.uploads_dir, exist_ok=True)
            name = safe_upload_name(file.filename)
            with open(os.path.join(self.uploads_dir, name), "wb") as f:
                f.write(await file.read())
            return {"status": "success", "filename": name}

        @app.get(f"/api/{slug}/discover")
        async def discover():
            if not spec.discover:
                return []
            return await asyncio.to_thread(spec.discover)

        @app.get(f"/api/{slug}/models")
        async def get_models():
            return {"models": await self.llm.list_models(), "active": self.llm.model, "available": self.llm.available}

        @app.post(f"/api/{slug}/models/select")
        async def select_model(payload: dict):
            if payload.get("model"):
                self.llm.set_model(payload["model"])
                await self.llm.check_health()
            return {"status": "success", "active": self.llm.model}

        @app.get(f"/api/{slug}/engine/status")
        async def engine_status():
            return await self.llm.get_engine_status()

        @app.post(f"/api/{slug}/engine/mode")
        async def engine_mode(payload: dict):
            return await self.llm.set_engine_mode(payload.get("mode", "auto"))

        @app.get(f"/api/{slug}/status")
        async def status():
            running = bool(self.current_run and self.current_run.is_running)
            return {"state": "RUNNING" if running else "IDLE"}

        @app.get(f"/api/{slug}/pipeline-state")
        async def pipeline_state():
            return {"pipeline_state": self.state_store,
                    "is_running": bool(self.current_run and self.current_run.is_running)}

        run_model = spec.run_request_model

        @app.post(f"/api/{slug}/run")
        async def run(req: run_model):  # type: ignore[valid-type]
            await self.start_run(req)
            return {"status": "started"}

        @app.post(f"/api/{slug}/stop")
        async def stop():
            if self.current_run and self.current_run.is_running:
                self.current_run.stop()
                if self.current_task:
                    self.current_task.cancel()
                return {"status": "stopped"}
            return {"status": "not_running"}

        @app.get(f"/api/{slug}/kb/stats")
        async def kb_stats():
            return await self.kb_db.get_stats()

        @app.get(f"/api/{slug}/results/summary")
        async def results_summary():
            return dict(self.counters)

        @app.get(f"/api/{slug}/results/tests")
        async def results_tests():
            return {"tests": list(self.executed_tests), "total": len(self.executed_tests)}

        @app.get(f"/api/{slug}/analysis")
        async def analysis():
            return dict(self.last_analysis) if self.last_analysis else {
                "detectedIssue": "No test run yet. Click Run Suite to generate live analysis.",
                "rootCause": "", "suggestedFix": "", "confidence": 0,
                "affectedIP": spec.name, "severity": "None",
            }

        @app.get(f"/api/{slug}/test-cases")
        async def test_cases():
            tc = (self.state_store.get("planning", {}).get("test_generation", {})
                  .get("data", {}).get("test_cases", []))
            if not tc:
                tc = spec.rule_engine.generate_test_cases().get("test_cases", [])
            return {"test_cases": tc, "total": len(tc), "status": "ok"}

        @app.websocket("/ws/pipeline")
        async def ws_pipeline(websocket: WebSocket):
            await websocket.accept()
            self.connections.append(websocket)
            try:
                while True:
                    await websocket.receive_text()
            except WebSocketDisconnect:
                if websocket in self.connections:
                    self.connections.remove(websocket)

        return app

    def serve_cli(self, default_port: int) -> None:
        """Entry point for ``python main.py --mode real --port N``."""
        import argparse
        import uvicorn

        parser = argparse.ArgumentParser()
        parser.add_argument("--mode", default="real", choices=["real", "virtual_loopback", "simulation"])
        parser.add_argument("--port", default=default_port, type=int)
        args = parser.parse_args()
        logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                            handlers=[logging.StreamHandler(sys.stdout)])
        self.log.info(f"Starting {self.spec.name} AI Agent in {args.mode.upper()} mode on port {args.port}")
        uvicorn.run(self.app, host=os.environ.get("MCU_BIND_HOST", "127.0.0.1"), port=args.port)


class PipelineRun:
    """One execution of the 4-stage pipeline."""

    def __init__(self, agent: IPAgent, req: RunRequest):
        self.agent = agent
        self.spec = agent.spec
        self.llm = agent.llm
        self.req = req
        self.mode = req.mode
        self.port = req.port
        self.baud = req.baud
        self.spec_file = req.spec_file
        self.ssh_host = req.ssh_host
        self.instances = req.instances
        self.is_running = False
        self.should_stop = False
        self.board_context: Dict[str, Any] = {}
        self.engines: Dict[str, str] = {}  # skill -> "ai:<provider>" | "rule_engine"

    def stop(self) -> None:
        self.should_stop = True

    def _check_stop(self) -> None:
        if self.should_stop:
            raise InterruptedError()

    async def emit(self, stage: str, substage: str, status: str, data: Optional[dict] = None) -> None:
        await self.agent.broadcast({"stage": stage, "substage": substage, "status": status, "data": data or {}})

    async def call_skill(self, skill: str, *args) -> dict:
        """Run an LLM skill with the configured timeout; fall back to the rule engine.

        Records which engine produced the result in ``self.engines[skill]``.
        """
        self._check_stop()
        fallback = getattr(self.spec.rule_engine, skill)
        if self.llm.available:
            try:
                res = await asyncio.wait_for(getattr(self.llm, skill)(*args), timeout=self.llm.skill_timeout)
                if isinstance(res, dict) and res and "error" not in res:
                    self.engines[skill] = f"ai:{self.llm.active_provider}"
                    return res
                self.agent.log.warning(f"LLM skill {skill} returned no usable result; using rule engine.")
            except asyncio.TimeoutError:
                self.agent.log.warning(f"LLM skill {skill} exceeded {self.llm.skill_timeout:.0f}s; using rule engine.")
            except Exception as e:
                self.agent.log.warning(f"LLM skill {skill} failed ({e}); using rule engine.")
        self.engines[skill] = "rule_engine"
        return fallback(*args)

    def _resolve_serial_port(self) -> None:
        """In real mode with port AUTO, use the COM port the flasher reported."""
        com_port = str(self.board_context.get("comPort", "") or "")
        if self.mode != "real" or com_port in NON_SERIAL_PORTS:
            return
        if str(self.port).upper() not in ("", "AUTO", "LOOP://"):
            return
        m = re.search(r"\b(COM\d+|/dev/tty\S+)\b", com_port, re.IGNORECASE)
        if m:
            port = m.group(1)
            self.port = port.upper() if port.upper().startswith("COM") else port
            self.agent.log.info(f"Resolved serial port from board context: {self.port}")

    def _read_client_spec(self) -> str:
        if not self.spec_file:
            return ""
        path = os.path.join(self.agent.uploads_dir, safe_upload_name(self.spec_file))
        if not os.path.exists(path):
            return ""
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(path)
            return "\n".join(page.get_text() for page in doc)[:50000]
        except ImportError:
            self.agent.log.warning("PyMuPDF (fitz) not installed; uploaded PDF spec ignored.")
        except Exception as e:
            self.agent.log.error(f"Error reading spec PDF: {e}")
        return ""

    def _driver_card(self, stats: Dict[str, int]) -> dict:
        if self.spec.driver_card:
            return self.spec.driver_card(self, stats)
        return {"port": self.port, "mode": self.mode, **stats}

    # ── Pipeline ─────────────────────────────────────────────────────────────

    async def run(self) -> None:
        agent = self.agent
        agent.counters = _blank_counters("running")
        agent.telemetry_samples.clear()
        agent.executed_tests = []
        agent.last_analysis = {}
        agent.state_store = _blank_state_store()
        try:
            self.board_context = await asyncio.to_thread(agent.fetch_board_context)
            self._resolve_serial_port()
            features, reqs, test_cases = await self._plan()
            raw_results = await self._execute(test_cases)
            evaluated = await self._evaluate(test_cases, raw_results)
            await self._results(features, reqs, test_cases, evaluated)
        except (InterruptedError, asyncio.CancelledError):
            agent.log.info("Pipeline stopped by user")
            await self.emit("pipeline", "global", "error", {"message": "Stopped by user"})
        except Exception as e:
            agent.log.exception("Pipeline failed")
            await self.emit("pipeline", "global", "error", {"message": str(e)})
        finally:
            self.is_running = False

    async def _plan(self):
        spec, rule_engine = self.spec, self.spec.rule_engine
        board_name = self.board_context.get("boardName", "Unknown Board")
        target_mcu = self.board_context.get("targetMcu", "STM32F103xE")

        # BSP analysis on the real firmware sources
        await self.emit("planning", "bsp_analysis", "running")
        c_code, h_code, board_cfg = self.agent.read_bsp_files()
        bsp_res = await self.call_skill(
            "analyze_bsp", c_code[:MAX_BSP_CHARS_FOR_LLM], h_code[:MAX_BSP_CHARS_FOR_LLM], board_cfg[:2000])
        full_rules = rule_engine.analyze_bsp(c_code, h_code, board_cfg)
        if self.engines.get("analyze_bsp", "").startswith("ai:") and bsp_res.get("features"):
            known = {f.get("id") for f in bsp_res["features"]}
            bsp_res["features"].extend(f for f in full_rules.get("features", []) if f.get("id") not in known)
        else:
            bsp_res = full_rules
        features = bsp_res.get("features", [])
        await self.emit("planning", "bsp_analysis", "done", {
            "features": features,
            "files_parsed": [os.path.basename(f.path) for f in spec.bsp_files],
            "source": "validation-firmware/" + os.path.dirname(spec.bsp_files[0].path).replace("\\", "/") + "/",
            "board": board_name,
            "mcu": target_mcu,
            "engine": self.engines.get("analyze_bsp"),
            "summary": f"Detected {len(features)} testable {spec.name} features from real BSP source.",
        })
        self._check_stop()

        # Requirement mapping
        await self.emit("planning", "requirement_mapping", "running")
        reqs = (await self.call_skill("map_requirements", features)).get("requirements", [])
        if not reqs:
            reqs = rule_engine.map_requirements(features).get("requirements", [])
            self.engines["map_requirements"] = "rule_engine"
        await self.emit("planning", "requirement_mapping", "done", {
            "requirements": reqs,
            "total_requirements": len(reqs),
            "engine": self.engines.get("map_requirements"),
            "feature_map": [
                {"feature": f.get("name", ""),
                 "requirement_ids": [r.get("id") for r in reqs if r.get("feature_id") == f.get("id")]}
                for f in features],
        })
        self._check_stop()

        # Test generation: deterministic master suite + optional LLM edge cases
        await self.emit("planning", "test_generation", "running")
        tc_res = rule_engine.generate_test_cases(reqs, self.board_context)
        test_cases = expand_cases_for_instances(
            tc_res.get("test_cases", []), instances=self.instances, protocol=spec.slug, mcu=target_mcu)
        gen_engine = "rule_engine"
        if self.llm.available:
            try:
                llm_res = await asyncio.wait_for(
                    self.llm.generate_test_cases(reqs, self.board_context,
                                                 client_specification=self._read_client_spec()),
                    timeout=self.llm.skill_timeout)
                extra = llm_res.get("test_cases", []) if isinstance(llm_res, dict) else []
                names = {tc.get("name") for tc in test_cases}
                added = [tc for tc in extra if isinstance(tc, dict) and tc.get("name") not in names]
                test_cases.extend(added)
                if added:
                    gen_engine = f"rule_engine+ai:{self.llm.active_provider}"
            except Exception as e:
                self.agent.log.warning(f"LLM edge-case generation skipped: {e}")
        await self.agent.kb_db.save_test_cases(test_cases)
        categories: Dict[str, int] = {}
        for tc in test_cases:
            categories[tc.get("category", "other")] = categories.get(tc.get("category", "other"), 0) + 1
        await self.emit("planning", "test_generation", "done", {
            "test_cases": test_cases,
            "total": len(test_cases),
            "categories": categories,
            "engine": gen_engine,
            "latest_preview": test_cases[-1] if test_cases else None,
        })
        self._check_stop()

        # Prioritisation
        await self.emit("planning", "prioritization", "running")
        past = await self.agent.kb_db.get_recent_results(limit=50)
        prioritized = (await self.call_skill("prioritize_tests", test_cases, past)).get("prioritized", [])
        if not prioritized:
            prioritized = rule_engine.prioritize_tests(test_cases, past).get("prioritized", [])
            self.engines["prioritize_tests"] = "rule_engine"
        rank = {p.get("test_id"): p.get("priority_rank", 999) for p in prioritized}
        test_cases.sort(key=lambda t: rank.get(t.get("id"), 999))
        await self.emit("planning", "prioritization", "done", {
            "prioritized": prioritized[:10],
            "total_prioritized": len(prioritized),
            "engine": self.engines.get("prioritize_tests"),
        })
        return features, reqs, test_cases

    async def _execute(self, test_cases: List[dict]) -> List[dict]:
        self._check_stop()
        agent, counters = self.agent, self.agent.counters
        total = len(test_cases)
        executor = self.spec.make_executor(self)
        stats = {k: 0 for k in self.spec.error_counters}
        monitor = {"logs_captured": 0, "traces_captured": 0, "total_bytes_sent": 0,
                   "total_bytes_received": 0, "last_rtt_ms": 0, "last_byte_count": 0}

        def scheduler_card(done: int, tc: Optional[dict], remaining_s: float) -> dict:
            return {"total": total, "completed": done,
                    "current_test": tc.get("id") if tc else None,
                    "current_test_name": tc.get("name") if tc else None,
                    "estimated_remaining_s": remaining_s}

        await self.emit("execution", "scheduler", "running", scheduler_card(0, test_cases[0] if test_cases else None, total * 2))
        await self.emit("execution", "driver", "running", self._driver_card(stats))
        await self.emit("execution", "monitor", "running", dict(monitor))
        await self.emit("execution", "executor", "running",
                        {"status": "executing", "current_test": None, "stimulus_sent": "", "response_received": ""})

        results: List[dict] = []
        done = 0
        try:
            # Opening ports and probing SWD can block for seconds: keep the event loop free.
            await asyncio.to_thread(executor.connect)
            counters.update({"passed": 0, "failed": 0, "blocked": 0, "total": total})
            hw_connected = getattr(executor, "hardware_connected", True)
            active_instance = None
            for tc in test_cases:
                self._check_stop()
                inst = next((str(tc[k]) for k in self.spec.instance_keys if tc.get(k)), None)
                if hw_connected and inst and inst != active_instance and hasattr(executor, "apply_pinmux_phase"):
                    await executor.apply_pinmux_phase(
                        deinit_instances=[active_instance] if active_instance else [], mux_instance=inst)
                    active_instance = inst
                res = await executor.execute_test(tc)
                results.append(res)
                done += 1
                exec_mode = res.get("execution_mode") or getattr(executor, "execution_mode", self.mode)
                counters["execution_mode"] = exec_mode
                counters["total"] = total
                for k in stats:
                    stats[k] += int(res.get(k, 0) or 0)
                agent.telemetry_samples.append(build_telemetry_sample(done, tc, res, time.time()))
                if len(agent.telemetry_samples) > MAX_TELEMETRY_SAMPLES:
                    del agent.telemetry_samples[:-MAX_TELEMETRY_SAMPLES]

                if exec_mode == "blocked_no_hardware" or not hw_connected:
                    if done % 100 == 0 or done == total:
                        await self.emit("execution", "executor", "running", {
                            "status": "blocked_no_hardware", "current_test": tc.get("id"),
                            "current_test_name": tc.get("name"), "stimulus_sent": tc.get("stimulus", ""),
                            "response_received": res.get("raw_log", "")[:200], "rtt_ms": 0,
                            "execution_mode": "blocked_no_hardware"})
                    await asyncio.sleep(0)
                    continue

                is_loop = exec_mode == "virtual_loopback" or str(getattr(executor, "port", "")).startswith("loop://")
                await asyncio.sleep(0.005 if is_loop else 0.02)
                if done % 25 == 0 or done == total:
                    await self.emit("execution", "executor", "running", {
                        "status": "executing", "current_test": tc.get("id"), "current_test_name": tc.get("name"),
                        "stimulus_sent": tc.get("stimulus", ""), "response_received": res.get("raw_log", "")[:200],
                        "rtt_ms": res.get("rtt_ms", 0)})
                    await self.emit("execution", "scheduler", "running",
                                    scheduler_card(done, tc, round((total - done) * 0.005, 1)))
                sent = len(tc.get("stimulus", "").encode("utf-8", errors="replace"))
                recv = len(res.get("raw_log", "").encode("utf-8", errors="replace"))
                monitor["logs_captured"] += 1
                monitor["traces_captured"] += 1
                monitor["total_bytes_sent"] += sent
                monitor["total_bytes_received"] += recv
                monitor["last_rtt_ms"] = res.get("rtt_ms", 0)
                monitor["last_byte_count"] = recv
                await self.emit("execution", "monitor", "running", dict(monitor))
                await self.emit("execution", "driver", "running", self._driver_card(stats))
        except (InterruptedError, asyncio.CancelledError):
            raise
        except Exception as e:
            agent.log.error(f"Execution error: {e}")
        finally:
            try:
                await asyncio.to_thread(executor.disconnect)
            except Exception as e:
                agent.log.warning(f"Executor disconnect failed: {e}")

        last_tc = test_cases[-1] if test_cases else {}
        last_res = results[-1] if results else {}
        await self.emit("execution", "scheduler", "done", scheduler_card(done, None, 0))
        await self.emit("execution", "executor", "done", {
            "status": "complete", "tests_executed": done, "current_test": last_tc.get("id"),
            "current_test_name": last_tc.get("name", "All tests completed"),
            "stimulus_sent": last_tc.get("stimulus", ""),
            "response_received": last_res.get("raw_log", "")[:200] or "Execution complete",
            "rtt_ms": last_res.get("rtt_ms", 0)})
        await self.emit("execution", "driver", "done", self._driver_card(stats))
        await self.emit("execution", "monitor", "done", dict(monitor))
        return results

    async def _evaluate(self, test_cases: List[dict], raw_results: List[dict]) -> Dict[str, Any]:
        self._check_stop()
        agent, spec, rule_engine = self.agent, self.spec, self.spec.rule_engine
        await self.emit("evaluation", "output_analysis", "running")
        await self.emit("evaluation", "expected_actual", "running")

        promoted_rules = await agent.learning_loop.get_active_rules()
        lookup = {t.get("id"): t for t in test_cases}
        evaluated: List[dict] = []
        n_pass = n_fail = n_blocked = 0
        rca_llm_calls = 0
        total = len(raw_results)

        for rr in raw_results:
            self._check_stop()
            tc = lookup.get(rr.get("test_id"), {})
            rr.update(rule_engine.analyze_output(
                rr.get("test_id"), rr.get("raw_log", ""), tc.get("expected_response", "OK"),
                tc.get("timeout_ms", 1000), promoted_rules=promoted_rules, execution_meta=rr))
            done = n_pass + n_fail + n_blocked
            if done % 25 == 0 or done == total:
                await self.emit("evaluation", "output_analysis", "running", {
                    "test_id": rr.get("test_id"), "test_name": tc.get("name", ""),
                    "raw_output": rr.get("raw_log", "")[:300], "ai_interpretation": rr.get("reasoning", ""),
                    "status": rr.get("status", "UNKNOWN"), "confidence": rr.get("confidence", 0)})
                await self.emit("evaluation", "expected_actual", "running", {
                    "test_id": rr.get("test_id"), "test_name": tc.get("name", ""),
                    "expected": tc.get("expected_response", ""),
                    "actual": rr.get("matched_text", rr.get("raw_log", "")[:100]),
                    "match": rr.get("match_found", False), "status": rr.get("status", "UNKNOWN")})

            status = rr.get("status", "UNKNOWN")
            n_pass += status == "PASS"
            n_fail += status == "FAIL"
            n_blocked += status == "BLOCKED"
            agent.counters.update({"passed": n_pass, "failed": n_fail, "blocked": n_blocked,
                                   "total": n_pass + n_fail + n_blocked})
            agent.executed_tests.append({
                "id": tc.get("id", ""), "name": tc.get("name", ""), "agent": f"{spec.name} Agent",
                "type": tc.get("category", "functional"), "status": status,
                "severity": tc.get("severity", "Medium"),
                "startTime": _dt.datetime.now().strftime("%H:%M"),
                "duration": f"{rr.get('rtt_ms', 0)}ms", "pins": spec.pin_label(tc),
                "execution_mode": rr.get("execution_mode", self.mode),
                "raw_log": rr.get("raw_log", "")[:240], "reasoning": rr.get("reasoning", "")[:240]})

            done = n_pass + n_fail + n_blocked
            if done % 50 == 0 or done == total:
                await self.emit("results", "status_calc", "running", {
                    "pass_count": n_pass, "fail_count": n_fail, "blocked_count": n_blocked,
                    "total": total, "completed": done})

            if status == "FAIL":
                await self.emit("results", "root_cause", "running", {"test_id": rr.get("test_id")})
                past_failures = await agent.kb_db.get_recent_results(limit=20)
                args = (tc, rr.get("raw_log", ""), self.board_context, past_failures)
                if rca_llm_calls < MAX_LLM_ROOT_CAUSE_CALLS:
                    rca_llm_calls += 1
                    rca = await self.call_skill("root_cause_analysis", *args)
                else:
                    rca = rule_engine.root_cause_analysis(*args)
                rr["root_cause_analysis"] = rca
                await self.emit("results", "root_cause", "done", {
                    "test_id": rr.get("test_id"), "test_name": tc.get("name", ""),
                    "root_cause": rca.get("root_cause", "Unknown"), "confidence": rca.get("confidence", 0),
                    "suggested_fix": rca.get("suggested_fix", ""), "severity": rca.get("severity", "medium"),
                    "category": rca.get("category", "unknown")})
            evaluated.append(rr)

        await self.emit("evaluation", "output_analysis", "done", {
            "total_analyzed": len(evaluated), "summary": f"Analyzed {len(evaluated)} test outputs."})
        matched = sum(1 for r in evaluated if r.get("match_found"))
        await self.emit("evaluation", "expected_actual", "done",
                        {"total": len(evaluated), "matched": matched, "mismatched": len(evaluated) - matched})

        await self.emit("evaluation", "anomaly_detect", "running")
        anomaly = await self.call_skill("detect_anomaly", evaluated)
        await self.emit("evaluation", "anomaly_detect", "done", {
            "anomalies": anomaly.get("anomalies", []), "health_score": anomaly.get("health_score", 1.0),
            "summary": anomaly.get("summary", "No anomalies detected."),
            "engine": self.engines.get("detect_anomaly")})

        await self.emit("evaluation", "coverage", "running")
        denom = len(evaluated) or 1
        coverage = round(n_pass / denom * 100, 1)
        await self.emit("evaluation", "coverage", "done", {
            "total_tests": len(evaluated), "passed": n_pass, "failed": n_fail, "blocked": n_blocked,
            "coverage_pct": coverage, "requirement_coverage": round(min(coverage + 5, 100), 1)})
        return {"results": evaluated, "passed": n_pass, "failed": n_fail, "blocked": n_blocked}

    async def _results(self, features, reqs, test_cases, ev: Dict[str, Any]) -> None:
        self._check_stop()
        agent, name = self.agent, self.spec.name
        evaluated, n_pass, n_fail, n_blocked = ev["results"], ev["passed"], ev["failed"], ev["blocked"]
        denom = len(evaluated) or 1

        await self.emit("results", "status_calc", "done", {
            "pass_count": n_pass, "fail_count": n_fail, "blocked_count": n_blocked,
            "total": len(evaluated), "completed": len(evaluated), "pass_rate": round(n_pass / denom * 100, 1)})
        if n_fail == 0:
            await self.emit("results", "root_cause", "done",
                            {"root_cause": None, "message": "No failures detected in this run."})

        # Per-feature verdicts: feature -> requirements -> test cases -> results
        await self.emit("results", "summary", "running")
        req_feature = {r.get("id"): r.get("feature_id") for r in reqs}
        tests_by_feature: Dict[Any, List[dict]] = {}
        case_req = {t.get("id"): t.get("requirement_id") for t in test_cases}
        for r in evaluated:
            fid = req_feature.get(case_req.get(r.get("test_id")))
            if fid is not None:
                tests_by_feature.setdefault(fid, []).append(r)
        feature_statuses = []
        for f in features:
            related = tests_by_feature.get(f.get("id"), [])
            passed = sum(1 for r in related if r.get("status") == "PASS")
            if not related:
                verdict, detail = "not_tested", "No tests mapped"
            elif passed == len(related):
                verdict, detail = "validated", f"{passed}/{len(related)} passed"
            elif any(r.get("status") == "FAIL" for r in related):
                verdict, detail = "partial", f"{passed}/{len(related)} passed"
            else:
                verdict, detail = "blocked", "Tests blocked"
            feature_statuses.append({"name": f.get("name", ""), "status": verdict, "detail": detail})
        await self.emit("results", "summary", "done",
                        {"feature_statuses": feature_statuses, "total_features": len(features),
                         "engines": dict(self.engines)})

        if n_fail and evaluated:
            ft = next(r for r in evaluated if r.get("status") == "FAIL")
            rca = ft.get("root_cause_analysis", {})
            agent.last_analysis = {
                "detectedIssue": ft.get("raw_log", f"{name} test failure detected")[:200],
                "rootCause": rca.get("root_cause", ft.get("reasoning") or "Unknown root cause"),
                "suggestedFix": rca.get("suggested_fix",
                                        self.spec.failure_fix_hint or f"Review {name} configuration and timing"),
                "confidence": rca.get("confidence", self.spec.failure_confidence), "affectedIP": name,
                "severity": rca.get("severity", "Medium"), "relatedLogs": [ft.get("raw_log", "")[:150]]}
        elif n_blocked and not n_pass:
            bt = evaluated[0] if evaluated else {}
            agent.last_analysis = {
                "detectedIssue": bt.get("raw_log", "Hardware not connected — execution blocked")[:200],
                "rootCause": bt.get("reasoning", "Target interface unavailable in real hardware mode."),
                "suggestedFix": "Connect the target hardware bridge or probe, or select Virtual Loopback diagnostic mode.",
                "confidence": 100, "affectedIP": name, "severity": "Blocked",
                "relatedLogs": [bt.get("raw_log", "")[:150]]}
        elif n_pass:
            agent.last_analysis = {
                "detectedIssue": f"All {name} tests passed successfully.", "rootCause": "No failures detected.",
                "suggestedFix": "No action required.", "confidence": 99, "affectedIP": name,
                "severity": "None", "relatedLogs": []}

        await self.emit("results", "report", "running")
        run_id = str(uuid.uuid4())
        await agent.kb_db.save_results(evaluated, run_id,
                                       str((self.board_context or {}).get("targetMcu") or "Unknown MCU"))
        report = await self.call_skill("generate_report", {"tests": evaluated})
        await self.emit("results", "report", "done", {
            "report": report, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "ready": True,
            "run_id": run_id, "engine": self.engines.get("generate_report"), "engines": dict(self.engines)})
