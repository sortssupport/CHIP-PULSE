"""Unified Multi-Agent Backend Supervisor.

Runs all 13 AI Agent FastAPI microservices concurrently on assigned ports 8000-8012.
Self-contained: runs in-process or via standalone supervisor.
"""

import os
import sys
import time
import subprocess
import signal

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))

AGENTS = [
    {"name": "UART Agent", "dir": "uart-ai-agent", "port": 8000},
    {"name": "SPI Agent", "dir": "spi-ai-agent", "port": 8001},
    {"name": "I2C Agent", "dir": "i2c-ai-agent", "port": 8002},
    {"name": "CAN Agent", "dir": "can-ai-agent", "port": 8003},
    {"name": "GPIO Agent", "dir": "gpio-ai-agent", "port": 8004},
    {"name": "Ethernet Agent", "dir": "ethernet-ai-agent", "port": 8005},
    {"name": "USB Agent", "dir": "usb-ai-agent", "port": 8006},
    {"name": "PCIe Agent", "dir": "pcie-ai-agent", "port": 8007},
    {"name": "eMMC Agent", "dir": "emmc-ai-agent", "port": 8008},
    {"name": "HDMI Agent", "dir": "hdmi-ai-agent", "port": 8009},
    {"name": "EDP Agent", "dir": "edp-ai-agent", "port": 8010},
    {"name": "TFT Agent", "dir": "tft-ai-agent", "port": 8011},
    {"name": "Flasher Agent", "dir": "flasher-ai-agent", "port": 8012},
]

processes = []
is_running = True

def shutdown(sig=None, frame=None):
    global is_running
    is_running = False
    print("\n[SUPERVISOR] Shutting down all agent microservices...")
    try:
        import urllib.request
        req = urllib.request.Request("http://127.0.0.1:8012/api/flasher/shutdown", data=b"", method="POST")
        with urllib.request.urlopen(req, timeout=0.9):
            pass
    except Exception:
        pass
    for name, p in processes:
        try:
            p.terminate()
            p.wait(timeout=1)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
    sys.exit(0)

def main():
    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    mode = "real"
    if "--simulation" in sys.argv:
        mode = "simulation"

    # Find Python executable
    py_exe = sys.executable
    if getattr(sys, 'frozen', False):
        # In PyInstaller, find base python or run bundled interpreter
        py_exe = sys.executable

    print("=" * 65)
    print(f"  LAUNCHING ALL 13 AGENT MICROSERVICES (MODE: {mode.upper()})")
    print("=" * 65)

    try:
        from shared.agent_helpers import ensure_ollama_running
        ensure_ollama_running(wait_seconds=2.5)
    except Exception:
        pass

    for agent in AGENTS:
        agent_dir = os.path.join(ROOT_DIR, "agents", agent["dir"], "backend")
        if not os.path.exists(agent_dir):
            agent_dir = os.path.join(ROOT_DIR, agent["dir"], "backend")
        main_py = os.path.join(agent_dir, "main.py")
        if not os.path.exists(main_py):
            print(f"[SKIP] {agent['name']}: {main_py} not found")
            continue

        cmd = [sys.executable, "main.py", "--mode", mode, "--port", str(agent["port"])]
        startupinfo = None
        if sys.platform == "win32":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 0

        try:
            p = subprocess.Popen(
                cmd,
                cwd=agent_dir,
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            processes.append((agent["name"], p))
            print(f"[OK] Started {agent['name']:<18} on Port {agent['port']}")
        except Exception as e:
            print(f"[FAIL] Error starting {agent['name']}: {e}")

    print("=" * 65)
    print("All backend microservices running. Supervisor waiting...")
    print("=" * 65)

    while is_running:
        time.sleep(1)

if __name__ == "__main__":
    main()
