"""Unified Multi-Agent Backend for MCU BSP Validation Platform.

Runs all 13 AI Agent FastAPI servers (ports 8000-8012) inside a single process.
Pre-loads all modules sequentially to eliminate threading race conditions.
Full logging to %TEMP%/mcu_backend.log for debugging.
"""

import sys
import os
import time
import threading
import traceback
import importlib.util
import logging
import uvicorn
from fastapi import FastAPI

# Suppress repetitive hardware probe polling logs from PyOCD and board detector
logging.getLogger("pyocd").setLevel(logging.WARNING)
logging.getLogger("flasher_agent.board_detector").setLevel(logging.WARNING)

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ─── CRITICAL: Fix libusb PATH & PyUSB Backend for Standalone Binary ─────────
# When running as a frozen .exe or standalone script, libusb-1.0.dll is inside _internal.
# On Python 3.8+ (Windows), os.add_dll_directory() MUST be called or ctypes / C extensions
# will fail to load DLLs from PATH. We also monkey-patch libusb_package and pre-bind PyUSB.
def _setup_libusb()

try:
    from shared.agent_helpers import patch_third_party_hidden_subprocesses
    patch_third_party_hidden_subprocesses()
except Exception:
    pass:
    if sys.platform != "win32":
        return
    import ctypes
    from pathlib import Path

    candidate_roots = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate_roots.extend([
            meipass,
            os.path.join(meipass, "_internal"),
            os.path.join(meipass, "libusb_package"),
            os.path.join(meipass, "_internal", "libusb_package"),
        ])

    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    candidate_roots.extend([
        exe_dir,
        os.path.join(exe_dir, "_internal"),
        os.path.join(exe_dir, "libusb_package"),
        os.path.join(exe_dir, "_internal", "libusb_package"),
        os.path.join(exe_dir, "mcu_backend"),
        os.path.join(exe_dir, "mcu_backend", "_internal"),
        os.path.join(exe_dir, "mcu_backend", "_internal", "libusb_package"),
    ])

    here = os.path.dirname(os.path.abspath(__file__))
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidate_roots.extend([
        here,
        os.path.join(here, "dist", "mcu_backend"),
        os.path.join(here, "dist", "mcu_backend", "_internal"),
        os.path.join(here, "dist", "mcu_backend", "_internal", "libusb_package"),
    ])
    if local_app:
        installed_backend = os.path.join(local_app, "Programs", "MCU BSP Validation Platform", "mcu_backend")
        candidate_roots.extend([
            installed_backend,
            os.path.join(installed_backend, "_internal"),
            os.path.join(installed_backend, "_internal", "libusb_package"),
        ])

    found_dll = None
    for d in candidate_roots:
        if os.path.isdir(d):
            try:
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(d)
            except Exception:
                pass
            if d not in os.environ.get("PATH", ""):
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            
            dll_candidate = os.path.join(d, "libusb-1.0.dll")
            if not found_dll and os.path.isfile(dll_candidate):
                found_dll = dll_candidate

    if not found_dll:
        try:
            import libusb_package
            pkg_dll = libusb_package.find_library("libusb-1.0")
            if pkg_dll and os.path.isfile(pkg_dll):
                found_dll = pkg_dll
                pkg_dir = os.path.dirname(pkg_dll)
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(pkg_dir)
                if pkg_dir not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = pkg_dir + os.pathsep + os.environ.get("PATH", "")
        except Exception:
            pass

    if found_dll and os.path.isfile(found_dll):
        try:
            ctypes.cdll.LoadLibrary(found_dll)
        except Exception:
            pass

        try:
            import libusb_package
            libusb_package.get_library_path = lambda: Path(found_dll)
            libusb_package.find_library = lambda candidate="libusb-1.0": found_dll
        except Exception:
            pass

        try:
            import usb.backend.libusb1
            be = usb.backend.libusb1.get_backend(find_library=lambda x: found_dll)
            if be:
                import libusb_package
                libusb_package.get_libusb1_backend = lambda: be
        except Exception:
            pass

_setup_libusb()

try:
    from shared.agent_helpers import patch_third_party_hidden_subprocesses
    patch_third_party_hidden_subprocesses()
except Exception:
    pass


# ─── 1. Setup Persistent Debug Logging ────────────────────────────────────────
LOG_FILE = os.path.join(os.environ.get("TEMP", "C:\\Temp"), "mcu_backend.log")

def log(msg: str):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] [BACKEND] {msg}"
    print(formatted)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(formatted + "\n")
    except Exception:
        pass

