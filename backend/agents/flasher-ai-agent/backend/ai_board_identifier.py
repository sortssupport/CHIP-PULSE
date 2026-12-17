"""AI-Powered Hardware & MCU Identification Engine via Groq LLM.

When an unknown microcontroller (unlisted SWD DEV_ID) or unfamiliar development
board (unrecognized USB VID/PID or serial device) is connected, this module queries
Groq LLM (openai/gpt-oss-20b) to dynamically determine:
  • Exact MCU model & silicon family (e.g., STM32F401, STM32L452, etc.)
  • Processor core architecture & max operating frequency
  • Available peripheral IPs (UART, SPI, I2C, CAN, GPIO, USB, Ethernet, etc.)
  • Standard pinout mappings for validation agents
  • Common development board candidates

Results are cached in-memory and persisted to disk (ai_board_cache.json) to ensure
instant, zero-latency subsequent lookups during periodic background polling.
"""

import json
import logging
import os
import re
from typing import Dict, Any, Optional, List
import httpx

logger = logging.getLogger("flasher_agent.ai_board_identifier")

# Resolve root .env for API keys
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ENV_PATH = os.path.join(ROOT_DIR, ".env")
CACHE_FILE = os.path.join(os.path.dirname(__file__), "ai_board_cache.json")

# In-memory caches
_swd_cache: Dict[str, Dict[str, Any]] = {}
_usb_cache: Dict[str, Dict[str, Any]] = {}

PRIMARY_MODEL = "openai/gpt-oss-20b"
FALLBACK_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
OLLAMA_HOST = "http://127.0.0.1:11434"
OLLAMA_MODEL = "qwen3.5:4b"

def _get_groq_key() -> str:
    """Retrieve Groq API key from environment variable or root .env file."""
    key = os.getenv("GROQ_API_KEY", "")
    if not key:
        env_candidates = [
            ENV_PATH,
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".env")),
            os.path.join(os.getcwd(), ".env"),
        ]
        for ep in env_candidates:
            if not os.path.exists(ep):
                continue
            try:
                with open(ep, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("GROQ_API_KEY="):
                            val = line.split("=", 1)[1].strip().strip('"').strip("'")
                            if val and not val.startswith("#"):
                                key = val
                                break
            except Exception as e:
                logger.debug(f"Error reading .env: {e}")
            if key:
                break
    return key or ""


def _load_persistent_cache():
    """Load cached AI identifications from disk."""
    global _swd_cache, _usb_cache
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                _swd_cache = data.get("swd", {})
                _usb_cache = data.get("usb", {})
                logger.info(f"Loaded AI board cache: {len(_swd_cache)} SWD MCUs, {len(_usb_cache)} USB devices")
        except Exception as e:
            logger.debug(f"Could not load AI board cache: {e}")


def _save_persistent_cache():
    """Save updated AI identifications to disk."""
    try:
        data = {
            "swd": _swd_cache,
            "usb": _usb_cache
        }
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        logger.debug(f"Could not save AI board cache: {e}")


# Initialize cache at import time
_load_persistent_cache()


def clear_memory_cache():
    """Clears in-memory caches on force scan."""
    global _swd_cache, _usb_cache
    _swd_cache.clear()
    _usb_cache.clear()
    _load_persistent_cache()


def _clean_json_text(text: str) -> str:
    """Strip markdown code fences and extraneous text before json.loads."""
    text = text.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    match_braces = re.search(r"(\{[\s\S]*\})", text)
    if match_braces:
        return match_braces.group(1).strip()
    return text


def _query_groq_json(prompt: str, system_prompt: str, timeout_s: float = 4.0) -> Optional[Dict[str, Any]]:
    """Sends a synchronous HTTP request to Groq with httpx."""
    api_key = _get_groq_key()
    if not api_key:
        logger.warning("No GROQ_API_KEY available for AI board identification.")
        return None

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MCU-Validation-Platform/2.0"
    }

    models_to_try = [PRIMARY_MODEL] + FALLBACK_MODELS

    for model_name in models_to_try:
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1,
            "max_tokens": 1024
        }
        try:
            with httpx.Client(timeout=timeout_s, headers=headers) as client:
                r = client.post(url, json=payload)
                if r.status_code == 200:
                    data = r.json()
                    content = data["choices"][0]["message"]["content"]
                    clean_content = _clean_json_text(content)
                    return json.loads(clean_content)
                else:
                    logger.warning(f"Groq model {model_name} returned HTTP {r.status_code}: {r.text[:150]}")
        except Exception as e:
            logger.warning(f"Groq request error with {model_name}: {e}")

    return None


