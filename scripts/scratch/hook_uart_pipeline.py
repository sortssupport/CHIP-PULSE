"""
Patches the UART agent pipeline to update live _result_counters and _executed_tests
after each test evaluation, and store _last_analysis after the run.
"""
import os

path = r'f:\office\main_project\uart-ai-agent\backend\main.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# ── Patch 1: Reset counters at start of pipeline ──────────────────────────────
OLD1 = "        self.is_running = True\n        try:\n            # ────────── 1. PLANNING ──────────"
NEW1 = """        self.is_running = True
        global _result_counters, _executed_tests, _last_analysis, _run_start_time
        _result_counters = {"passed": 0, "failed": 0, "blocked": 0, "not_run": 0, "total": 0}
        _executed_tests = []
        _last_analysis = {}
        _run_start_time = _time.time()
        try:
            # ────────── 1. PLANNING ──────────"""

# ── Patch 2: Update counters after each test ──────────────────────────────────
OLD2 = "                # Track pass/fail/blocked\n                status = rr.get(\"status\", \"UNKNOWN\")\n                if status == \"PASS\":\n                    pass_count += 1\n                elif status == \"FAIL\":\n                    fail_count += 1\n                elif status == \"BLOCKED\":\n                    blocked_count += 1"

NEW2 = """                # Track pass/fail/blocked
                status = rr.get("status", "UNKNOWN")
                if status == "PASS":
                    pass_count += 1
                    _result_counters["passed"] += 1
                elif status == "FAIL":
                    fail_count += 1
                    _result_counters["failed"] += 1
                elif status == "BLOCKED":
                    blocked_count += 1
                    _result_counters["blocked"] += 1
                _result_counters["total"] = pass_count + fail_count + blocked_count
                # Store executed test for live dashboard
                import datetime as _dt
                tc_name = tc.get("name", "")
                tc_cat = tc.get("category", "functional")
                rtt = rr.get("rtt_ms", 0)
                _executed_tests.append({
                    "id": tc.get("id", ""),
                    "name": tc_name,
                    "agent": "UART Agent",
                    "type": tc_cat,
                    "status": status,
                    "severity": tc.get("severity", "Medium"),
                    "startTime": _dt.datetime.now().strftime("%H:%M"),
                    "duration": str(rtt) + "ms",
                    "pins": "PA9/PA10"
                })"""

# ── Patch 3: Store analysis result after pipeline completes ──────────────────
OLD3 = "            # Report Generation\n            await self._emit(\"results\", \"report\", \"running\")"
NEW3 = """            # Store last analysis for live dashboard
            global _last_analysis
            if fail_count > 0 and eval_results:
                failed_tests = [r for r in eval_results if r.get("status") == "FAIL"]
                if failed_tests:
                    ft = failed_tests[0]
                    rca = ft.get("root_cause_analysis", {})
                    _last_analysis = {
                        "detectedIssue": ft.get("raw_log", "UART Test failure detected")[:200],
                        "rootCause": rca.get("root_cause", "Unknown root cause"),
                        "suggestedFix": rca.get("suggested_fix", "Review UART configuration and timing"),
                        "confidence": rca.get("confidence", 70),
                        "affectedIP": "UART",
                        "severity": rca.get("severity", "Medium"),
                        "relatedLogs": [ft.get("raw_log", "")[:150]]
                    }
            elif pass_count > 0:
                _last_analysis = {
                    "detectedIssue": "All UART tests passed successfully.",
                    "rootCause": "No failures detected.",
                    "suggestedFix": "No action required.",
                    "confidence": 99,
                    "affectedIP": "UART",
                    "severity": "None",
                    "relatedLogs": []
                }

            # Report Generation
            await self._emit("results", "report", "running")"""

patches = [
    ("Reset counters at pipeline start", OLD1, NEW1),
    ("Update counters after each test",  OLD2, NEW2),
    ("Store analysis after pipeline",    OLD3, NEW3),
]

any_changed = False
for label, old, new in patches:
    if old in content:
        content = content.replace(old, new, 1)
        print(f"  PATCHED: {label}")
        any_changed = True
    else:
        print(f"  SKIP (already patched or not found): {label}")

if any_changed:
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("UART agent pipeline hooks written.")
else:
    print("No changes made.")
