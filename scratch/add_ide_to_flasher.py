import os

main_path = r'backend/agents/flasher-ai-agent/backend/main.py'
with open(main_path, 'r', encoding='utf-8') as f:
    content = f.read()

content_norm = content.replace('\r\n', '\n')

ide_endpoints = """# ─── Embedded IDE & Compilation Endpoints ─────────────────────────────────────
from ide_service import (
    ide_service, CompileRequest, DumpRequest, RunPythonRequest,
    AIAnalyzeRequest, AIOptimizeRequest, STARTER_TEMPLATES, MCU_SPECS
)

@app.post("/api/ide/compile")
async def ide_compile(req: CompileRequest):
    return await ide_service.compile_code(req)

@app.post("/api/ide/dump")
async def ide_dump(req: DumpRequest):
    target_file = req.hex_path or req.bin_path
    if not target_file or not os.path.exists(target_file):
        raise HTTPException(status_code=400, detail="Binary or HEX file path not found. Please compile first.")
    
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
    return {"specs": MCU_SPECS}

"""

target_marker = "# ─── Entry Point ─────────────────────────────────────────────────────────────"

if target_marker in content_norm and "/api/ide/compile" not in content_norm:
    content_norm = content_norm.replace(target_marker, ide_endpoints + "\n" + target_marker, 1)
    with open(main_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(content_norm.replace('\n', '\r\n'))
    print("SUCCESS: Added IDE endpoints to flasher-ai-agent/backend/main.py")
elif "/api/ide/compile" in content_norm:
    print("ALREADY PRESENT")
else:
    print("FAILED: Marker not found")

