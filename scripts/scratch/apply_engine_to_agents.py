import os
import shutil
import re

AGENTS = [
    ("spi-ai-agent", "spi"),
    ("i2c-ai-agent", "i2c"),
    ("can-ai-agent", "can"),
    ("gpio-ai-agent", "gpio"),
    ("ethernet-ai-agent", "ethernet"),
    ("usb-ai-agent", "usb"),
    ("pcie-ai-agent", "pcie"),
    ("emmc-ai-agent", "emmc"),
    ("hdmi-ai-agent", "hdmi"),
    ("edp-ai-agent", "edp"),
    ("tft-ai-agent", "tft"),
]

SOURCE_LLM_FILE = r"f:\office\main_project\uart-ai-agent\backend\llm_service.py"

with open(SOURCE_LLM_FILE, "r", encoding="utf-8") as f:
    llm_code = f.read()

for agent_dir, proto in AGENTS:
    agent_backend = os.path.join(r"f:\office\main_project", agent_dir, "backend")
    if not os.path.isdir(agent_backend):
        print(f"Skipping {agent_dir}, folder not found")
        continue

    # 1. Update llm_service.py
    target_llm_path = os.path.join(agent_backend, "llm_service.py")
    with open(target_llm_path, "w", encoding="utf-8") as f:
        f.write(llm_code)
    print(f"Updated llm_service.py for {agent_dir}")

    # 2. Update main.py with engine endpoints
    main_py_path = os.path.join(agent_backend, "main.py")
    if os.path.exists(main_py_path):
        with open(main_py_path, "r", encoding="utf-8") as f:
            main_content = f.read()

        if f"/api/{proto}/engine/status" not in main_content:
            target_pattern = f'@app.post("/api/{proto}/models/select")'
            if target_pattern in main_content:
                # Find end of select_model function
                replacement = f'''@app.get("/api/{proto}/engine/status")
async def get_engine_status_{proto}():
    return await llm_svc.get_engine_status()

@app.post("/api/{proto}/engine/mode")
async def set_engine_mode_{proto}(payload: dict):
    mode = payload.get("mode", "auto")
    return await llm_svc.set_engine_mode(mode)
'''
                # Insert after models/select endpoint
                match = re.search(r'(@app\.post\("/api/' + proto + r'/models/select"\)[\s\S]*?return \{"status": "success", "active": llm_svc\.model\})', main_content)
                if match:
                    orig_block = match.group(1)
                    new_block = orig_block + "\n\n" + replacement
                    main_content = main_content.replace(orig_block, new_block, 1)
                    with open(main_py_path, "w", encoding="utf-8") as f:
                        f.write(main_content)
                    print(f"Added engine endpoints to {agent_dir}/backend/main.py")
                else:
                    print(f"Could not find regex match for {proto} select_model")
            else:
                print(f"Could not find {target_pattern} in {agent_dir}/backend/main.py")

print("All agent updates completed successfully!")
