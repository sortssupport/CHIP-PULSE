import time as _time

import datetime as _dt

import time

import datetime

"""Flasher Agent Backend Service.



Provides APIs for Universal MCU Code Dumping (.hex/.bin/.elf) and

Automatic Board & Hardware Discovery. Runs on Port 8012.



Real-Time Detection Pipeline:

  1. Background watcher thread rescans USB/COM every 3 seconds (hot-plug)

  2. GET /api/flasher/scan-board  — manual rescan (always real mode)

  3. GET /api/flasher/board-stream — SSE push stream, fires on board state change

"""

import argparse
import asyncio

import json

import logging

import os

import queue

import re

import shutil

import sys



if sys.platform == "win32":

    try:

        sys.stdout.reconfigure(encoding="utf-8")

    except Exception:

        pass



import tempfile

import threading

import time

from typing import Dict, Any, Optional, List



import uvicorn

from fastapi import FastAPI, Request, File, UploadFile, Form, HTTPException, WebSocket, WebSocketDisconnect

from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import StreamingResponse

from pydantic import BaseModel

_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from shared.agent_helpers import patch_third_party_hidden_subprocesses
from shared.swd_debugger import get_shared_probe_lock, swd_debugger
from shared.preflight_validator import run_preflight_checks
from shared.pinmux_scheduler import build_pinmux_schedule
from shared.cmsis_pack_loader import load_custom_mcus

patch_third_party_hidden_subprocesses()



class GenerateDumpRequest(BaseModel):

    selectedIPs: List[str] = []

    mode: Optional[str] = None



from board_detector import scan_connected_board, reset_board_cache

from universal_flasher import UniversalFlasher



logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

logger = logging.getLogger("flasher_agent")



app = FastAPI(title="Flasher & Hardware Discovery AI Agent Service", version="2.1.1")



app.add_middleware(

    CORSMiddleware,

    allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1)(:[0-9]+)?|null|file://.*)$",

    allow_credentials=True,

    allow_methods=["*"],

    allow_headers=["*"],

)



# ─── Global State ─────────────────────────────────────────────────────────────

OPERATIONAL_MODE = "real"          # Default: always try real hardware first

flasher_engine = UniversalFlasher(mode=OPERATIONAL_MODE)

current_board_info: Optional[Dict[str, Any]] = {

    "status": "HARDWARE_ERROR",

    "boardName": "Scanning hardware...",

    "targetMcu": "Scanning...",

    "interface": "USB / SWD",

    "comPort": "Scanning...",

    "connectionType": "Connected Real Hardware",

    "detectedIPs": [],

    "pinMap": {},

    "detectionLog": ["Backend online. Initializing USB and debug probe discovery..."]

}

latest_flash_log: list = []

current_flasher_state: str = "IDLE"



# SSE subscriber queues (one per connected browser tab)

_board_subscribers: List[queue.Queue] = []

_board_lock = threading.Lock()

_probe_lock = get_shared_probe_lock()   # Prevents concurrent PyOCD access across watcher, flasher, and debugger

_watcher_stop_event = threading.Event()



# ─── Background USB Hot-Plug Watcher ──────────────────────────────────────────

def _board_watcher_thread():

    """Continuously monitors connected hardware.

    Accurately detects connect, disconnect, and board swaps without holding locks.

    Notifies all SSE subscribers whenever the board state changes."""

    global current_board_info

    logger.info("USB Hot-Plug Watcher started (monitoring every 3s)")



    while not _watcher_stop_event.is_set():

        try:

            # Non-blocking lock check — never starve manual scan requests

            acquired = _probe_lock.acquire(blocking=False)

            if not acquired:

                _watcher_stop_event.wait(0.5)

                continue



            try:

                new_info = scan_connected_board(mode="real", force=False)

            finally:

                _probe_lock.release()



            with _board_lock:

                old_status = (current_board_info or {}).get("status")

                new_status = (new_info or {}).get("status")

                old_name = (current_board_info or {}).get("boardName")

                new_name = (new_info or {}).get("boardName")



                if (old_status != new_status) or (old_name != new_name):

                    logger.info(f"Board state changed: [{old_name} ({old_status})] -> [{new_name} ({new_status})]")

                    current_board_info = new_info



                    # Push update to all SSE subscribers immediately

                    dead = []

                    for q in list(_board_subscribers):

                        try:

                            q.put_nowait(new_info)

                        except queue.Full:

                            dead.append(q)

                        except Exception:

                            dead.append(q)

                    for q in dead:

                        if q in _board_subscribers:

                            _board_subscribers.remove(q)



        except Exception as e:

            logger.debug(f"Watcher error: {e}")



        _watcher_stop_event.wait(3)





class FlasherConfig(BaseModel):

    mode: str = "real"





@app.on_event("startup")

