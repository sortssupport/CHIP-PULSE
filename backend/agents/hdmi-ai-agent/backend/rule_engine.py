"""Rule Engine for HDMI AI Agent validation rules."""
import logging
from typing import Dict, Any, List

logger = logging.getLogger("hdmi_agent.rule_engine")

class RuleEngine:
    def __init__(self):
        self.rules = [
            {
                "id": "RULE_HDMI_001",
                "name": "TMDS Clock Stability Check",
                "condition": lambda telemetry: telemetry.get("tmds_clock_mhz", 0) > 0 and telemetry.get("tmds_clock_mhz", 0) < 600,
                "action": "PASS",
                "message": "TMDS clock frequency is within valid HDMI 1.4/2.0 specifications."
            },
            {
                "id": "RULE_HDMI_002",
                "name": "DDC/EDID Read Handshake",
                "condition": lambda telemetry: telemetry.get("edid_valid", False) is True,
                "action": "PASS",
                "message": "EDID structure successfully read via DDC I2C channel."
            },
            {
                "id": "RULE_HDMI_003",
                "name": "Hot Plug Detect (HPD) Signal Check",
                "condition": lambda telemetry: telemetry.get("hpd_asserted", False) is True,
                "action": "PASS",
                "message": "HPD pin asserted high by sink device."
            }
        ]

    def evaluate(self, telemetry: Dict[str, Any]) -> List[Dict[str, Any]]:
        results = []
        for rule in self.rules:
            try:
                passed = rule["condition"](telemetry)
                results.append({
                    "rule_id": rule["id"],
                    "name": rule["name"],
                    "status": "PASS" if passed else "FAIL",
                    "message": rule["message"] if passed else f"Rule violation: {rule['name']}"
                })
            except Exception as e:
                logger.error(f"Error evaluating rule {rule['id']}: {e}")
                results.append({
                    "rule_id": rule["id"],
                    "name": rule["name"],
                    "status": "ERROR",
                    "message": str(e)
                })
        return results
