# BSP Validation Agent — Full Implementation Roadmap
# OS + Bare-Metal MCU Universal Support Expansion

> **Purpose:** Step-by-step guide to fill all identified gaps in the current system.
> **Reference Date:** 2026-08-26
> **Current State:** Bare-metal MCUs fully supported. OS-based boards have gaps.

---

## Folder Structure of This Reference

```
imp/
├── IMPLEMENTATION_ROADMAP.md        <- You are here (master plan)
├── STEP1_rtos_test_templates.md     <- FreeRTOS / Zephyr / ESP-IDF test code
├── STEP2_linux_ssh_deploy.md        <- Raspberry Pi SSH deploy mechanism
├── STEP3_os_detection.md            <- Runtime OS/RTOS detection logic
├── STEP4_linux_bsp_prompts.md       <- LLM prompts for Linux/Zephyr drivers
├── STEP5_mcu_profiles_expansion.md  <- Add missing MCU profiles
├── STEP6_dashboard_os_selector.md   <- UI changes for OS-aware board config
└── universal_board_detection_bsp_knowledge.md  <- Existing reference doc
```

---

## Gap Summary Table

| Gap | Affected File(s) | Priority | Effort |
|-----|-----------------|----------|--------|
| RTOS-aware C test templates | `test_compiler.py` | HIGH | Medium |
| Linux SSH deploy (RPi) | `universal_flasher.py` | HIGH | Medium |
| OS/RTOS runtime detection | `board_detector.py` | HIGH | Small |
| Linux/Zephyr BSP prompts | `*/prompts/analyze_bsp_*.txt` | MEDIUM | Small |
| Missing MCU profiles | `mcu_profiles.json` (all agents) | MEDIUM | Small |
| Dashboard OS selector UI | React components | LOW | Small |

---

## Implementation Order (Recommended)

```
Week 1:  STEP 3 -> OS Detection        (smallest change, highest impact)
Week 1:  STEP 5 -> MCU Profiles        (JSON only, zero risk)
Week 2:  STEP 1 -> RTOS Test Templates (core logic expansion)
Week 2:  STEP 4 -> BSP Prompts         (new .txt files, no code change)
Week 3:  STEP 2 -> SSH Linux Deploy    (new dependency: paramiko)
Week 4:  STEP 6 -> Dashboard UI        (frontend polish)
```

---

## Dependencies to Install

```bash
# For SSH deploy (STEP 2)
pip install paramiko

# For Zephyr builds (STEP 1)
pip install west

# Already installed (verify):
pip install pyocd esptool pyserial intelhex
```

---

## Notes

- The test_out.txt error (Response: error empty) means LLM returned empty -
  likely Ollama model is not running. Check `ollama serve` before calling analyze.
- Network drops (wsarecv forcibly closed) are IDE connectivity issues -
  your Python agents are unaffected.
- Always implement STEP 3 first - it gates all other steps since runtime
  detection drives template selection, prompt selection, and flash method routing.
