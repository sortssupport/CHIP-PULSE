"""Master Launcher Script for AI-Driven BSP Driver Validation Agents.

Launches all peripheral AI agent backends concurrently on their assigned ports.
Supports both Simulation Mode and Real Board Connected Mode.
"""

import argparse
import os
import subprocess
import sys
import time

# Ensure UTF-8 output formatting on Windows console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def _load_dotenv():
    """Load KEY=VALUE pairs from the project .env into os.environ (child agents inherit them).

    Explicitly set environment variables always win over the file.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    for env_file in (os.path.join(here, ".env"), os.path.join(os.path.dirname(here), ".env")):
        if not os.path.isfile(env_file):
            continue
        with open(env_file, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                if key and key not in os.environ:
                    os.environ[key] = value.strip().strip('"').strip("'")
        break


_load_dotenv()

AGENTS = [
    {"name": "Flasher Agent", "dir": "flasher-ai-agent", "port": 8012},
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
    {"name": "ADC Agent", "dir": "adc-ai-agent", "port": 8013},
    {"name": "DAC Agent", "dir": "dac-ai-agent", "port": 8014},
    {"name": "PWM Agent", "dir": "pwm-ai-agent", "port": 8015},
]

def main():
    parser = argparse.ArgumentParser(description="Master Launcher for AI Driver Validation Agents")
    parser.add_argument("--mode", default="real", choices=["real"], help="Default operational mode: real (board connected)")
    args = parser.parse_args()

    root_dir = os.path.dirname(os.path.abspath(__file__))
    processes = []

    print("=" * 65)
    print(f"  LAUNCHING ALL AGENTS IN [{args.mode.upper()}] MODE")
    print("=" * 65)

    try:
        from shared.agent_helpers import ensure_ollama_running
        if ensure_ollama_running(wait_seconds=2.5):
            print("[OK] Local AI Engine (Ollama) is active on 127.0.0.1:11434.")
        else:
            print("[INFO] Local AI (Ollama) not active — using Cloud/Rule fallback until Ollama is started.")
    except Exception:
        pass

    # ── Kill any stale mcu_backend.exe or other processes blocking agent ports ──
    print("Checking for port conflicts (8000-8015)...")
    import socket
    blocked = []
    for agent in AGENTS:
        port = agent["port"]
        s = socket.socket()
        s.settimeout(0.3)
        result = s.connect_ex(("127.0.0.1", port))
        s.close()
        if result == 0:
            blocked.append(port)
    if blocked:
        print(f"[WARN] Ports in use: {blocked}. Terminating conflicting processes...")
        try:
            from shared.agent_helpers import hidden_subprocess_kwargs, run_hidden_subprocess
            hk = hidden_subprocess_kwargs()
            for port in blocked:
                run_hidden_subprocess(
                    ["powershell", "-NoProfile", "-Command",
                     f"(Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue).OwningProcess | ForEach-Object {{ taskkill /F /PID $_ }}"],
                    capture_output=True, timeout=5
                )
        except Exception as e:
            hk = {}
            print(f"[WARN] Could not auto-kill conflicting processes: {e}")
        time.sleep(1)
        print("[OK] Port conflict resolution done.")

    try:
        from shared.agent_helpers import hidden_subprocess_kwargs
        _spawn_hk = hidden_subprocess_kwargs()
    except Exception:
        _spawn_hk = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}

    for agent in AGENTS:

        agent_dir = os.path.join(root_dir, "agents", agent["dir"], "backend")
        if not os.path.exists(agent_dir):
            agent_dir = os.path.join(root_dir, agent["dir"], "backend")
        main_py = os.path.join(agent_dir, "main.py")
        
        if not os.path.exists(main_py):
            print(f"[SKIP] {agent['name']}: {main_py} not found.")
            continue

        cmd = [sys.executable, "main.py", "--mode", args.mode, "--port", str(agent["port"])]
        
        try:
            p = subprocess.Popen(cmd, cwd=agent_dir, **_spawn_hk)
            processes.append((agent["name"], agent["port"], p))
            print(f"[OK] Launched {agent['name']:<18} on http://localhost:{agent['port']}")
        except Exception as e:
            print(f"[FAIL] Failed to start {agent['name']}: {e}")

    print("=" * 65)
    print(f"[SUCCESS] {len(processes)} Agents are now active in background!")
    print("[INFO] Open the dashboard UI and click any agent to interact.")
    print("Press Ctrl+C to terminate all background agents.")
    print("=" * 65)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping all agents...")
        try:
            import urllib.request
            req = urllib.request.Request("http://127.0.0.1:8012/api/flasher/shutdown", data=b"", method="POST")
            with urllib.request.urlopen(req, timeout=0.9):
                pass
        except Exception:
            pass
        for name, port, p in processes:
            p.terminate()
        print("All agents stopped successfully.")

if __name__ == "__main__":
    main()
