# Ethernet AI Validation Agent

A full-stack AI-powered Ethernet BSP testing and validation engine with a 4-stage pipeline architecture.

## Architecture

```
[AI Brain] → [Test Planning] → [Test Execution] → [Test Evaluation] → [Test Results] → [Knowledge Base]
                                        ↑ Continuous Learning & Improvement ↑
```

## Prerequisites

### 1. Install Ollama (Local LLM)
```bash
# Windows: Download from https://ollama.com/download
# Linux:
curl -fsSL https://ollama.com/install.sh | sh
```

### 2. Pull the recommended model
```bash
ollama pull qwen2.5-coder:7b
# Alternative: ollama pull llama3.1
```

### 3. Install Python dependencies
```bash
cd ethernet-ai-agent/backend
pip install -r requirements.txt
```

### 4. Install frontend dependencies (if not already done)
```bash
cd mcu-validation-dashboard
npm install
```

## Running

### Terminal 1: Start the backend
```bash
cd ethernet-ai-agent/backend

# Simulation mode (no real hardware required):
python main.py --mode simulation

# Real MCU mode (requires connected Ethernet device):
python main.py --mode real
```

### Terminal 2: Start the frontend
```bash
cd mcu-validation-dashboard
npm run dev
```

### Open the dashboard
Navigate to `http://localhost:5173`, find the **Ethernet Agent** card, and click **Run**.

## Configuration

All settings are in `backend/config.yaml`:
- **Ollama**: host, model name, timeout
- **Serial**: baud rate list, probe timeout, default baud
- **Execution**: mode, test timeout
- **Knowledge Base**: SQLite DB path
- **Learning**: auto-promote confidence threshold

## MCU Profiles

Add new MCU profiles to `backend/mcu_profiles.json`. The agent will also auto-detect MCU identity from boot banners and USB VID/PID.

## Project Structure

```
ethernet-ai-agent/
  backend/
    main.py                    # FastAPI app + WebSocket + REST
    config.yaml                # All configuration
    serial_discovery.py        # Port enumeration + baud detection
    llm_service.py             # Ollama wrapper + 8 LLM skills
    rule_engine.py             # Deterministic fallback
    ethernet_executor.py           # Real + simulation test runner
    learning_loop.py           # Continuous improvement
    mcu_profiles.json          # MCU database
    knowledge_base/
      db.py                    # SQLite CRUD
      models.py                # Data models
    prompts/                   # LLM prompt templates
    scenarios/                 # Simulation scenario files
    tests/                     # Unit + integration tests
  README.md
  requirements.txt
```
