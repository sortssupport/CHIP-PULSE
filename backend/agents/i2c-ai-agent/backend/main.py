"""I2C AI Validation Agent (port 8002).

Only the I2C-specific parts live here; the REST API, WebSocket feed and the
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
from core.agent import BSPFile, IPAgent, IPSpec, RunRequest  # noqa: E402
from core.llm_service import LLMService  # noqa: E402
from knowledge_base.db import KnowledgeBaseDB  # noqa: E402
from learning_loop import LearningLoop  # noqa: E402
from rule_engine import RuleEngine  # noqa: E402
from i2c_executor import I2CExecutor  # noqa: E402

class I2CRunRequest(RunRequest):
    speed_hz: int = 400000
    slave_address: int = 0x50


def _discover():
    return serial_discovery.discover_to_dict(serial_discovery.discover())


def _driver_card(run, stats):
    return {
        "port": run.port,
        "baud": run.req.speed_hz,
        "slave_address": hex(run.req.slave_address),
        "mode": run.mode,
        "framing_errors": stats.get("framing_errors", 0),
        "parity_errors": stats.get("parity_errors", 0),
    }


SPEC = IPSpec(
    slug="i2c",
    name="I2C",
    agent_dir=AGENT_DIR,
    rule_engine=RuleEngine,
    make_executor=lambda run: I2CExecutor(
        mode=run.mode, port=run.port, baud=run.baud,
        speed_hz=run.req.speed_hz, slave_address=run.req.slave_address),
    bsp_files=[
        BSPFile("targets/stm32f1/i2c_hal.c", 'void hal_i2c_init(uint32_t speed){}'),
        BSPFile("hal/hal_i2c.h", '#define I2C_SPEED_STANDARD 100000'),
        BSPFile("targets/stm32f1/board_config.h", '#define BOARD_MCU_NAME "STM32F103xE"'),
    ],
    default_pins='PB6(SCL)/PB7(SDA) I2C1',
    discover=_discover,
    driver_card=_driver_card,
    pin_label=lambda tc: tc.get("pins", 'PB6(SCL)/PB7(SDA)'),
    error_counters=["framing_errors", "parity_errors"],
    instance_keys=["instance"],
    failure_fix_hint='Inspect peripheral clock, pin mux, and hardware wiring',
    failure_confidence=80,
    run_request_model=I2CRunRequest,
)

llm_svc = LLMService(agent_dir=AGENT_DIR, protocol="i2c")
kb_db = KnowledgeBaseDB()
agent = IPAgent(SPEC, llm=llm_svc, kb_db=kb_db, learning_loop=LearningLoop(kb_db, llm_svc))
app = agent.app

if __name__ == "__main__":
    agent.serve_cli(default_port=8002)