def startup_event():

    global current_board_info, OPERATIONAL_MODE

    logger.info(f"Flasher Agent Started in [{OPERATIONAL_MODE.upper()}] mode.")



    # Run initial hardware scan in background thread so server binds port 8012 instantly (<10ms)

    def _initial_scan_worker():

        global current_board_info

        try:

            detected = scan_connected_board(mode="real")

            with _board_lock:

                current_board_info = detected

            logger.info(

                f"Initial hardware scan complete. "

                f"Board: {detected.get('boardName')} | Status: {detected.get('status')}"

            )

            # Notify any early SSE subscribers

            for q in list(_board_subscribers):

                try:

                    q.put_nowait(detected)

                except Exception:

                    pass

        except Exception as e:

            logger.debug(f"Initial scan worker notice: {e}")



    threading.Thread(target=_initial_scan_worker, daemon=True, name="initial-hw-scan").start()



    # Start background watcher thread (daemon = dies with process)

    _watcher_stop_event.clear()

    watcher = threading.Thread(target=_board_watcher_thread, daemon=True, name="usb-watcher")

    watcher.start()

    logger.info("USB hot-plug watcher thread started.")


def _release_probe_resources_gracefully():
    """Stop USB watcher and wait for any active PyOCD/ST-Link transaction to close cleanly."""
    _watcher_stop_event.set()
    acquired = _probe_lock.acquire(blocking=True, timeout=1.5)
    if acquired:
        try:
            pass
        finally:
            _probe_lock.release()


@app.on_event("shutdown")
def shutdown_event():
    _release_probe_resources_gracefully()


@app.post("/api/flasher/shutdown")
async def graceful_shutdown_probes():
    """Allows desktop launchers to stop ST-Link polling cleanly before terminating processes."""
    await asyncio.to_thread(_release_probe_resources_gracefully)
    return {"status": "ok", "message": "Probe watcher stopped and USB handles released cleanly."}





# ─── Health ───────────────────────────────────────────────────────────────────

@app.get("/health")

def health_check():

    return {

        "status": "ok",

        "service": "flasher-ai-agent",

        "mode": OPERATIONAL_MODE,

        "board": current_board_info.get("boardName") if current_board_info else "Unknown"

    }





# ─── Board Status ─────────────────────────────────────────────────────────────

@app.get("/api/flasher/status")

def get_flasher_status():

    global current_board_info

    if not current_board_info:

        current_board_info = scan_connected_board(mode="real")

    return {

        "state": current_flasher_state,

        "mode": OPERATIONAL_MODE,

        "activeBoard": current_board_info,

        "board": current_board_info,

        "logs": latest_flash_log[-15:]

    }





# ─── Manual Board Rescan (always real hardware) ───────────────────────────────

@app.get("/api/flasher/scan-board")

def scan_board():

    """Manual rescan endpoint — always probes real USB/COM/SWD hardware.

    Acquires _probe_lock to block the watcher thread during scan,

    preventing concurrent PyOCD access that would corrupt the IDCODE read.

    """

    global current_board_info

    logger.info("Manual board rescan triggered (force=True)...")



    # Block watcher from using the probe while we do a clean, forced hardware scan

    with _probe_lock:

        new_info = scan_connected_board(mode="real", force=True)



    with _board_lock:

        current_board_info = new_info

        # Notify SSE subscribers immediately

        dead = []

        for q in list(_board_subscribers):

            try:

                q.put_nowait(new_info)

            except Exception:

                dead.append(q)

        for q in dead:

            if q in _board_subscribers:

                _board_subscribers.remove(q)



    logger.info(

        f"Manual Rescan -> [{new_info.get('boardName')}] "

        f"({new_info.get('targetMcu')}) | Status: {new_info.get('status')}"

    )

    return {

        "success": True,

        "board": new_info

    }





# ─── SSE Board Stream (live push) ────────────────────────────────────────────

@app.get("/api/flasher/board-stream")

async def board_stream():

    """Server-Sent Events endpoint.

    Pushes a JSON event each time the board state changes (hot-plug / scan).

    Frontend subscribes with: EventSource('http://localhost:8012/api/flasher/board-stream')

    """

    import asyncio



    sub_queue: queue.Queue = queue.Queue(maxsize=20)



    with _board_lock:

        _board_subscribers.append(sub_queue)

        # Send current state immediately on connection

        if current_board_info:

            sub_queue.put_nowait(current_board_info)



    async def event_generator():

        try:

            while True:

                try:

                    data = sub_queue.get_nowait()

                    yield f"data: {json.dumps(data)}\n\n"

                except queue.Empty:

                    # Send keepalive comment every second so connection stays alive

                    yield ": keepalive\n\n"

                    await asyncio.sleep(1)

        except asyncio.CancelledError:

            pass

        finally:

            with _board_lock:

                if sub_queue in _board_subscribers:

                    _board_subscribers.remove(sub_queue)



    return StreamingResponse(

        event_generator(),

        media_type="text/event-stream",

        headers={

            "Cache-Control": "no-cache",

            "X-Accel-Buffering": "no",

        }

    )





