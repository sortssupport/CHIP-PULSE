# CHIP-PULSE

**MCU BSP/IP AI Validation Platform** — an AI-assisted validation, test generation, and hardware-in-the-loop (HIL) platform for microcontroller Board Support Packages (BSP) and IP blocks.

## Project Structure

- `backend/` — FastAPI/Uvicorn backend services, multi-agent orchestration (`agents/`), LLM integration (`core/llm_service.py`), test generation (`test_generator_core.py`), CI runner (`ci_runner.py`), and knowledge base (`knowledge_base/`).
- `frontend/` — Vite-based web UI and Electron desktop wrapper (`electron/`, `src/`).
- `firmware/` — Target MCU firmware assets.
- `tests/` — Validation and test suites.
- `scripts/` — Utility and automation scripts.
- `packaging/` — Desktop/application packaging configuration.
- `docs/` — Project documentation.

## Getting Started (Windows)

1. **Setup environment:**
   ```bat
   setup_environment.bat
   ```
   Or install Python dependencies manually:
   ```bat
   pip install -r requirements.txt
   ```
   And frontend dependencies:
   ```bat
   cd frontend
   npm install
   ```

2. **Launch the platform:**
   ```bat
   Start_MCU_Platform.bat
   ```
   To stop the platform:
   ```bat
   Stop_MCU_Platform.bat
   ```

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic, WebSockets, PySerial, PyOCD, `python-can`, `aiosqlite`, Groq
- **Frontend:** Vite, Electron, Node.js
