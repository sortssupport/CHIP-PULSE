"""Shared real-time backend infrastructure for all MCU BSP validation agents.

Provides:
- eval_utils: Nonce/CRC16 integrity verification and SQLite-rule-aware output analysis
- serial_executor_base: Real-hardware serial / SWD-RTT executor base (zero silent loop://)
- learning_engine: SQLite-backed failure clustering and rule promotion + FastAPI router
- swd_debugger: Live PyOCD SWD core/fault/peripheral/SVD inspector, HardFault addr2line & RTT
- preflight_validator: Pre-flash static RCC clock, SWD pin lockout & baud math validator
"""

__all__ = [
    "eval_utils",
    "serial_executor_base",
    "learning_engine",
    "swd_debugger",
    "preflight_validator",
]