# ─── WebSocket Pipeline Log Stream ───────────────────────────────────────

@app.websocket("/ws/pipeline")

async def ws_pipeline(websocket: WebSocket):

    """WebSocket endpoint for real-time flasher log streaming.

    Sends board detection state and flash operation logs to the dashboard.

    """

    import asyncio

    await websocket.accept()

    last_board = None

    last_state = None

    last_log = None

    try:

        while True:

            # Build a status snapshot

            with _board_lock:

                board = current_board_info



            current_log = latest_flash_log[-1] if latest_flash_log else None

            changed = (board != last_board or current_flasher_state != last_state or current_log != last_log)



            if changed:

                payload = {

                    "stage": "pipeline",

                    "substage": "flasher",

                    "status": current_flasher_state,

                    "data": {

                        "message": (

                            f"Board: {board.get('boardName','?')} | "

                            f"MCU: {board.get('targetMcu','?')} | "

                            f"State: {current_flasher_state}"

                        ) if board else f"Flasher state: {current_flasher_state}",

                        "board_status": board.get('status') if board else 'UNKNOWN',

                        "board_name":   board.get('boardName') if board else None,

                        "last_log":     current_log,

                    }

                }

                await websocket.send_json(payload)

                last_board = board

                last_state = current_flasher_state

                last_log = current_log



            await asyncio.sleep(1.5)

    except (WebSocketDisconnect, Exception):

        pass





# ─── Flash Firmware ───────────────────────────────────────────────────────────

@app.post("/api/flasher/flash")

async def flash_firmware(file: UploadFile = File(...), mode: Optional[str] = Form(None)):

    global latest_flash_log, current_flasher_state, current_board_info



    if mode:

        engine = UniversalFlasher(mode=mode)

    else:

        engine = flasher_engine



    current_flasher_state = "FLASHING"

    latest_flash_log.clear()



    # Save uploaded file to temp path

    temp_dir = tempfile.mkdtemp()

    file_path = os.path.join(temp_dir, os.path.basename(str(file.filename or "").replace("\\", "/")) or "firmware.bin")



    try:

        with open(file_path, "wb") as buffer:

            shutil.copyfileobj(file.file, buffer)



        def progress_cb(msg: str, percent: int):

            latest_flash_log.append(f"[{percent}%] {msg}")



        if not current_board_info:

            current_board_info = scan_connected_board(mode="real")



        result = engine.flash_firmware(file_path, current_board_info, progress_cb)

        current_flasher_state = "IDLE"



        return {

            "success": True,

            "result": result,

            "logs": latest_flash_log,

            "board": current_board_info

        }



    except Exception as e:

        current_flasher_state = "ERROR"

        error_msg = f"Flashing failed: {str(e)}"

        latest_flash_log.append(f"[ERROR] {error_msg}")

        logger.error(error_msg)

        raise HTTPException(status_code=500, detail=error_msg)

    finally:

        if os.path.exists(temp_dir):

            shutil.rmtree(temp_dir, ignore_errors=True)





# ─── Generate & Dump Test Suite (with AI Document Parsing) ─────────────────────

@app.post("/api/flasher/generate-and-dump")

