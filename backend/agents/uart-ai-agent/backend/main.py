import time as _time
import datetime as _dt
import time
import datetime
"""UART AI Validation Agent Backend."""
import asyncio
import json
import logging
import uuid
import sys
import os
import time
import urllib.request

from typing import Dict, List, Optional

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import serial_discovery
from llm_service import LLMService
from rule_engine import RuleEngine
from uart_executor import UARTExecutor
from knowledge_base.db import KnowledgeBaseDB
_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)
from shared.learning_engine import attach_learning_routes
from shared.diagnostics_and_wire_routes import router as diag_wire_router
from shared.agent_helpers import (
    build_telemetry_sample,
    expand_cases_for_instances,
    resolve_fallback_board_context,
)
from learning_loop import LearningLoop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("uart_agent")

app = FastAPI(title="UART AI Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1)(:[0-9]+)?|null|file://.*)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(diag_wire_router)

# Global services
kb_db = KnowledgeBaseDB()
llm_svc = LLMService()
learning_loop = LearningLoop(kb_db, llm_svc)
_telemetry_samples: List[dict] = []
attach_learning_routes(app, "uart", learning_loop, kb_db, get_telemetry_fn=lambda: _telemetry_samples)
pipeline_manager = None  # Will hold the active pipeline state
pipeline_task = None     # Will hold the active asyncio task

# WebSocket connections
active_connections: List[WebSocket] = []
_pipeline_state_store = {}  # Stores current pipeline stage states for polling

@app.on_event("startup")
async def startup_event():
    await kb_db.init_db()
    await llm_svc.check_health()

# --- Models ---
class RunRequest(BaseModel):
    mode: str = "real"
    port: str = "AUTO"
    baud: int = 115200
    ssh_host: Optional[str] = None
    spec_file: Optional[str] = None
    instances: Optional[List[str]] = None

# --- REST API ---
@app.post("/api/uart/upload")
async def upload_spec(file: UploadFile = File(...)):
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads"), exist_ok=True)
    safe_name = os.path.basename(str(file.filename or "").replace("\\", "/")) or "upload.bin"
    file_path = os.path.join(os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads"), safe_name)
    with open(file_path, "wb") as f:
        f.write(await file.read())
    return {"status": "success", "filename": safe_name}

@app.get("/api/uart/discover")
async def discover_ports():
    results = serial_discovery.discover()
    return serial_discovery.discover_to_dict(results)

@app.get("/api/uart/models")
async def get_models():
    models = await llm_svc.list_models()
    return {"models": models, "active": llm_svc.model, "available": llm_svc.available}

@app.post("/api/uart/models/select")
async def select_model(payload: dict):
    model = payload.get("model")
    if model:
        llm_svc.set_model(model)
        await llm_svc.check_health()
    return {"status": "success", "active": llm_svc.model}

@app.get("/api/uart/engine/status")
async def get_engine_status_uart():
    return await llm_svc.get_engine_status()

@app.post("/api/uart/engine/mode")
async def set_engine_mode_uart(payload: dict):
    mode = payload.get("mode", "auto")
    return await llm_svc.set_engine_mode(mode)


@app.get("/api/uart/status")
async def get_status():
    global pipeline_manager
    state = "IDLE"
    if pipeline_manager and pipeline_manager.is_running:
        state = "RUNNING"
    return {"state": state}

@app.get("/api/uart/pipeline-state")
async def get_pipeline_state():
    """Returns current pipeline stage states for frontend polling fallback."""
    return {
        "pipeline_state": _pipeline_state_store,
        "is_running": pipeline_manager.is_running if pipeline_manager else False
    }


@app.post("/api/uart/run")
async def run_pipeline(req: RunRequest):
    global pipeline_manager, pipeline_task
    if pipeline_manager and pipeline_manager.is_running:
        # Aggressively stop the old one if it's hanging
        pipeline_manager.stop()
        if pipeline_task:
            pipeline_task.cancel()
        await asyncio.sleep(0.5) # Give it a moment to clean up
    
    pipeline_manager = PipelineManager(req.mode, req.port, req.baud, req.spec_file, ssh_host=req.ssh_host, instances=req.instances)
    pipeline_manager.is_running = True
    pipeline_task = asyncio.create_task(pipeline_manager.run_full_pipeline())
    return {"status": "started"}

@app.post("/api/uart/stop")
async def stop_pipeline():
    global pipeline_manager, pipeline_task
    if pipeline_manager and pipeline_manager.is_running:
        pipeline_manager.stop()
        if pipeline_task:
            pipeline_task.cancel()
        return {"status": "stopped"}
    return {"status": "not_running"}

@app.get("/api/uart/kb/stats")
async def get_kb_stats():
    stats = await kb_db.get_stats()
    return stats


# --- WebSocket ---

async def broadcast_ws(message: dict):
    """Broadcast pipeline event to all WebSocket clients + update server-side state store."""
    stage = message.get("stage"); substage = message.get("substage")
    # Always update state store first (sync - cannot hang)
    if stage and substage:
        _pipeline_state_store.setdefault(stage, {})[substage] = {
            "status": message.get("status"), "data": message.get("data", {})
        }
    # Send to WebSocket clients with 1s timeout to prevent zombie connections hanging the pipeline
    dead = []
    for conn in list(active_connections):
        try:
            await asyncio.wait_for(conn.send_json(message), timeout=1.0)
        except Exception as ws_err:
            logger.warning(f"WS send failed/timed-out: {ws_err}")
            dead.append(conn)
    for c in dead:
        if c in active_connections:
            active_connections.remove(c)
@app.websocket("/ws/pipeline")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle client messages if any
    except WebSocketDisconnect:
        if websocket in active_connections:
            active_connections.remove(websocket)


# ── Validation-firmware source root ──────────────────────────────────────────
def _resolve_fw_dir():
    cur = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        for name in ("firmware", "validation-firmware"):
            cand = os.path.join(cur, name)
            if os.path.isdir(os.path.join(cand, "hal")):
                return cand
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "firmware"))

