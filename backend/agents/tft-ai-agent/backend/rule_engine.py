"""Rule Engine for TFT LCD Display Agent."""
import logging
from typing import Dict, Any, List

logger = logging.getLogger("tft_agent.rule_engine")

class RuleEngine:
    def __init__(self):
        self.rules = [
            {
                "id": "RULE_TFT_001",
                "name": "Pixel Clock (PCLK) Range Verification",
                "condition": lambda telemetry: 5.0 <= telemetry.get("pixel_clock_mhz", 0) <= 75.0,
                "action": "PASS",
                "message": "PCLK frequency is within TFT LCD panel spec (800x480 / 1024x600)."
            },
            {
                "id": "RULE_TFT_002",
                "name": "Framebuffer Refresh Rate Stability",
                "condition": lambda telemetry: 55.0 <= telemetry.get("refresh_rate_hz", 0) <= 65.0,
                "action": "PASS",
                "message": "Refresh rate stably maintaining ~60Hz target."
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
                    "message": rule["message"] if passed else f"Rule failure: {rule['name']}"
                })
            except Exception as e:
                results.append({"rule_id": rule["id"], "name": rule["name"], "status": "ERROR", "message": str(e)})
        return results