def _query_ollama_json(prompt: str, system_prompt: str, timeout_s: float = 6.0) -> Optional[Dict[str, Any]]:
    """Query local Ollama with qwen3.5:4b for board identification."""
    url = f"{OLLAMA_HOST}/api/chat"
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "format": "json",
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 1024
        }
    }
    try:
        with httpx.Client(timeout=timeout_s, trust_env=False) as client:
            r = client.post(url, json=payload)
            if r.status_code == 200:
                data = r.json()
                content = data.get("message", {}).get("content", "")
                clean_content = _clean_json_text(content)
                return json.loads(clean_content)
    except Exception as e:
        logger.debug(f"Ollama local identification notice ({OLLAMA_MODEL}): {e}")
    return None


def identify_swd_mcu(dev_id: int, rev_id: int = 0, flash_kb: int = 0, probe_desc: str = "") -> Optional[Dict[str, Any]]:
    """Identifies an unknown ARM Cortex microcontroller from its DBGMCU IDCODE DEV_ID over SWD."""
    cache_key = f"0x{dev_id:03X}"
    if cache_key in _swd_cache:
        logger.info(f"AI Board Identification [Cache Hit]: DEV_ID={cache_key} -> {_swd_cache[cache_key].get('mcuName')}")
        return _swd_cache[cache_key]

    logger.info(f"AI Board Identification [Querying Groq]: Unknown DEV_ID={cache_key} (REV_ID=0x{rev_id:04X}, Flash={flash_kb}KB, Probe={probe_desc})")

    system_prompt = (
        "You are an embedded silicon engineer and hardware architecture specialist. "
        "You have complete knowledge of ARM Cortex-M microcontrollers (STMicroelectronics STM32, "
        "NXP LPC/Kinetis/i.MX, Microchip SAM, TI, Nordic nRF, GigaDevice GD32, WCH, etc.), "
        "their DBGMCU IDCODE register bits [11:0] (DEV_ID), and default peripheral pinout.\n\n"
        "Return ONLY a valid JSON object matching the requested schema. No markdown fences."
    )

    prompt = f"""Identify the exact microcontroller model corresponding to this ARM SWD register readout:
- DBGMCU DEV_ID: 0x{dev_id:03X} (hexadecimal bits 11:0 of DBGMCU_IDCODE at 0xE0042000)
- Silicon Revision ID (REV_ID): 0x{rev_id:04X}
- Factory Read Flash Size: {flash_kb} KB (if non-zero)
- Debug Probe: {probe_desc or 'ST-Link / CMSIS-DAP'}

Analyze which microcontroller family uses DEV_ID 0x{dev_id:03X} (especially STM32 series if connected to an ST-Link).

Output a JSON object with EXACTLY this structure:
{{
  "mcuName": "Exact model family (e.g. STM32F401xB/xC or STM32L452xx)",
  "boardName": "Common board name (e.g. STM32F401 Black Pill / Nucleo-F401RE)",
  "coreInfo": "Core architecture and clock speed (e.g. Cortex-M4 @ 84MHz)",
  "flashDefault": "Default flash size (e.g. 256KB or 512KB)",
  "detectedIPs": ["UART Agent", "SPI Agent", "I2C Agent", "GPIO Agent", "USB Agent"],
  "pinMap": {{
    "UART Agent": "PA9 (TX), PA10 (RX)",
    "I2C Agent": "PB6 (SCL), PB7 (SDA)",
    "SPI Agent": "PA5 (SCK), PA6 (MISO), PA7 (MOSI)",
    "GPIO Agent": "PC13 (LED), PA0 (BUTTON)",
    "USB Agent": "PA11 (D-), PA12 (D+)"
  }},
  "boardCandidates": ["Candidate Board 1", "Candidate Board 2"]
}}

Ensure "detectedIPs" is a list chosen from: ["UART Agent", "SPI Agent", "I2C Agent", "CAN Agent", "GPIO Agent", "USB Agent", "Ethernet Agent", "TFT Agent", "eMMC Agent"].
Ensure "pinMap" maps valid default peripheral pins for the identified MCU family."""

    result = _query_groq_json(prompt, system_prompt, timeout_s=4.5)
    source_provider = "Groq LLM"
    if not (result and isinstance(result, dict) and ("mcuName" in result or "boardName" in result)):
        logger.info(f"Groq unavailable or unresolving. Attempting Local Ollama ({OLLAMA_MODEL})...")
        result = _query_ollama_json(prompt, system_prompt, timeout_s=6.0)
        source_provider = f"Local Ollama ({OLLAMA_MODEL})"

    if result and isinstance(result, dict) and ("mcuName" in result or "boardName" in result):
        mcu_name = result.get("mcuName") or f"ARM MCU (DEV_ID={cache_key})"
        result["mcuName"] = mcu_name
        
        # Standardize flash size
        if flash_kb and 8 <= flash_kb <= 4096:
            result["flashSize"] = f"{flash_kb}KB Flash"
        else:
            result["flashSize"] = f"{result.get('flashDefault', '512KB')} Flash"

        result["devId"] = cache_key
        result["revId"] = f"0x{rev_id:04X}"
        result["detectionMethod"] = f"AI Hardware Identification ({source_provider})"

        logger.info(f"AI Identification SUCCESS [{source_provider}]: {cache_key} -> {result.get('mcuName')} ({result.get('coreInfo')})")
        _swd_cache[cache_key] = result
        _save_persistent_cache()
        return result

    logger.warning(f"AI Identification could not resolve DEV_ID={cache_key}")
    return None


