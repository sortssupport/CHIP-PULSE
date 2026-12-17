import glob
import re

files = glob.glob('backend/agents/*-ai-agent/backend/rule_engine.py')

TELEMETRY_AWARE_ANALYZE = '''    @staticmethod
    def analyze_output(test_id: str, raw_log: str, expected_pattern: str, timeout_ms: int) -> dict:
        if not raw_log or "timeout" in str(raw_log).lower() or "error_msg" in str(raw_log).lower():
            return {
                "test_id": test_id, "status": "BLOCKED" if not raw_log else "FAIL",
                "match_found": False, "matched_text": "",
                "reasoning": f"Hardware error or timeout ({timeout_ms}ms): {raw_log[:80] if raw_log else 'No response'}",
                "confidence": 1.0, "anomalies": ["Hardware timeout" if not raw_log else "Hardware error flag"],
                "_fallback": True
            }

        # Check authoritative firmware telemetry status
        if "STATUS=PASS" in raw_log or "_PASS" in raw_log or "_OK" in raw_log or "PASS:" in raw_log:
            return {
                "test_id": test_id, "status": "PASS",
                "match_found": True, "matched_text": "STATUS=PASS",
                "reasoning": f"Authoritative hardware test confirmed PASS: {raw_log[:120].strip()}",
                "confidence": 1.0, "anomalies": [], "_fallback": True
            }

        if "STATUS=FAIL" in raw_log or "_FAIL" in raw_log or "STATUS=ERROR" in raw_log:
            return {
                "test_id": test_id, "status": "FAIL",
                "match_found": False, "matched_text": "STATUS=FAIL",
                "reasoning": f"Authoritative hardware test reported FAIL: {raw_log[:120].strip()}",
                "confidence": 1.0, "anomalies": ["Silicon assertion failure"], "_fallback": True
            }

        try:
            match = re.search(expected_pattern, raw_log, re.IGNORECASE)
            if match:
                return {
                    "test_id": test_id, "status": "PASS",
                    "match_found": True, "matched_text": match.group(0),
                    "reasoning": f"Hardware telemetry matches pattern '{expected_pattern}'",
                    "confidence": 1.0, "anomalies": [], "_fallback": True
                }
        except re.error:
            pass

        return {
            "test_id": test_id, "status": "FAIL",
            "match_found": False, "matched_text": "",
            "reasoning": f"Hardware response '{raw_log[:80]}' did not match expected pattern '{expected_pattern}'",
            "confidence": 1.0, "anomalies": [], "_fallback": True
        }'''

for f in files:
    with open(f, 'r', encoding='utf-8') as fh:
        txt = fh.read()

    # Find analyze_output method
    pattern = r'    @staticmethod\s+def analyze_output\([^\)]*\) -> dict:[\s\S]*?(?=\n    @staticmethod|\nclass |\Z)'
    if re.search(pattern, txt):
        new_txt = re.sub(pattern, TELEMETRY_AWARE_ANALYZE, txt, count=1)
        with open(f, 'w', encoding='utf-8') as fh:
            fh.write(new_txt)
        print(f"[OK] Patched analyze_output in {f}")

