"""Real Hardware Test Execution Engine for UART Agent."""
import os
import sys

_BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from shared.serial_executor_base import RealSerialExecutorBase


class UARTExecutor(RealSerialExecutorBase):
    """Runs UART test cases over physical USB-UART / VCP hardware (no silent loop:// fallback)."""

    ip_name = "UART"
