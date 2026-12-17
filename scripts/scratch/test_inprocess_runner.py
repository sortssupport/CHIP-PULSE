import os
import sys
import threading
import time
import uvicorn
import importlib

ROOT_DIR = r"f:\office\main_project"

AGENTS = [
    ("uart-ai-agent", 8000, "uart"),
    ("spi-ai-agent", 8001, "spi"),
    ("i2c-ai-agent", 8002, "i2c"),
    ("can-ai-agent", 8003, "can"),
    ("gpio-ai-agent", 8004, "gpio"),
    ("ethernet-ai-agent", 8005, "ethernet"),
    ("usb-ai-agent", 8006, "usb"),
    ("pcie-ai-agent", 8007, "pcie"),
    ("emmc-ai-agent", 8008, "emmc"),
    ("hdmi-ai-agent", 8009, "hdmi"),
    ("edp-ai-agent", 8010, "edp"),
    ("tft-ai-agent", 8011, "tft"),
    ("flasher-ai-agent", 8012, "flasher"),
]

def load_and_run_agent(agent_dir, port):
    backend_path = os.path.join(ROOT_DIR, agent_dir, "backend")
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)
    
    # Switch working dir for relative paths (uploads, prompts, db)
    os.chdir(backend_path)
    
    try:
        main_mod = importlib.import_module(f"{agent_dir.replace('-', '_')}_main") if False else None
        # Load main.py as a module
        import importlib.util
        spec = importlib.util.spec_from_file_location("main", os.path.join(backend_path, "main.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        app = getattr(mod, "app")
        
        config = uvicorn.Config(app=app, host="127.0.0.1", port=port, log_level="error")
        server = uvicorn.Server(config)
        print(f"[OK] Starting {agent_dir} on port {port}")
        server.run()
    except Exception as e:
        print(f"[FAIL] Failed to run {agent_dir}: {e}")

print("Testing loading 2 agents (UART and Flasher)...")
t1 = threading.Thread(target=load_and_run_agent, args=("uart-ai-agent", 8000), daemon=True)
t2 = threading.Thread(target=load_and_run_agent, args=("flasher-ai-agent", 8012), daemon=True)
t1.start()
t2.start()
time.sleep(3)
print("Checking ports 8000 and 8012...")
import socket
print("8000 open:", socket.socket().connect_ex(('127.0.0.1', 8000)) == 0)
print("8012 open:", socket.socket().connect_ex(('127.0.0.1', 8012)) == 0)