log("=" * 65)
log("MCU BSP Validation Platform - Unified Multi-Agent Backend Starting...")
log(f"Python: {sys.version}")
log(f"Executable: {sys.executable}")
log(f"Frozen: {getattr(sys, 'frozen', False)}")
if getattr(sys, "frozen", False):
    log(f"_MEIPASS: {getattr(sys, '_MEIPASS', 'N/A')}")
    log(f"PATH[:200]: {os.environ.get('PATH', '')[:200]}")

# ─── 2. Resolve Root Application Directory ────────────────────────────────────
def resolve_root_dir():
    env_dir = os.environ.get("MCU_PLATFORM_BACKEND_DIR", "").strip()
    raw_candidates = []
    if env_dir:
        raw_candidates.append(env_dir)
    raw_candidates.extend([
        os.getcwd(),
        os.path.dirname(os.getcwd()),
    ])
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    raw_candidates.extend([
        base_dir,
        os.path.dirname(base_dir),
        os.path.dirname(os.path.dirname(base_dir)),
    ])

    expanded = []
    for c in raw_candidates:
        if not c:
            continue
        expanded.append(c)
        expanded.append(os.path.join(c, "backend"))

    for c in expanded:
        if os.path.exists(os.path.join(c, "agents", "flasher-ai-agent")) or \
           os.path.exists(os.path.join(c, "flasher-ai-agent")):
            return os.path.abspath(c)

    return os.path.abspath(base_dir)

ROOT_DIR = resolve_root_dir()
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
log(f"Resolved ROOT_DIR: {ROOT_DIR}")

def _load_dotenv_files():
    """Populate os.environ from .env in app root or backend root without overriding explicit env vars."""
    env_candidates = [
        os.path.join(ROOT_DIR, ".env"),
        os.path.join(os.path.dirname(ROOT_DIR), ".env"),
    ]
    for env_file in env_candidates:
        if not os.path.isfile(env_file):
            continue
        try:
            with open(env_file, "r", encoding="utf-8", errors="ignore") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k and k not in os.environ:
                        os.environ[k] = v
            log(f"Loaded environment config from: {env_file}")
            break
        except Exception as exc:
            log(f"[WARN] Failed reading {env_file}: {exc}")

_load_dotenv_files()

# Headless CI Regression Runner (--headless-ci)
if "--headless-ci" in sys.argv:
    import ci_runner
    sys.exit(ci_runner.main(sys.argv[1:]))

# CLI Standalone Board Detection Test
if "--test-board" in sys.argv:
    log("Running standalone board detection test (--test-board)...")
    flasher_backend = os.path.join(ROOT_DIR, "agents", "flasher-ai-agent", "backend")
    if not os.path.exists(flasher_backend):
        flasher_backend = os.path.join(ROOT_DIR, "flasher-ai-agent", "backend")
    bd_file = os.path.join(flasher_backend, "board_detector.py")
    if os.path.exists(bd_file):
        log(f"Loading live board_detector from: {bd_file}")
        spec = importlib.util.spec_from_file_location("board_detector", bd_file)
        board_detector = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(board_detector)
    else:
        if flasher_backend not in sys.path:
            sys.path.insert(0, flasher_backend)
        import board_detector
    res = board_detector.scan_connected_board(mode="real", force=True)
    print("\n=== BOARD DETECTION RESULT ===")
    import json
    print(json.dumps(res, indent=2))
    print("=== END BOARD DETECTION RESULT ===\n")
    sys.exit(0)

# Safeguard: if invoked with a .py script (e.g. from an old child process invocation), exit cleanly immediately
if len(sys.argv) > 1 and sys.argv[1].endswith(".py"):
    log(f"Ignoring script execution invocation in frozen backend: {sys.argv}")
    sys.exit(0)

# Set default mode — Simulation mode is completely disabled
MODE = "real"
log("Operational Mode: REAL HARDWARE ONLY (Simulation Mode Disabled)")

try:
    from shared.agent_helpers import ensure_ollama_running
    if ensure_ollama_running(wait_seconds=2.5):
        log("[OK] Local AI Engine (Ollama) active on 127.0.0.1:11434")
except Exception as _ol_err:
    log(f"[INFO] Ollama auto-start skipped: {_ol_err}")