async def generate_and_dump_test_suite(request: Request):

    global latest_flash_log, current_flasher_state, current_board_info

    from test_compiler import TestCompilerEngine

    from universal_doc_parser import doc_parser



    current_flasher_state = "FLASHING"

    latest_flash_log.clear()



    def progress_cb(msg: str, percent: int):

        latest_flash_log.append(f"[{percent}%] {msg}")



    content_type = request.headers.get("content-type", "")

    selected_ips = []

    mode = None

    doc_context = None



    temp_doc_dir = None

    try:

        if "multipart/form-data" in content_type:

            form = await request.form()

            selected_ips_raw = form.get("selectedIPs")

            if selected_ips_raw:

                try:

                    selected_ips = json.loads(selected_ips_raw)

                except Exception:

                    selected_ips = [s.strip() for s in selected_ips_raw.split(",") if s.strip()]

            mode = form.get("mode")



            # Support multiple uploaded spec files (.pdf, .c, .h, .svd, .json, etc.)

            raw_files = []

            for key in ["spec_files", "spec_file", "files", "datasheet"]:

                raw_files.extend(form.getlist(key))



            # Deduplicate by filename

            valid_files = []

            seen_names = set()

            for f in raw_files:

                if hasattr(f, "filename") and f.filename and f.filename not in seen_names:

                    seen_names.add(f.filename)

                    valid_files.append(f)



            if valid_files:

                temp_doc_dir = tempfile.mkdtemp(prefix="doc_parse_")

                aggregated_context = {

                    "targetMcu": None,

                    "coreArchitecture": None,

                    "detectedIPs": [],

                    "pinMap": {},

                    "additionalTests": {},

                    "assertionCounts": {},

                    "fileNames": []

                }



                total_files = len(valid_files)

                for idx, s_file in enumerate(valid_files):

                    temp_doc_path = os.path.join(temp_doc_dir, os.path.basename(str(s_file.filename or "").replace("\\", "/")) or "document.bin")

                    with open(temp_doc_path, "wb") as bf:

                        content = await s_file.read()

                        bf.write(content)



                    pct_start = 8 + int((idx / total_files) * 16)

                    progress_cb(f"AI Engine: Parsing file {idx + 1}/{total_files}: '{s_file.filename}'...", pct_start)

                    single_context = await doc_parser.parse_and_generate_tests(temp_doc_path, s_file.filename)



                    aggregated_context["fileNames"].append(s_file.filename)

                    if not aggregated_context["targetMcu"] or aggregated_context["targetMcu"] == "Custom MCU":

                        if single_context.get("targetMcu") and single_context["targetMcu"] != "Custom MCU":

                            aggregated_context["targetMcu"] = single_context["targetMcu"]

                    if not aggregated_context["coreArchitecture"] or aggregated_context["coreArchitecture"] == "Embedded":

                        if single_context.get("coreArchitecture") and single_context["coreArchitecture"] != "Embedded":

                            aggregated_context["coreArchitecture"] = single_context["coreArchitecture"]



                    for ip in single_context.get("detectedIPs", []):

                        if ip not in aggregated_context["detectedIPs"]:

                            aggregated_context["detectedIPs"].append(ip)



                    aggregated_context["pinMap"].update(single_context.get("pinMap", {}))



                    for ip, tests in single_context.get("additionalTests", {}).items():

                        if ip not in aggregated_context["additionalTests"]:

                            aggregated_context["additionalTests"][ip] = []

                        aggregated_context["additionalTests"][ip].extend(tests)



                    for ip, cnt in single_context.get("assertionCounts", {}).items():

                        aggregated_context["assertionCounts"][ip] = aggregated_context["assertionCounts"].get(ip, 0) + cnt



                doc_context = aggregated_context

                mcu_name = doc_context.get('targetMcu') or 'Custom MCU'

                arch = doc_context.get('coreArchitecture') or 'Embedded'

                total_tests = sum(len(t) for t in doc_context.get('additionalTests', {}).values())

                total_assertions = sum(doc_context.get('assertionCounts', {}).values())

                progress_cb(f"AI Identified: {mcu_name} ({arch}) across {total_files} file(s)", 25)

                progress_cb(f"AI Synthesized {total_tests} peripheral test suites with {total_assertions} assertions", 28)

        else:

            try:

                body = await request.json()

                selected_ips = body.get("selectedIPs", [])

                mode = body.get("mode")

            except Exception:

                pass



        if not current_board_info:

            current_board_info = scan_connected_board(mode="real")



        if not selected_ips:

            selected_ips = list(current_board_info.get("detectedIPs") or [])

        if not selected_ips:

            selected_ips = ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "ADC Agent", "PWM Agent"]



        progress_cb("Generating Dynamic AI C Test Firmware Source Code...", 30)

        compiler = TestCompilerEngine(os.path.dirname(__file__))

        real_image = True

        build_result = compiler.generate_and_compile(

            current_board_info, selected_ips, doc_context=doc_context, allow_synthetic=False

        )



        hex_path = build_result["hexFilePath"]

        progress_cb(f"Compiled C Source -> Intel .HEX Payload ({build_result['binarySize']})", 45)



        op_mode = mode if mode else OPERATIONAL_MODE

        engine = UniversalFlasher(mode=op_mode)



        flash_res = engine.flash_firmware(hex_path, current_board_info, progress_cb)

        current_flasher_state = "IDLE"



        # Mark firmware as flashed and capture real physical telemetry

        latest_mcu_telemetry["firmwareFlashed"] = True

        latest_mcu_telemetry["flashTimestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")

        latest_mcu_telemetry["ipResults"].clear()

        latest_mcu_telemetry["rawLogs"].clear()



        # Capture telemetry stream from MCU USART1

        com_port = current_board_info.get("comPort", "COM7")

        try:

            capture_mcu_telemetry(com_port, timeout_s=3.0)

        except Exception as tel_err:

            logger.warning(f"Telemetry capture notice: {tel_err}")



        return {

            "success": True,

            "buildResult": build_result,

            "flashResult": flash_res,

            "logs": latest_flash_log,

            "board": current_board_info,

            "telemetry": latest_mcu_telemetry,

            "assertionCounts": build_result.get("assertionCounts", {}),

            "docContext": doc_context

        }

    except Exception as e:

        current_flasher_state = "ERROR"

        error_msg = f"Generate & Dump failed: {str(e)}"

        latest_flash_log.append(f"[ERROR] {error_msg}")

        logger.error(error_msg)

        raise HTTPException(status_code=500, detail=error_msg)

    finally:

        if temp_doc_dir and os.path.exists(temp_doc_dir):

            shutil.rmtree(temp_doc_dir, ignore_errors=True)