def identify_usb_board(vid: Optional[int], pid: Optional[int], desc: str, mfg: str, port: str = "") -> Optional[Dict[str, Any]]:
    """Identifies an unknown USB / Serial development board from its USB descriptors via Groq LLM."""
    vid_str = hex(vid) if vid else 'N/A'
    pid_str = hex(pid) if pid else 'N/A'
    desc_str = (desc or "").strip()
    cache_key = f"{vid_str}:{pid_str}:{desc_str.lower()}"
    if cache_key in _usb_cache:
        logger.info(f"AI USB Board Identification [Cache Hit]: {cache_key} -> {_usb_cache[cache_key].get('boardName')}")
        return _usb_cache[cache_key]

    logger.info(f"AI USB Board Identification [Querying Groq]: VID={vid_str}, PID={pid_str}, Desc='{desc_str}', Mfg='{mfg}'")

    system_prompt = (
        "You are an embedded systems and hardware engineer. Given USB hardware IDs, device descriptions, "
        "and manufacturer details of an embedded development board, identify the board family, target MCU, "
        "and peripheral interfaces.\n\n"
        "Return ONLY a valid JSON object matching the requested schema. No markdown fences."
    )

    prompt = f"""Identify the development board and microcontroller target from these USB device details:
- USB VID: {vid_str}
- USB PID: {pid_str}
- Device Description: {desc_str or 'Unknown'}
- Manufacturer: {mfg or 'Unknown'}
- Assigned COM Port: {port or 'COMx'}

Determine the board type (e.g., ESP32-S3 DevKit, Raspberry Pi Pico, Arduino Nano clone, STM32 VCP, etc.).

Output a JSON object with EXACTLY this structure:
{{
  "boardName": "Identified Board Name (e.g. ESP32-S3 DevKitC-1 or Raspberry Pi Pico)",
  "targetMcu": "Target MCU Name and Core (e.g. ESP32-S3 (Xtensa Dual-Core @ 240MHz))",
  "interface": "Interface description (e.g. USB-Serial CDC / JTAG)",
  "detectedIPs": ["UART Agent", "GPIO Agent", "I2C Agent", "SPI Agent"],
  "pinMap": {{
    "UART Agent": "Standard TX/RX pins",
    "GPIO Agent": "Standard LED/Button pins",
    "I2C Agent": "Standard SDA/SCL pins",
    "SPI Agent": "Standard SCK/MISO/MOSI/CS pins"
  }},
  "boardCandidates": ["Candidate 1", "Candidate 2"]
}}

Ensure "detectedIPs" is a list chosen from: ["UART Agent", "SPI Agent", "I2C Agent", "CAN Agent", "GPIO Agent", "USB Agent", "Ethernet Agent", "TFT Agent", "eMMC Agent"]."""

    result = _query_groq_json(prompt, system_prompt, timeout_s=4.5)
    source_provider = "Groq LLM"
    if not (result and isinstance(result, dict) and ("boardName" in result or "targetMcu" in result)):
        logger.info(f"Groq unavailable or unresolving for USB board. Attempting Local Ollama ({OLLAMA_MODEL})...")
        result = _query_ollama_json(prompt, system_prompt, timeout_s=6.0)
        source_provider = f"Local Ollama ({OLLAMA_MODEL})"

    if result and isinstance(result, dict) and ("boardName" in result or "targetMcu" in result):
        result["detectionMethod"] = f"AI USB Identification ({source_provider})"
        logger.info(f"AI USB Identification SUCCESS [{source_provider}]: {cache_key} -> {result.get('boardName')} ({result.get('targetMcu')})")
        _usb_cache[cache_key] = result
        _save_persistent_cache()
        return result

    logger.warning(f"AI USB Identification could not resolve {cache_key}")
    return None
