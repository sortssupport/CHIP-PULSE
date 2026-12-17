import os
import re

AGENTS = [
    ("uart-ai-agent", "UART"),
    ("spi-ai-agent",  "SPI"),
    ("i2c-ai-agent",  "I2C"),
    ("can-ai-agent",  "CAN"),
    ("gpio-ai-agent", "GPIO"),
]

for agent_folder, proto in AGENTS:
    main_path = os.path.join(r"f:\office\main_project\backend\agents", agent_folder, "backend", "main.py")
    if not os.path.exists(main_path):
        main_path = os.path.join(r"f:\office\main_project", agent_folder, "backend", "main.py")
    if not os.path.exists(main_path):
        print(f"Skipping {agent_folder} (not found)")
        continue

    with open(main_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Ensure state store reset is at start of run_full_pipeline
    if "_pipeline_state_store = {" not in content:
        content = re.sub(
            r"(async def run_full_pipeline\([^)]*\):[\s\S]*?self\.is_running = True)",
            """\\1
        global _pipeline_state_store
        _pipeline_state_store = {
            "planning": {},
            "execution": {},
            "evaluation": {},
            "results": {},
            "pipeline": {}
        }""",
            content
        )

    # 2. Fix finally block in execution to ALWAYS emit done inside finally
    old_finally_pattern = r"(finally:\s*executor\.disconnect\(\)\s*)(# Mark execution cards as done[\s\S]*?await self\._emit\(\"execution\", \"monitor\", \"done\", \{[^}]*\}\))"
    match = re.search(old_finally_pattern, content)
    if match:
        full_old = match.group(0)
        emits_block = match.group(2)
        indented_emits = "\n".join("    " + line for line in emits_block.splitlines())
        
        new_finally = f"""finally:
                try:
                    executor.disconnect()
                except Exception:
                    pass
{indented_emits}"""
        content = content.replace(full_old, new_finally)
        print(f"[{proto}] Moved execution done emits inside finally!")

    # 3. Add test-cases endpoint if not present
    p_lower = proto.lower()
    endpoint_code = f'''
@app.get("/api/{p_lower}/test-cases")
async def get_test_cases_{p_lower}():
    """Return all generated test cases for this peripheral."""
    tc = _pipeline_state_store.get("planning", dict()).get("test_generation", dict()).get("data", dict()).get("test_cases", [])
    return {{"test_cases": tc, "total": len(tc), "status": "ok"}}
'''
    if f"/api/{p_lower}/test-cases" not in content:
        if 'if __name__ == "__main__":' in content:
            content = content.replace('if __name__ == "__main__":', endpoint_code + '\nif __name__ == "__main__":')
        else:
            content += endpoint_code
        print(f"[{proto}] Added /api/{p_lower}/test-cases endpoint!")

    with open(main_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Successfully patched {agent_folder}/backend/main.py")

print("All agent backends patched!")