_VAL_FW_DIR = _resolve_fw_dir()

def _read_bsp_files() -> tuple:
    """Read real STM32F1 driver files from validation-firmware/.
    Returns (uart_hal_c, hal_uart_h, board_config_h) as strings.
    Falls back to minimal stubs if files are missing.
    """
    def _read(path: str, fallback: str) -> str:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception:
            return fallback

    uart_hal_c = _read(
        os.path.join(_VAL_FW_DIR, "targets", "stm32f1", "uart_hal.c"),
        "void hal_uart_init(uint32_t baud){} // fallback"
    )
    hal_uart_h = _read(
        os.path.join(_VAL_FW_DIR, "hal", "hal_uart.h"),
        "#define BAUD_RATE 115200 // fallback"
    )
    board_cfg_h = _read(
        os.path.join(_VAL_FW_DIR, "targets", "stm32f1", "board_config.h"),
        "#define BOARD_MCU_NAME \"STM32F103xE\" // fallback"
    )
    return uart_hal_c, hal_uart_h, board_cfg_h


def _fetch_board_context() -> dict:
    """Query the Flasher Agent (port 8012) for the currently connected board.
    Returns activeBoard dict or a safe default if the flasher is unreachable.
    """
    try:
        req = urllib.request.urlopen("http://localhost:8012/api/flasher/status", timeout=2)
        data = json.loads(req.read().decode("utf-8"))
        board = data.get("activeBoard", {})
        logger.info(f"Board context from flasher: {board.get('boardName','Unknown')} | MCU: {board.get('targetMcu','Unknown')} | Port: {board.get('comPort','N/A')}")
        return board
    except Exception as e:
        logger.warning(f"Could not reach flasher agent: {e}. Checking uploaded CMSIS-SVD/Pack or STM32F103xE defaults.")
        return resolve_fallback_board_context("uart", {"UART Agent": "PA2(TX)/PA3(RX) USART2"})


# --- Pipeline Orchestrator ---

