"""Desktop Launcher and Native Window Supervisor for MCU BSP Validation Platform.

Launches all 13 AI Agent Microservices + Embedded Web Server + Native Application Window (PyWebView).
Handles automatic graceful shutdown when the application window is closed.
"""

import os
import sys
import time
import socket
import subprocess
import threading
import signal
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(ROOT_DIR)
DASHBOARD_DIR = os.path.join(PROJECT_ROOT, "frontend") if os.path.exists(os.path.join(PROJECT_ROOT, "frontend")) else os.path.join(ROOT_DIR, "mcu-validation-dashboard")
DASHBOARD_DIST = os.path.join(DASHBOARD_DIR, "dist")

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

running_processes = []
is_shutting_down = False

class SPAHandler(SimpleHTTPRequestHandler):
    """Serve Single Page Application (SPA) - redirect all 404s to index.html."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DASHBOARD_DIST, **kwargs)

    def do_GET(self):
        path = self.translate_path(self.path)
        if not os.path.exists(path):
            self.path = "/index.html"
        return super().do_GET()

    def log_message(self, format, *args):
        pass

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(('127.0.0.1', port)) == 0

def start_dashboard_server(port=5173):
    """Starts local static web server to host the built React dashboard."""
    web_port = port
    while is_port_in_use(web_port):
        web_port += 1

    server = ThreadingHTTPServer(('127.0.0.1', web_port), SPAHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    return server, web_port

def launch_agents(mode="real"):
    """Spawns all 13 AI Agent microservices."""
    print("=" * 70)
    print(f"  STARTING MCU BSP VALIDATION PLATFORM [{mode.upper()} MODE]")
    print("=" * 70)

    for agent in AGENTS:
        agent_dir = os.path.join(ROOT_DIR, "agents", agent["dir"], "backend")
        if not os.path.exists(agent_dir):
            agent_dir = os.path.join(ROOT_DIR, agent["dir"], "backend")
        main_py = os.path.join(agent_dir, "main.py")

        if not os.path.exists(main_py):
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
            running_processes.append((agent["name"], agent["port"], p))
            print(f"[OK] Started {agent['name']:<18} on Port {agent['port']}")
        except Exception as e:
            print(f"[FAIL] Error starting {agent['name']}: {e}")

def shutdown():
    """Cleanly stops probe watchers and terminates all child processes."""
    global is_shutting_down
    if is_shutting_down:
        return
    is_shutting_down = True

    print("\n" + "=" * 70)
    print("  CLOSING APPLICATION & STOPPING ALL SERVICES...")
    print("=" * 70)

    try:
        import urllib.request
        req = urllib.request.Request("http://127.0.0.1:8012/api/flasher/shutdown", data=b"", method="POST")
        with urllib.request.urlopen(req, timeout=0.9):
            pass
    except Exception:
        pass

    for name, port, p in running_processes:
        try:
            p.terminate()
            p.wait(timeout=1.5)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass

    print("[SUCCESS] All microservices stopped cleanly.")

def signal_handler(sig, frame):
    shutdown()
    sys.exit(0)

def main():
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    mode = "real"
    if "--simulation" in sys.argv:
        mode = "simulation"

    # 1. Launch all 13 backend agent microservices
    launch_agents(mode=mode)

    # 2. Ensure built dashboard assets exist
    if not os.path.exists(os.path.join(DASHBOARD_DIST, "index.html")):
        print("\n[INFO] Building frontend assets...")
        _hk = {}
        if sys.platform == "win32":
            _hk = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
        subprocess.run(["npm", "run", "build"], cwd=DASHBOARD_DIR, shell=True, **_hk)

    # 3. Start local embedded dashboard server
    server, web_port = start_dashboard_server(5173)
    app_url = f"http://localhost:{web_port}"
    print(f"\n[DASHBOARD READY] {app_url}")
    print("=" * 70)
    print("Launching Native Desktop Application Window...")
    print("=" * 70)

    # 4. Open Native Desktop Window using PyWebView (WebView2)
    try:
        import webview

        window = webview.create_window(
            title="MCU BSP/IP Validation Platform",
            url=app_url,
            width=1440,
            height=920,
            min_size=(1024, 700),
            background_color="#0f172a",
            easy_drag=True,
            confirm_close=False,
            text_select=True
        )

        # webview.start() blocks until the native window is closed by user
        webview.start(gui="edgechromium", debug=False)
    except Exception as e:
        print(f"[NOTE] Native window error ({e}), falling back to browser...")
        import webbrowser
        time.sleep(1)
        webbrowser.open(app_url)
        try:
            while not is_shutting_down:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    finally:
        shutdown()

if __name__ == "__main__":
    main()