# ─── MCU Physical Hardware Telemetry ──────────────────────────────────────────

latest_mcu_telemetry: Dict[str, Any] = {

    "firmwareFlashed": False,

    "flashTimestamp": None,

    "bootBanner": None,

    "ipResults": {},

    "rawLogs": []

}



def _ingest_telemetry_line(line: str) -> None:

    """Parse a single telemetry line from UART or SWD-RTT into latest_mcu_telemetry."""

    line = (line or "").strip()

    if not line:

        return

    latest_mcu_telemetry["rawLogs"].append(line)

    latest_flash_log.append(f"[MCU] {line}")

    logger.info(f"[MCU TELEMETRY] {line}")



    if line.startswith("[BOOT]"):

        latest_mcu_telemetry["bootBanner"] = line

    elif line.startswith("[TC_RESULT]"):

        ip_m = re.search(r"IP=([A-Za-z0-9_]+)", line)

        id_m = re.search(r"ID=([A-Za-z0-9_\-]+)", line)

        st_m = re.search(r"STATUS=([A-Za-z]+)", line)

        el_m = re.search(r"ELAPSED=([0-9]+)us", line)

        dt_m = re.search(r"DETAIL=([A-Za-z0-9_\-]+)", line)



        if ip_m and id_m and st_m:

            ip_name = ip_m.group(1)

            tc_id = id_m.group(1)

            status = st_m.group(1)

            elapsed = int(el_m.group(1)) if el_m else 0

            detail = dt_m.group(1) if dt_m else ""



            if ip_name not in latest_mcu_telemetry["ipResults"]:

                latest_mcu_telemetry["ipResults"][ip_name] = {

                    "passed": 0, "failed": 0, "total": 0, "tests": []

                }

            entry = {

                "id": tc_id, "status": status, "elapsed_us": elapsed, "detail": detail

            }

            latest_mcu_telemetry["ipResults"][ip_name]["tests"].append(entry)

            latest_mcu_telemetry["ipResults"][ip_name]["total"] += 1

            if status == "PASS":

                latest_mcu_telemetry["ipResults"][ip_name]["passed"] += 1

            else:

                latest_mcu_telemetry["ipResults"][ip_name]["failed"] += 1





def capture_mcu_telemetry(com_port: str, timeout_s: float = 4.0):

    """Listens on active COM port (or SEGGER RTT over SWD) to capture physical MCU telemetry."""

    global latest_mcu_telemetry, latest_flash_log

    import serial

    clean_match = re.search(r"(COM\d+)", com_port or "", re.IGNORECASE)

    clean_port = clean_match.group(1).upper() if clean_match else None

    captured_lines = 0



    if clean_port:

        logger.info(f"Connecting to {clean_port} to capture MCU telemetry...")

        latest_flash_log.append(f"[TELEMETRY] Listening on {clean_port} @ 115200 for MCU stream...")

        start_time = time.time()

        try:

            with serial.Serial(clean_port, baudrate=115200, timeout=1.0) as ser:

                while time.time() - start_time < timeout_s:

                    if ser.in_waiting:

                        line_bytes = ser.readline()

                        line = line_bytes.decode("ascii", errors="replace").strip()

                        if line:

                            captured_lines += 1

                            _ingest_telemetry_line(line)

        except Exception as e:

            logger.warning(f"MCU Telemetry listener error on {clean_port}: {e}")



    if captured_lines == 0:

        latest_flash_log.append("[TELEMETRY] Capturing boot/test stream via 2-wire SWD SEGGER RTT...")

        rtt_deadline = time.time() + min(2.5, max(0.8, timeout_s))

        buf = ""

        while time.time() < rtt_deadline:

            rd = swd_debugger.read_rtt_console()

            chunk = rd.get("data") or ""

            if chunk:

                buf += chunk

                while "\n" in buf:

                    one_line, buf = buf.split("\n", 1)

                    if one_line.strip():

                        captured_lines += 1

                        _ingest_telemetry_line(one_line)

            time.sleep(0.08)

        if buf.strip():

            _ingest_telemetry_line(buf)



@app.get("/api/flasher/telemetry/results")

def get_mcu_telemetry_results():

    """Returns actual physical telemetry results sent by the MCU silicon."""

    return latest_mcu_telemetry





# ─── AI Root Cause Analysis & Chat Endpoints ─────────────────────────────────

from ai_rca_service import ai_rca_engine, RCARequest, ChatRequest, ModeRequest



@app.post("/api/ai/rca/analyze")

async def ai_rca_analyze(req: RCARequest):

    """Run real-time root cause analysis on an error log or test failure."""

    if not req.target_mcu and current_board_info:

        req.target_mcu = current_board_info.get("targetMcu", "STM32F103xE")

    return await ai_rca_engine.analyze_error(req)



@app.post("/api/ai/rca/chat")

