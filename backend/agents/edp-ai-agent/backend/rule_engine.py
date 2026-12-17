"""Rule Engine for eDP (Embedded DisplayPort) Agent."""
import logging
from typing import Dict, Any, List

logger = logging.getLogger("edp_agent.rule_engine")

class RuleEngine:
    def __init__(self):
        self.rules = [
            {
                "id": "RULE_EDP_001",
                "name": "AUX Channel Transaction Lock",
                "condition": lambda telemetry: telemetry.get("aux_reply", "") == "AUX_ACK",
                "action": "PASS",
                "message": "eDP AUX channel request-reply transaction succeeded."
            },
            {
                "id": "RULE_EDP_002",
                "name": "Link Training Lock (CR & EQ)",
                "condition": lambda telemetry: telemetry.get("link_trained", False) is True,
                "action": "PASS",
                "message": "Clock Recovery and Equalization successfully locked on all active lanes."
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
