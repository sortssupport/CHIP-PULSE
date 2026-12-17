import os

AGENTS_LEFTOVER = [
    ("hdmi-ai-agent", "hdmi"),
    ("edp-ai-agent", "edp"),
    ("tft-ai-agent", "tft"),
]

for agent_dir, proto in AGENTS_LEFTOVER:
    main_path = os.path.join(r"f:\office\main_project", agent_dir, "backend", "main.py")
    if os.path.exists(main_path):
        with open(main_path, "r", encoding="utf-8") as f:
            content = f.read()

        endpoints = f'''
@app.get("/api/{proto}/models")
async def get_models_{proto}():
    models = await llm_svc.list_models()
    return {{"models": models, "active": llm_svc.model, "available": llm_svc.available}}

@app.post("/api/{proto}/models/select")
async def select_model_{proto}(payload: dict):
    model = payload.get("model")
    if model:
        llm_svc.set_model(model)
        await llm_svc.check_health()
    return {{"status": "success", "active": llm_svc.model}}

@app.get("/api/{proto}/engine/status")
async def get_engine_status_{proto}():
    return await llm_svc.get_engine_status()

@app.post("/api/{proto}/engine/mode")
async def set_engine_mode_{proto}(payload: dict):
    mode = payload.get("mode", "auto")
    return await llm_svc.set_engine_mode(mode)
'''
        if f"/api/{proto}/engine/status" not in content:
            content += "\n" + endpoints
            with open(main_path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Added models and engine endpoints to {agent_dir}")

print("Leftover agents updated successfully.")