async def ai_rca_chat(req: ChatRequest):

    """Interactive AI chat for embedded debugging and code remediation."""

    if not req.system_context and current_board_info:

        req.system_context = (

            f"Active Board: {current_board_info.get('boardName', 'STM32F103xE')} | "

            f"Target MCU: {current_board_info.get('targetMcu', 'Cortex-M3')} | "

            f"Interface: {current_board_info.get('interface', 'SWD')}"

        )

    return await ai_rca_engine.chat(req)



@app.get("/api/ai/rca/status")

async def ai_rca_status():

    """Get active AI engine status, models, and provider health."""

    return await ai_rca_engine.check_status()



@app.post("/api/ai/rca/mode")

async def ai_rca_set_mode(req: ModeRequest):

    """Change active AI provider mode ('online', 'local'/'offline', 'auto') and model."""

    normalized = "local" if str(req.mode).strip().lower() in ("local", "offline") else str(req.mode).strip().lower()

    if normalized not in ("auto", "online", "local"):

        normalized = "auto"

    ai_rca_engine.mode = normalized

    if req.model:

        if normalized == "online":

            ai_rca_engine.groq_model = req.model

        else:

            ai_rca_engine.ollama_model = req.model

    return await ai_rca_engine.check_status()





# ─── Embedded IDE & Compilation Endpoints ─────────────────────────────────────

from ide_service import (

    ide_service, CompileRequest, DumpRequest, RunPythonRequest,

    AIAnalyzeRequest, AIOptimizeRequest, STARTER_TEMPLATES, MCU_SPECS,

    get_all_mcu_specs, resolve_mcu_spec

)



@app.post("/api/ide/compile")

async def ide_compile(req: CompileRequest):

    return await ide_service.compile_code(req)



@app.post("/api/ide/dump")
async def ide_dump(req: DumpRequest):
    target_file = req.hex_path or req.bin_path
    if not target_file or not os.path.exists(target_file):
        # Auto-resolve latest build artifact from mcu_ide_builds if not explicitly passed
        import glob
        builds_dir = os.path.join(tempfile.gettempdir(), "mcu_ide_builds")
        hex_candidates = glob.glob(os.path.join(builds_dir, "*", "firmware.hex"))
        bin_candidates = glob.glob(os.path.join(builds_dir, "*", "firmware.bin"))
        all_candidates = hex_candidates + bin_candidates
        if all_candidates:
            all_candidates.sort(key=os.path.getmtime, reverse=True)
            target_file = all_candidates[0]
            logger.info(f"Auto-resolved latest compiled firmware artifact: {target_file}")

    if not target_file or not os.path.exists(target_file):
        raise HTTPException(status_code=400, detail="Binary or HEX file path not found. Please click 'Build & Compile' first.")

    

    board = dict(current_board_info) if current_board_info else {}

    if req.target_mcu:

        board["targetMcu"] = req.target_mcu

    if req.com_port:

        board["comPort"] = req.com_port



    logs = []

    def log_cb(msg: str, pct: int):

        logs.append(f"[{pct}%] {msg}")



    try:

        start_t = time.time()
        with _probe_lock:
            res = flasher_engine.flash_firmware(target_file, board, progress_cb=log_cb)
        duration = round(time.time() - start_t, 2)

        return {

            "success": True,

            "message": f"Successfully dumped firmware to {board.get('targetMcu', 'MCU')} in {duration}s.",

            "duration_s": duration,

            "logs": logs,

            "details": res

        }

    except Exception as e:

        logger.error(f"Dump error: {e}")

        return {

            "success": False,

            "message": f"Flash/Dump error: {str(e)}",

            "logs": logs + [f"[ERROR] {str(e)}"]

        }



@app.post("/api/ide/run-python")

async def ide_run_python(req: RunPythonRequest):

    return await ide_service.run_python_code(req)



@app.post("/api/ide/analyze-and-fix")

async def ide_analyze_and_fix(req: AIAnalyzeRequest):

    return await ide_service.analyze_and_fix(req)



@app.post("/api/ide/optimize")

async def ide_optimize(req: AIOptimizeRequest):

    return await ide_service.optimize_code(req)



@app.get("/api/ide/templates")

async def ide_templates():

    return {"templates": STARTER_TEMPLATES}



@app.get("/api/ide/mcu-specs")
async def ide_mcu_specs():
    return {"specs": get_all_mcu_specs(), "custom_mcus": load_custom_mcus()}


@app.get("/api/ide/toolchains")
async def get_ide_toolchains():
    """Returns status and paths of all cross-compilers across the Multi-Architecture Toolchain Grid."""
    try:
        from shared.toolchain_grid import toolchain_grid
        result = {}
        for arch, tc in toolchain_grid._toolchains.items():
            if tc:
                result[arch.value] = {
                    "name": tc.name,
                    "compiler_path": tc.compiler_path,
                    "version": tc.version_str,
                    "is_installed": tc.is_installed,
                }
        return {"status": "success", "toolchains": result}
    except Exception as e:
        return {"status": "error", "message": str(e), "toolchains": {}}


