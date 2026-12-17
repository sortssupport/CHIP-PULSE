"""Pydantic / dataclass data models for HDMI Knowledge Base."""
from dataclasses import dataclass, field
from typing import Optional, List, Dict
import time

@dataclass
class TestCaseRecord:
    id: str
    requirement_id: str
    name: str
    description: str
    category: str
    stimulus: str
    stimulus_type: str
    expected_response: str
    timeout_ms: int
    severity: str
    risk_score: float
    timestamp: float = field(default_factory=time.time)
    version: int = 1

@dataclass
class RuleRecord:
    id: str
    name: str
    pattern: str
    description: str
    confidence: float
    timestamp: float = field(default_factory=time.time)

@dataclass
class PastResultRecord:
    id: str
    test_id: str
    run_id: str
    status: str
    rtt_ms: float
    raw_log: str
    reasoning: str
    root_cause: Optional[str] = None
    suggested_fix: Optional[str] = None
    mcu_profile: str = "Unknown"
    timestamp: float = field(default_factory=time.time)

