"""Real Hardware Test Execution Engine for PWM Agent."""
import os
import sys

_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from shared.serial_executor_base import RealSerialExecutorBase


class PWMExecutor(RealSerialExecutorBase):
    """Runs PWM test cases over physical hardware telemetry bridge (no silent loop:// fallback)."""

    ip_name = "PWM"