@app.get("/api/flasher/probes")
async def get_connected_probes():
    """Discovers all hardware debug probes via the Unified Multi-Probe Abstraction Engine."""
    try:
        from shared.multi_probe_engine import multi_probe_engine
        probes = multi_probe_engine.scan_all_probes(force_refresh=True)
        return {
            "status": "success",
            "count": len(probes),
            "probes": [p.to_dict() for p in probes],
        }
    except Exception as e:
        return {"status": "error", "message": str(e), "count": 0, "probes": []}


class PreflightRequest(BaseModel):
    files: Optional[Dict[str, str]] = None
    code: Optional[str] = ""
    filename: Optional[str] = "main.c"
    language: str = "c"
    target_mcu: str = "STM32F103xE"


class DebugControlRequest(BaseModel):
    action: str  # "halt" | "resume" | "step" | "reset" | "reset_halt"


class DebugRegisterWriteRequest(BaseModel):
    address: str
    value: str
    verify: bool = True


class DebugRTTSendRequest(BaseModel):
    text: str


class DebugSignalSampleRequest(BaseModel):
    addresses: Optional[List[str]] = None
    sample_count: int = 32
    interval_ms: float = 5.0
    bit_mask: int = 0xFFFF
    bit_names: Optional[Dict[str, str]] = None


class PinmuxScheduleRequest(BaseModel):
    targets: List[Any]
    target_mcu: Optional[str] = "STM32F103xE"
    pin_overrides: Optional[Dict[str, Dict[str, str]]] = None


@app.post("/api/ide/preflight")
async def ide_preflight(req: PreflightRequest):
    from ide_service import prune_unreferenced_project_files
    raw_files = dict(req.files) if req.files else {(req.filename or "main.c"): (req.code or "")}
    files, _ = prune_unreferenced_project_files(raw_files, req.filename)
    spec = resolve_mcu_spec(req.target_mcu or "STM32F103xE")
    return run_preflight_checks(
        files,
        req.target_mcu or "STM32F103xE",
        freq_mhz=int(spec.get("freq_mhz", 72)),
        language=req.language or "c",
    )