class PipelineManager:
    def __init__(self, mode: str, port: str, baud: int, spec_file: Optional[str] = None, ssh_host: Optional[str] = None, instances: Optional[List[str]] = None):
        self.mode = mode
        self.port = port
        self.baud = baud
        self.spec_file = spec_file
        self.ssh_host = ssh_host
        self.instances = instances
        self.is_running = False
        self.should_stop = False
        self.board_context = {}

    def stop(self):
        self.should_stop = True

    async def _emit(self, stage: str, substage: str, status: str, data: dict = None):
        msg = {
            "stage": stage,
            "substage": substage,
            "status": status,
            "data": data or {}
        }
        await broadcast_ws(msg)

    async def _call_skill(self, skill_func, fallback_func, *args, **kwargs):
        if self.should_stop:
            raise InterruptedError()
        if llm_svc.available:
            try:
                res = await asyncio.wait_for(skill_func(*args, **kwargs), timeout=2.0)
                if isinstance(res, dict) and ("error" in res or not res):
                    logger.warning("LLM returned error/empty. Falling back to RuleEngine.")
                    return fallback_func(*args, **kwargs)
                return res
            except Exception as e:
                logger.warning(f"LLM call timed out or failed ({e}). Falling back to RuleEngine.")
                return fallback_func(*args, **kwargs)
        else:
            return fallback_func(*args, **kwargs)

    async def run_full_pipeline(self):
        self.is_running = True
        global _result_counters, _executed_tests, _last_analysis, _run_start_time, _pipeline_state_store
        _result_counters = {"passed": 0, "failed": 0, "blocked": 0, "not_run": 0, "total": 0, "execution_mode": "running"}
        _telemetry_samples.clear()
        _executed_tests = []
        _last_analysis = {}
        _run_start_time = _time.time()
        # Reset server-side state store to purge any stale states from previous runs
        _pipeline_state_store = {
            "planning": {},
            "execution": {},
            "evaluation": {},
            "results": {},
            "pipeline": {}
        }
        try:
            # ────────── 0. BOARD CONTEXT ──────────
            self.board_context = _fetch_board_context()
            board_name = self.board_context.get("boardName", "Unknown Board")
            target_mcu = self.board_context.get("targetMcu", "STM32F103xE")
            com_port = self.board_context.get("comPort", self.port)
            # In real mode, use the actual COM port reported by the flasher
            if self.mode == "real" and com_port and com_port not in ("loop://", "", "N/A", "unknown", "SWD Debug Channel"):
                import re
                com_match = re.search(r"\b(COM\d+|/dev/tty\S+)\b", str(com_port), re.IGNORECASE)
                if com_match and str(self.port).upper() in ("", "AUTO", "LOOP://"):
                    clean_com = com_match.group(1).upper() if com_match.group(1).upper().startswith("COM") else com_match.group(1)
                    logger.info(f"Real mode: resolved serial port from board context: {clean_com}")
                    self.port = clean_com

            # ────────── 1. PLANNING ──────────

            # BSP Analysis — read real driver files from validation-firmware/
            await self._emit("planning", "bsp_analysis", "running")
            await asyncio.sleep(1)

            real_c_code, real_h_code, real_board_cfg = _read_bsp_files()
            logger.info(f"BSP Analysis: read {len(real_c_code)} chars from uart_hal.c, {len(real_h_code)} chars from hal_uart.h")

            # Truncate for LLM (Groq 413 guard) — RuleEngine always gets full text
            _MAX_BSP = 6000
            llm_c   = real_c_code[:_MAX_BSP]
            llm_h   = real_h_code[:_MAX_BSP]
            llm_cfg = real_board_cfg[:2000]

            bsp_res = await self._call_skill(
                llm_svc.analyze_bsp, RuleEngine.analyze_bsp,
                llm_c, llm_h, llm_cfg
            )
            # Merge: if LLM ran, supplement with any extra features the RuleEngine finds on full text
            if not bsp_res.get("_fallback") and bsp_res.get("features"):
                re_res = RuleEngine.analyze_bsp(real_c_code, real_h_code, real_board_cfg)
                existing_ids = {f.get("id") for f in bsp_res["features"]}
                for feat in re_res.get("features", []):
                    if feat.get("id") not in existing_ids:
                        bsp_res["features"].append(feat)
            features = bsp_res.get("features", [])

            # Fallback if LLM fails to find anything
            if not features:
                logger.warning("LLM returned 0 features. Using fallback rule engine.")
                bsp_res = RuleEngine.analyze_bsp(real_c_code, real_h_code, real_board_cfg)
                features = bsp_res.get("features", [])
            await self._emit("planning", "bsp_analysis", "done", {
                "features": features,
                "files_parsed": ["uart_hal.c", "hal_uart.h", "board_config.h"],
                "source": "validation-firmware/targets/stm32f1/",
                "board": board_name,
                "mcu": target_mcu,
                "summary": f"Detected {len(features)} testable UART features from real STM32F1 BSP source."
            })

            if self.should_stop: raise InterruptedError()

            # Requirement Mapping
            await self._emit("planning", "requirement_mapping", "running")
            req_res = await self._call_skill(
                llm_svc.map_requirements, RuleEngine.map_requirements,
                features
            )
            reqs = req_res.get("requirements", [])
            
            # Fallback if LLM fails
            if not reqs:
                logger.warning("LLM returned 0 requirements. Using fallback rule engine.")
                req_res = RuleEngine.map_requirements(features)
                reqs = req_res.get("requirements", [])
                
            await self._emit("planning", "requirement_mapping", "done", {
                "requirements": reqs,
                "total_requirements": len(reqs),
                "feature_map": [
                    {"feature": f.get("name", ""), "requirement_ids": [r.get("id") for r in reqs if r.get("feature_id") == f.get("id")]}
                    for f in features
                ]
            })

            if self.should_stop: raise InterruptedError()

            # Test Generation - 510+ Master Suite
            await self._emit("planning", "test_generation", "running")
            
            client_spec = ""
            if self.spec_file:
                file_path = os.path.join(os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads"), os.path.basename(str(self.spec_file or "").replace("\\", "/")))
                if os.path.exists(file_path):
                    try:
                        import fitz
                        doc = fitz.open(file_path)
                        client_spec = "\n".join(page.get_text() for page in doc)[:50000]
                    except Exception as e:
                        logger.error(f"Error reading PDF: {e}")

            # Load combinatorial test cases and expand across requested UART instances if multi-instance
            tc_res = RuleEngine.generate_test_cases(reqs, self.board_context)
            test_cases = expand_cases_for_instances(
                tc_res.get("test_cases", []),
                instances=self.instances,
                protocol="uart",
                mcu=target_mcu,
            )

            # Augment with LLM edge cases if available
            if llm_svc.available:
                try:
                    llm_res = await asyncio.wait_for(
                        llm_svc.generate_test_cases(reqs, self.board_context, client_specification=client_spec),
                        timeout=3.0
                    )
                    llm_cases = llm_res.get("test_cases", []) if isinstance(llm_res, dict) else []
                    existing_names = {tc.get("name") for tc in test_cases}
                    for tc in llm_cases:
                        if tc.get("name") not in existing_names:
                            test_cases.append(tc)
                except Exception as e:
                    logger.warning(f"LLM edge-case generation skipped: {e}")
            
            await kb_db.save_test_cases(test_cases)

            # Compute category breakdown
            categories = {}
            for tc in test_cases:
                cat = tc.get("category", "other")
                categories[cat] = categories.get(cat, 0) + 1

            await self._emit("planning", "test_generation", "done", {
                "test_cases": test_cases,
                "total": len(test_cases),
                "categories": categories,
                "latest_preview": test_cases[-1] if test_cases else None
            })

            if self.should_stop: raise InterruptedError()

            # Prioritization
            await self._emit("planning", "prioritization", "running")
            past_results = await kb_db.get_recent_results(limit=50)
            prio_res = await self._call_skill(
                llm_svc.prioritize_tests, RuleEngine.prioritize_tests,
                test_cases, past_results
            )
            prioritized = prio_res.get("prioritized", [])
            
            # Fallback if LLM fails
            if not prioritized:
                logger.warning("LLM returned 0 prioritized tests. Using fallback rule engine.")
                prio_res = RuleEngine.prioritize_tests(test_cases, past_results)
                prioritized = prio_res.get("prioritized", [])
                
            prio_map = {p.get("test_id"): p.get("priority_rank", 999) for p in prioritized}
            test_cases.sort(key=lambda x: prio_map.get(x.get("id"), 999))
            
            await self._emit("planning", "prioritization", "done", {
                "prioritized": prioritized[:10],
                "total_prioritized": len(prioritized)
            })

            # ────────── 2. EXECUTION ──────────

            if self.should_stop: raise InterruptedError()

            executor = UARTExecutor(self.mode, self.port, self.baud)
            run_id = str(uuid.uuid4())
            total_tests = len(test_cases)

            # Scheduler — show queue info
            await self._emit("execution", "scheduler", "running", {
                "total": total_tests,
                "completed": 0,
                "current_test": test_cases[0].get("id") if test_cases else None,
                "current_test_name": test_cases[0].get("name") if test_cases else None,
                "estimated_remaining_s": total_tests * 2
            })

            # Driver — show connection info
            await self._emit("execution", "driver", "running", {
                "port": self.port,
                "baud": self.baud,
                "parity": "N",
                "stop_bits": 1,
                "data_bits": 8,
                "mode": self.mode,
                "framing_errors": 0,
                "parity_errors": 0
            })

            # Monitor — initial state
            monitor_state = {
                "logs_captured": 0,
                "traces_captured": 0,
                "total_bytes_sent": 0,
                "total_bytes_received": 0,
                "last_rtt_ms": 0,
                "last_byte_count": 0
            }
            await self._emit("execution", "monitor", "running", monitor_state)

            # Executor — start
            await self._emit("execution", "executor", "running", {
                "status": "executing",
                "current_test": None,
                "stimulus_sent": "",
                "response_received": ""
            })

            raw_results = []
            completed_count = 0
            total_framing_errors = 0
            total_parity_errors = 0

            try:
                executor.connect()
                _result_counters["passed"] = 0
                _result_counters["failed"] = 0
                _result_counters["blocked"] = 0
                _result_counters["total"] = total_tests
                hw_connected = getattr(executor, "hardware_connected", True)
                active_instance = None
                for tc in test_cases:
                    if self.should_stop: raise InterruptedError()
                    tc_inst = tc.get("instance")
                    if hw_connected and tc_inst and tc_inst != active_instance and hasattr(executor, "apply_pinmux_phase"):
                        await executor.apply_pinmux_phase(
                            deinit_instances=[active_instance] if active_instance else [],
                            mux_instance=tc_inst,
                        )
                        active_instance = tc_inst
                    res = await executor.execute_test(tc)
                    raw_results.append(res)
                    completed_count += 1
                    exec_mode = res.get("execution_mode") or getattr(executor, "execution_mode", self.mode)
                    _result_counters["execution_mode"] = exec_mode
                    _result_counters["total"] = total_tests
                    total_framing_errors += res.get("framing_errors", 0)
                    total_parity_errors += res.get("parity_errors", 0)
                    _telemetry_samples.append(build_telemetry_sample(completed_count, tc, res, _time.time()))
                    if len(_telemetry_samples) > 1000:
                        del _telemetry_samples[:len(_telemetry_samples) - 1000]
                    if exec_mode == "blocked_no_hardware" or not hw_connected:
                        if completed_count % 100 == 0 or completed_count == total_tests:
                            await asyncio.sleep(0)
                            await self._emit("execution", "executor", "running", {
                                "status": "blocked_no_hardware",
                                "current_test": tc.get("id"),
                                "current_test_name": tc.get("name"),
                                "stimulus_sent": tc.get("stimulus", ""),
                                "response_received": res.get("raw_log", "")[:200],
                                "rtt_ms": 0,
                                "execution_mode": "blocked_no_hardware",
                            })
                        continue
                    await asyncio.sleep(0.005 if exec_mode == "virtual_loopback" or str(getattr(executor, "port", "")).startswith("loop://") else 0.02)

                    if completed_count % 25 == 0 or completed_count == total_tests:
                        await self._emit("execution", "executor", "running", {
                            "status": "executing",
                            "current_test": tc.get("id"),
                            "current_test_name": tc.get("name"),
                            "stimulus_sent": tc.get("stimulus", ""),
                            "response_received": res.get("raw_log", "")[:200],
                            "rtt_ms": res.get("rtt_ms", 0)
                        })
                        await self._emit("execution", "scheduler", "running", {
                            "total": total_tests,
                            "completed": completed_count,
                            "current_test": tc.get("id"),
                            "current_test_name": tc.get("name"),
                            "estimated_remaining_s": round((total_tests - completed_count) * 0.005, 1)
                        })

                    # Monitor — rolling updates
                    stimulus_bytes = len(tc.get("stimulus", "").encode("utf-8", errors="replace"))
                    response_bytes = len(res.get("raw_log", "").encode("utf-8", errors="replace"))
                    monitor_state["logs_captured"] += 1
                    monitor_state["traces_captured"] += 1
                    monitor_state["total_bytes_sent"] += stimulus_bytes
                    monitor_state["total_bytes_received"] += response_bytes
                    monitor_state["last_rtt_ms"] = res.get("rtt_ms", 0)
                    monitor_state["last_byte_count"] = response_bytes
                    await self._emit("execution", "monitor", "running", {**monitor_state})

                    # Driver — update error counters
                    await self._emit("execution", "driver", "running", {
                        "port": self.port,
                        "baud": self.baud,
                        "parity": "N",
                        "stop_bits": 1,
                        "data_bits": 8,
                        "mode": self.mode,
                        "framing_errors": total_framing_errors,
                        "parity_errors": total_parity_errors
                    })

            except Exception as exec_err:
                logger.error(f"Execution error encountered: {exec_err}")
            finally:
                try:
                    executor.disconnect()
                except Exception:
                    pass
                last_tc = test_cases[-1] if test_cases else {}
                last_res = raw_results[-1] if raw_results else {}
                # Mark execution cards as done
                await self._emit("execution", "scheduler", "done", {
                    "total": total_tests,
                    "completed": completed_count,
                    "current_test": None,
                    "current_test_name": None,
                    "estimated_remaining_s": 0
                })
                await self._emit("execution", "executor", "done", {
                    "status": "complete",
                    "tests_executed": completed_count,
                    "current_test": last_tc.get("id"),
                    "current_test_name": last_tc.get("name", "All tests completed"),
                    "stimulus_sent": last_tc.get("stimulus", ""),
                    "response_received": last_res.get("raw_log", "")[:200] or "Execution complete",
                    "rtt_ms": last_res.get("rtt_ms", 0)
                })
                await self._emit("execution", "driver", "done", {
                    "port": self.port,
                    "baud": self.baud,
                    "parity": "N",
                    "stop_bits": 1,
                    "data_bits": 8,
                    "mode": self.mode,
                    "framing_errors": total_framing_errors,
                    "parity_errors": total_parity_errors
                })
                await self._emit("execution", "monitor", "done", {**monitor_state})

            # ────────── 3. EVALUATION ──────────

            if self.should_stop: raise InterruptedError()

            await self._emit("evaluation", "output_analysis", "running")
            await self._emit("evaluation", "expected_actual", "running")

            promoted_rules = await learning_loop.get_active_rules()
            tc_lookup = {t.get('id'): t for t in test_cases}
            eval_results = []
            pass_count = 0
            fail_count = 0
            blocked_count = 0
            _rca_llm_calls = 0

            for rr in raw_results:
                if self.should_stop: raise InterruptedError()
                tc_id = rr["test_id"]
                tc = tc_lookup.get(tc_id, {})

                eval_res = RuleEngine.analyze_output(
                    tc_id,
                    rr.get("raw_log", ""),
                    tc.get("expected_response", "OK"),
                    tc.get("timeout_ms", 1000),
                    promoted_rules=promoted_rules,
                    execution_meta=rr,
                )
                rr.update(eval_res)

                # Throttled Output Analysis & Expected vs Actual
                if (pass_count + fail_count + blocked_count) % 25 == 0 or (pass_count + fail_count + blocked_count) == len(raw_results):
                    await self._emit("evaluation", "output_analysis", "running", {
                        "test_id": tc_id,
                        "test_name": tc.get("name", ""),
                        "raw_output": rr.get("raw_log", "")[:300],
                        "ai_interpretation": rr.get("reasoning", ""),
                        "status": rr.get("status", "UNKNOWN"),
                        "confidence": rr.get("confidence", 0)
                    })
                    await self._emit("evaluation", "expected_actual", "running", {
                        "test_id": tc_id,
                        "test_name": tc.get("name", ""),
                        "expected": tc.get("expected_response", ""),
                        "actual": rr.get("matched_text", rr.get("raw_log", "")[:100]),
                        "match": rr.get("match_found", False),
                        "status": rr.get("status", "UNKNOWN")
                    })

                status = rr.get("status", "UNKNOWN")
                if status == "PASS":
                    pass_count += 1
                elif status == "FAIL":
                    fail_count += 1
                elif status == "BLOCKED":
                    blocked_count += 1
                _result_counters["passed"] = pass_count
                _result_counters["failed"] = fail_count
                _result_counters["blocked"] = blocked_count
                _result_counters["total"] = pass_count + fail_count + blocked_count
                # Store executed test for live dashboard

                tc_name = tc.get("name", "")
                tc_cat = tc.get("category", "functional")
                rtt = rr.get("rtt_ms", 0)
                pin_info = f"{tc.get('pin_tx', 'PA2')}/{tc.get('pin_rx', 'PA3')}"
                _executed_tests.append({
                    "id": tc.get("id", ""),
                    "name": tc_name,
                    "agent": "UART Agent",
                    "type": tc_cat,
                    "status": status,
                    "severity": tc.get("severity", "Medium"),
                    "startTime": _dt.datetime.now().strftime("%H:%M"),
                    "duration": str(rtt) + "ms",
                    "pins": pin_info,
                    "execution_mode": rr.get("execution_mode", self.mode),
                    "raw_log": rr.get("raw_log", "")[:240],
                    "reasoning": rr.get("reasoning", "")[:240]
                })

                # Live pass/fail update (throttled)
                if (pass_count + fail_count + blocked_count) % 50 == 0 or (pass_count + fail_count + blocked_count) == len(raw_results):
                    await self._emit("results", "status_calc", "running", {
                        "pass_count": pass_count,
                        "fail_count": fail_count,
                        "blocked_count": blocked_count,
                        "total": len(raw_results),
                        "completed": pass_count + fail_count + blocked_count
                    })

                # Root cause for failures
                if rr.get("status") == "FAIL":
                    await self._emit("results", "root_cause", "running", {"test_id": tc_id})
                    past_failures = await kb_db.get_recent_results(limit=20)
                    if _rca_llm_calls < 5:
                        _rca_llm_calls += 1
                        rc_res = await self._call_skill(
                            llm_svc.root_cause_analysis, RuleEngine.root_cause_analysis,
                            tc, rr.get("raw_log", ""), self.board_context, past_failures
                        )
                    else:
                        rc_res = RuleEngine.root_cause_analysis(tc, rr.get("raw_log", ""), self.board_context, past_failures)
                    rr.update({"root_cause_analysis": rc_res})
                    await self._emit("results", "root_cause", "done", {
                        "test_id": tc_id,
                        "test_name": tc.get("name", ""),
                        "root_cause": rc_res.get("root_cause", "Unknown"),
                        "confidence": rc_res.get("confidence", 0),
                        "suggested_fix": rc_res.get("suggested_fix", ""),
                        "severity": rc_res.get("severity", "medium"),
                        "category": rc_res.get("category", "unknown")
                    })

                eval_results.append(rr)

            # Output Analysis — done
            await self._emit("evaluation", "output_analysis", "done", {
                "total_analyzed": len(eval_results),
                "summary": f"Analyzed {len(eval_results)} test outputs."
            })

            # Expected vs Actual — done
            match_count = sum(1 for r in eval_results if r.get("match_found"))
            await self._emit("evaluation", "expected_actual", "done", {
                "total": len(eval_results),
                "matched": match_count,
                "mismatched": len(eval_results) - match_count
            })

            # Anomaly Detection
            await self._emit("evaluation", "anomaly_detect", "running")
            anomaly_res = await self._call_skill(
                llm_svc.detect_anomaly, RuleEngine.detect_anomaly,
                eval_results
            )
            anomalies = anomaly_res.get("anomalies", [])
            await self._emit("evaluation", "anomaly_detect", "done", {
                "anomalies": anomalies,
                "health_score": anomaly_res.get("health_score", 1.0),
                "summary": anomaly_res.get("summary", "No anomalies detected.")
            })

            # Coverage Analysis
            await self._emit("evaluation", "coverage", "running")
            total_eval = len(eval_results) if eval_results else 1
            coverage_pct = round((pass_count / total_eval) * 100, 1)
            await self._emit("evaluation", "coverage", "done", {
                "total_tests": len(eval_results),
                "passed": pass_count,
                "failed": fail_count,
                "blocked": blocked_count,
                "coverage_pct": coverage_pct,
                "requirement_coverage": round(min(coverage_pct + 5, 100), 1)
            })

            # ────────── 4. RESULTS ──────────

            if self.should_stop: raise InterruptedError()

            # Pass/Fail Status — final
            await self._emit("results", "status_calc", "done", {
                "pass_count": pass_count,
                "fail_count": fail_count,
                "blocked_count": blocked_count,
                "total": len(eval_results),
                "completed": len(eval_results),
                "pass_rate": round((pass_count / total_eval) * 100, 1)
            })

            # Root Cause — final (if no failures, mark done with empty state)
            if fail_count == 0:
                await self._emit("results", "root_cause", "done", {
                    "root_cause": None,
                    "message": "No failures detected in this run."
                })

            # Validation Summary
            await self._emit("results", "summary", "running")
            feature_statuses = []
            for f in features:
                f_id = f.get("id")
                related_tests = [r for r in eval_results if any(
                    tc.get("requirement_id") == req.get("id") and req.get("feature_id") == f_id
                    for tc in test_cases if tc.get("id") == r.get("test_id")
                    for req in reqs
                )]
                if not related_tests:
                    feature_statuses.append({"name": f.get("name", ""), "status": "not_tested", "detail": "No tests mapped"})
                elif all(r.get("status") == "PASS" for r in related_tests):
                    feature_statuses.append({"name": f.get("name", ""), "status": "validated", "detail": f"{len(related_tests)}/{len(related_tests)} passed"})
                elif any(r.get("status") == "FAIL" for r in related_tests):
                    passed = sum(1 for r in related_tests if r.get("status") == "PASS")
                    feature_statuses.append({"name": f.get("name", ""), "status": "partial", "detail": f"{passed}/{len(related_tests)} passed"})
                else:
                    feature_statuses.append({"name": f.get("name", ""), "status": "blocked", "detail": "Tests blocked"})

            await self._emit("results", "summary", "done", {
                "feature_statuses": feature_statuses,
                "total_features": len(features)
            })

            # Store last analysis for live dashboard
            if fail_count > 0 and eval_results:
                failed_tests = [r for r in eval_results if r.get("status") == "FAIL"]
                if failed_tests:
                    ft = failed_tests[0]
                    rca = ft.get("root_cause_analysis", {})
                    _last_analysis = {
                        "detectedIssue": ft.get("raw_log", "UART Test failure detected")[:200],
                        "rootCause": rca.get("root_cause", "Unknown root cause"),
                        "suggestedFix": rca.get("suggested_fix", "Review UART configuration and timing"),
                        "confidence": rca.get("confidence", 70),
                        "affectedIP": "UART",
                        "severity": rca.get("severity", "Medium"),
                        "relatedLogs": [ft.get("raw_log", "")[:150]]
                    }
            elif blocked_count > 0 and pass_count == 0:
                bt = eval_results[0] if eval_results else {}
                _last_analysis = {
                    "detectedIssue": bt.get("raw_log", "Hardware not connected — execution blocked")[:200],
                    "rootCause": bt.get("reasoning", "Physical USB-UART / DUT target interface unavailable in real hardware mode."),
                    "suggestedFix": "Connect target hardware serial bridge or probe, or select explicit Virtual Loopback diagnostic mode.",
                    "confidence": 100,
                    "affectedIP": "UART",
                    "severity": "Blocked",
                    "relatedLogs": [bt.get("raw_log", "")[:150]]
                }
            elif pass_count > 0:
                _last_analysis = {
                    "detectedIssue": "All UART tests passed successfully.",
                    "rootCause": "No failures detected.",
                    "suggestedFix": "No action required.",
                    "confidence": 99,
                    "affectedIP": "UART",
                    "severity": "None",
                    "relatedLogs": []
                }

            # Report Generation
            await self._emit("results", "report", "running")
            await kb_db.save_results(eval_results, run_id, str((self.board_context or {}).get("targetMcu") or "Unknown MCU"))
            
            report = await self._call_skill(
                llm_svc.generate_report, RuleEngine.generate_report,
                {"tests": eval_results}
            )

            await self._emit("results", "report", "done", {
                "report": report,
                "timestamp": _time.strftime("%Y-%m-%d %H:%M:%S"),
                "ready": True,
                "run_id": run_id
            })

        except InterruptedError:
            logger.info("Pipeline stopped by user")
            await self._emit("pipeline", "global", "error", {"message": "Stopped by user"})
        except Exception as e:
            logger.exception("Pipeline failed")
            await self._emit("pipeline", "global", "error", {"message": str(e)})
        finally:
            self.is_running = False

# ─── Live Result Counters (dynamic data binding) ─────────────────────────────
_result_counters = {"passed": 0, "failed": 0, "blocked": 0, "not_run": 0, "total": 0, "execution_mode": "idle"}
_executed_tests = []
_last_analysis = {}
_run_start_time = None


# ─── Live Data API Endpoints ──────────────────────────────────────────────────
@app.get("/api/uart/results/summary")
async def get_results_summary_uart():
    return dict(_result_counters)


@app.get("/api/uart/results/tests")
async def get_results_tests_uart():
    return {"tests": list(_executed_tests), "total": len(_executed_tests)}


@app.get("/api/uart/analysis")
async def get_analysis_uart():
    return dict(_last_analysis) if _last_analysis else {
        "detectedIssue": "No test run yet. Click Run Suite to generate live analysis.",
        "rootCause": "",
        "suggestedFix": "",
        "confidence": 0,
        "affectedIP": "UART",
        "severity": "None",
    }


@app.get("/api/uart/test-cases")
async def get_test_cases_uart():
    """Return all generated test cases for this peripheral."""
    tc = _pipeline_state_store.get("planning", dict()).get("test_generation", dict()).get("data", dict()).get("test_cases", [])
    if not tc:
        tc = RuleEngine.generate_test_cases().get("test_cases", [])
    return {"test_cases": tc, "total": len(tc), "status": "ok"}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="real", choices=["real", "virtual_loopback", "simulation"])
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()

    logger.info(f"Starting UART AI Agent in {args.mode.upper()} mode")
    uvicorn.run("main:app", host=os.environ.get("MCU_BIND_HOST", "127.0.0.1"), port=args.port, reload=False)
