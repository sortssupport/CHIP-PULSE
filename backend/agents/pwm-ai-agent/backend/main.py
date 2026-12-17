"""PWM AI Validation Agent (port 8015).

Only the PWM-specific parts live here; the REST API, WebSocket feed and the
4-stage pipeline come from ``backend/core``.
"""
import os
import sys

AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_ROOT = os.path.abspath(os.path.join(AGENT_DIR, "..", "..", ".."))
for _p in (AGENT_DIR, _BACKEND_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import serial_discovery  # noqa: E402
from core.agent import BSPFile, IPAgent, IPSpec  # noqa: E402
from core.llm_service import LLMService  # noqa: E402
from knowledge_base.db import KnowledgeBaseDB  # noqa: E402
from learning_loop import LearningLoop  # noqa: E402
from rule_engine import RuleEngine  # noqa: E402
from pwm_executor import PWMExecutor  # noqa: E402


def _discover():
    return serial_discovery.discover_to_dict(serial_discovery.discover())


def _driver_card(run, stats):
    return {
        "port": run.port,
        "baud": run.baud,
        "parity": "N",
        "stop_bits": 1,
        "data_bits": 8,
        "mode": run.mode,
        "framing_errors": stats.get("framing_errors", 0),
        "parity_errors": stats.get("parity_errors", 0),
    }


SPEC = IPSpec(
    slug="pwm",
    name="PWM",
    agent_dir=AGENT_DIR,
    rule_engine=RuleEngine,
    make_executor=lambda run: PWMExecutor(run.mode, run.port, run.baud),
    bsp_files=[
        BSPFile("targets/stm32f1/pwm_hal.c", 'void hal_pwm_init(uint32_t b, bool l){}'),
        BSPFile("hal/hal_pwm.h", '#define PWM_DEFAULT_FREQ_HZ 1000'),
        BSPFile("targets/stm32f1/board_config.h", '#define BOARD_MCU_NAME "STM32F103xE"'),
    ],
    default_pins='PA8(CH1)/PA9(CH2) TIM1',
    discover=_discover,
    driver_card=_driver_card,
    pin_label=lambda tc: tc.get("pins", 'PA8(TIM1_CH1)/PA9(TIM1_CH2)'),
    error_counters=["framing_errors", "parity_errors"],
    instance_keys=["instance", "peripheral"],
    failure_fix_hint='Inspect peripheral clock, pin mux, and hardware wiring',
    failure_confidence=80,
)

llm_svc = LLMService(agent_dir=AGENT_DIR, protocol="pwm")
kb_db = KnowledgeBaseDB()
agent = IPAgent(SPEC, llm=llm_svc, kb_db=kb_db, learning_loop=LearningLoop(kb_db, llm_svc))
app = agent.app

if __name__ == "__main__":
    agent.serve_cli(default_port=8015)