# ─── 3. Define All 16 AI Agent Microservices ──────────────────────────────────
AGENT_CONFIGS = [
    ("flasher-ai-agent", 8012),
    ("uart-ai-agent", 8000),
    ("spi-ai-agent", 8001),
    ("i2c-ai-agent", 8002),
    ("can-ai-agent", 8003),
    ("gpio-ai-agent", 8004),
    ("ethernet-ai-agent", 8005),
    ("usb-ai-agent", 8006),
    ("pcie-ai-agent", 8007),
    ("emmc-ai-agent", 8008),
    ("hdmi-ai-agent", 8009),
    ("edp-ai-agent", 8010),
    ("tft-ai-agent", 8011),
    ("adc-ai-agent", 8013),
    ("dac-ai-agent", 8014),
    ("pwm-ai-agent", 8015),
]

loaded_apps = []

# Modules that must ALWAYS be loaded fresh from filesystem .py files
# (not from frozen bytecode cache in the PyInstaller binary)
AGENT_LOCAL_MODULES = [
    "board_detector", "universal_flasher", "test_compiler", "ai_rca_service", "ide_service",
    "ai_board_identifier",
    "universal_doc_parser", "llm_service", "rule_engine", "serial_discovery", "learning_loop",
    "spi_discovery", "uart_executor", "spi_executor", "i2c_executor",
    "can_executor", "gpio_executor", "ethernet_executor", "usb_executor",
    "pcie_executor", "emmc_executor", "hdmi_executor", "edp_executor", "tft_executor",
    "adc_executor", "dac_executor", "pwm_executor", "knowledge_base"
]

threads = []

# ─── 4. Launch Uvicorn Server Function ────────────────────────────────────────
def run_server(dir_name: str, port: int, app: FastAPI):
    try:
        config = uvicorn.Config(
            app=app,
            host="0.0.0.0",
            port=port,
            log_level="warning",
            access_log=False
        )
        server = uvicorn.Server(config)
        log(f"[RUNNING] {dir_name:<18} listening on http://127.0.0.1:{port} (0.0.0.0)")
        server.run()
    except Exception as e:
        log(f"[SERVER CRASH] {dir_name} on Port {port}: {e}\n{traceback.format_exc()}")

# ─── 5. Pre-Load & Launch Modules Sequentially (Prevents Threading Race Conditions) ────
log(f"Pre-loading and launching all {len(AGENT_CONFIGS)} FastAPI Agent modules...")
for dir_name, port in AGENT_CONFIGS:
    backend_path = os.path.join(ROOT_DIR, "agents", dir_name, "backend")
    if not os.path.exists(backend_path):
        backend_path = os.path.join(ROOT_DIR, dir_name, "backend")
    main_file = os.path.join(backend_path, "main.py")

    if not os.path.exists(main_file):
        log(f"[WARN] {dir_name}: main.py not found at {main_file}")
        continue

    try:
        # Prepend agent backend to sys.path so local .py files take priority
        if backend_path not in sys.path:
            sys.path.insert(0, backend_path)

        # Purge any stale cached module entries so we always load fresh from disk
        for mod_name in list(sys.modules.keys()):
            base = mod_name.split(".")[0]
            if base in AGENT_LOCAL_MODULES:
                del sys.modules[mod_name]

        orig_cwd = os.getcwd()
        os.chdir(backend_path)
        try:
            spec = importlib.util.spec_from_file_location(f"agent_module_{port}", main_file)
            mod = importlib.util.module_from_spec(spec)
            sys.argv = ["main.py", "--mode", MODE, "--port", str(port)]
            spec.loader.exec_module(mod)
        finally:
            os.chdir(orig_cwd)

        app_instance = getattr(mod, "app", None)
        if app_instance:
            loaded_apps.append((dir_name, port, app_instance))
            log(f"[PRELOADED] {dir_name:<18} -> Port {port}")
            # Start Uvicorn HTTP server immediately so port is open in <3 seconds
            t = threading.Thread(target=run_server, args=(dir_name, port, app_instance), daemon=True)
            t.start()
            threads.append(t)
        else:
            log(f"[FAIL] {dir_name}: app instance not found in module")
    except Exception as e:
        log(f"[ERROR] Failed to load {dir_name}: {e}\n{traceback.format_exc()}")

log(f"Successfully started {len(threads)} / {len(AGENT_CONFIGS)} agent servers.")

if len(threads) == 0:
    log("[FATAL] 0 agent servers started. Check ROOT_DIR and backend/agents folder.")
    sys.exit(1)

def main():
    log("=" * 65)
    log(f"[SUCCESS] All {len(threads)} AI agent microservices active and listening!")
    log("=" * 65)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log("Backend shutting down cleanly.")
        sys.exit(0)

if __name__ == "__main__":
    main()
