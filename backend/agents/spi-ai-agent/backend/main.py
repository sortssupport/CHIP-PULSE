"""SPI AI Validation Agent (port 8001).

Only the SPI-specific parts live here; the REST API, WebSocket feed and the
4-stage pipeline come from ``backend/core``.
"""
import os
import sys

AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_ROOT = os.path.abspath(os.path.join(AGENT_DIR, "..", "..", ".."))
for _p in (AGENT_DIR, _BACKEND_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import spi_discovery  # noqa: E402
from core.agent import BSPFile, IPAgent, IPSpec, RunRequest  # noqa: E402
from core.llm_service import LLMService  # noqa: E402
from knowledge_base.db import KnowledgeBaseDB  # noqa: E402
from learning_loop import LearningLoop  # noqa: E402
from rule_engine import RuleEngine  # noqa: E402
from spi_executor import SPIExecutor  # noqa: E402

class SPIRunRequest(RunRequest):
    bus: int = 0
    cs_line: int = 0
    speed: int = 1000000
    cpol: int = 0
    cpha: int = 0
    bit_order: str = "MSB"


def _discover():
    return spi_discovery.discover_to_dict(spi_discovery.discover())


def _driver_card(run, stats):
    return {
        "bus": run.req.bus,
        "cs_line": run.req.cs_line,
        "speed": run.req.speed,
        "cpol": run.req.cpol,
        "cpha": run.req.cpha,
        "bit_order": run.req.bit_order,
        "mode": run.mode,
    }


SPEC = IPSpec(
    slug="spi",
    name="SPI",
    agent_dir=AGENT_DIR,
    rule_engine=RuleEngine,
    make_executor=lambda run: SPIExecutor(
        mode=run.mode, port=run.port, baud=run.baud, bus=run.req.bus, cs_line=run.req.cs_line,
        speed=run.req.speed, cpol=run.req.cpol, cpha=run.req.cpha, bit_order=run.req.bit_order),
    bsp_files=[
        BSPFile("targets/stm32f1/spi_hal.c", 'void hal_spi_init(uint8_t mode){}'),
        BSPFile("hal/hal_spi.h", '#define SPI_MODE_0 0'),
        BSPFile("targets/stm32f1/board_config.h", '#define BOARD_MCU_NAME "STM32F103xE"'),
    ],
    default_pins='PA4(NSS)/PA5(SCK)/PA6(MISO)/PA7(MOSI)',
    discover=_discover,
    driver_card=_driver_card,
    pin_label=lambda tc: tc.get("pins", 'PA4(CS)/PA5(SCK)/PA6(MISO)/PA7(MOSI)'),
    error_counters=[],
    instance_keys=["instance"],
    failure_fix_hint='Inspect peripheral clock, pin mux, and hardware wiring',
    failure_confidence=80,
    run_request_model=SPIRunRequest,
)

llm_svc = LLMService(agent_dir=AGENT_DIR, protocol="spi")
kb_db = KnowledgeBaseDB()
agent = IPAgent(SPEC, llm=llm_svc, kb_db=kb_db, learning_loop=LearningLoop(kb_db, llm_svc))
app = agent.app

if __name__ == "__main__":
    agent.serve_cli(default_port=8001)