@app.post("/api/ide/pack-upload")
async def ide_pack_upload(
    file: UploadFile = File(...),
    mcu_name: Optional[str] = Form(None),
    flash_kb: Optional[int] = Form(None),
    ram_kb: Optional[int] = Form(None),
    flash_origin: Optional[str] = Form(None),
    ram_origin: Optional[str] = Form(None),
    arch: Optional[str] = Form(None),
    freq_mhz: Optional[int] = Form(None),
):
    raw = await file.read()
    try:
        res = await asyncio.to_thread(
            swd_debugger.load_pack_or_svd,
            file.filename or "custom.svd",
            raw,
            mcu_name=mcu_name or None,
            flash_kb=flash_kb,
            ram_kb=ram_kb,
            flash_origin=flash_origin or None,
            ram_origin=ram_origin or None,
            arch=arch or None,
            freq_mhz=freq_mhz,
        )
        return {
            **res,
            "specs": get_all_mcu_specs(),
            "custom_mcus": load_custom_mcus(),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid SVD/CMSIS-Pack archive: {e}")


class CloudPackInstallRequest(BaseModel):
    vendor: str
    name: str
    version: Optional[str] = None
    url: Optional[str] = None


@app.get("/api/ide/packs/search")
async def ide_packs_search(q: str = ""):
    """Searches the Keil / Arm Cloud CMSIS-Pack catalog."""
    from shared.cmsis_pack_loader import search_cloud_pack_index
    results = search_cloud_pack_index(q)
    return {"status": "success", "query": q, "count": len(results), "packs": results}


@app.post("/api/ide/packs/install")
async def ide_packs_install(req: CloudPackInstallRequest):
    """Auto-downloads and ingests official CMSIS-Pack from Keil CDN or remote URL."""
    from shared.cmsis_pack_loader import fetch_remote_cmsis_pack, download_and_ingest_pack_from_url
    try:
        if req.url:
            res = await asyncio.to_thread(download_and_ingest_pack_from_url, req.url)
        else:
            res = await asyncio.to_thread(fetch_remote_cmsis_pack, req.vendor, req.name, req.version)
        return {
            "status": "success",
            "message": f"Successfully ingested pack {req.vendor}.{req.name}",
            "result": res,
            "specs": get_all_mcu_specs(),
            "custom_mcus": load_custom_mcus(),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch and install cloud CMSIS-Pack: {e}")


@app.post("/api/pinmux/schedule")
async def pinmux_schedule_post(req: PinmuxScheduleRequest):
    mcu = req.target_mcu or (current_board_info or {}).get("targetMcu") or "STM32F103xE"
    return build_pinmux_schedule(req.targets, mcu=mcu, pin_overrides=req.pin_overrides)


@app.get("/api/pinmux/schedule")
async def pinmux_schedule_get(targets: str = "uart,spi,i2c", mcu: str = "STM32F103xE"):
    target_list = [t.strip() for t in targets.split(",") if t.strip()]
    return build_pinmux_schedule(target_list, mcu=mcu)


@app.get("/api/debug/status")
async def debug_status():
    return await asyncio.to_thread(swd_debugger.get_status)


@app.get("/api/debug/registers")
async def debug_registers(peripheral: Optional[str] = None, halt: bool = True):
    return await asyncio.to_thread(swd_debugger.read_registers, peripheral, halt)


@app.post("/api/debug/control")
async def debug_control(req: DebugControlRequest):
    return await asyncio.to_thread(swd_debugger.control_target, req.action)


@app.post("/api/debug/fault-analyze")
async def debug_fault_analyze(payload: Optional[Dict[str, Any]] = None):
    elf_path = (payload or {}).get("elf_path") or ide_service.last_elf_path
    if not elf_path or not os.path.exists(str(elf_path)):
        import glob
        builds_dir = os.path.join(tempfile.gettempdir(), "mcu_ide_builds")
        candidates = glob.glob(os.path.join(builds_dir, "*", "firmware.elf"))
        if candidates:
            candidates.sort(key=os.path.getmtime, reverse=True)
            elf_path = candidates[0]
    return await asyncio.to_thread(swd_debugger.analyze_hardfault, elf_path)


@app.get("/api/debug/memory")
async def debug_memory(address: str = "0x20000000", words: int = 16):
    try:
        addr_int = int(address, 0)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid hex/int address: {address}")
    return await asyncio.to_thread(swd_debugger.read_memory, addr_int, words)


@app.get("/api/debug/rtt")
async def debug_rtt(search_addr: str = "0x20000000", search_size: str = "0x5000"):
    try:
        addr_i = int(search_addr, 0)
        size_i = int(search_size, 0)
    except ValueError:
        addr_i, size_i = 0x20000000, 0x5000
    return await asyncio.to_thread(swd_debugger.read_rtt_console, addr_i, size_i)


@app.post("/api/debug/svd-upload")
async def debug_svd_upload(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        res = await asyncio.to_thread(
            swd_debugger.load_pack_or_svd, file.filename or "custom.svd", raw
        )
        return {**res, "specs": get_all_mcu_specs()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid SVD/Pack XML: {e}")


@app.post("/api/debug/register-write")
async def debug_register_write(req: DebugRegisterWriteRequest):
    try:
        addr_int = int(str(req.address).strip(), 0)
        val_int = int(str(req.value).strip(), 0)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid hex/decimal address or value")
    return await asyncio.to_thread(swd_debugger.write_register, addr_int, val_int, req.verify)


@app.post("/api/debug/rtt-send")
async def debug_rtt_send(req: DebugRTTSendRequest):
    payload = req.text if req.text.endswith("\n") else (req.text + "\r\n")
    return await asyncio.to_thread(swd_debugger.write_rtt_console, payload)


@app.get("/api/debug/swo")
async def debug_swo_status(enable: bool = False, baud_hz: int = 2000000, sysclk_hz: int = 72000000):
    return await asyncio.to_thread(swd_debugger.inspect_swo_itm, enable, baud_hz, sysclk_hz)


@app.post("/api/debug/sample")
async def debug_sample_signals(req: DebugSignalSampleRequest):
    addrs: List[int] = []
    for raw_addr in (req.addresses or ["0x40010808", "0x4001100C"]):
        try:
            addrs.append(int(str(raw_addr).strip(), 0))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid address: {raw_addr}")
    bnames: Optional[Dict[int, str]] = None
    if req.bit_names:
        bnames = {}
        for k, v in req.bit_names.items():
            try:
                bnames[int(str(k), 0)] = str(v)
            except ValueError:
                pass
    return await asyncio.to_thread(
        swd_debugger.sample_signals,
        addrs,
        req.sample_count,
        req.interval_ms,
        req.bit_mask,
        bnames,
    )





# ─── Entry Point ─────────────────────────────────────────────────────────────

def main():

    global OPERATIONAL_MODE, flasher_engine

    parser = argparse.ArgumentParser(description="Flasher & Hardware Discovery AI Agent Backend")

    parser.add_argument("--mode", default="real", choices=["real"],

                        help="Operational mode (real — probes live hardware)")

    parser.add_argument("--port", type=int, default=8012, help="Port to run server on")

    args = parser.parse_args()



    OPERATIONAL_MODE = args.mode

    flasher_engine = UniversalFlasher(mode=OPERATIONAL_MODE)



    uvicorn.run(app, host=os.environ.get("MCU_BIND_HOST", "127.0.0.1"), port=args.port)





if __name__ == "__main__":

    main()

