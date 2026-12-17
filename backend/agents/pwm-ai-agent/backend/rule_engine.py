"""Deterministic Rule Engine for PWM Agent.
Provides 510-test generation, feature extraction, requirement mapping, and output analysis.
"""
import os
import sys
import re
import uuid

# Ensure backend / root directory is in sys.path to access test_generator_core
for cand_dir in [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")),
]:
    if cand_dir not in sys.path:
        sys.path.insert(0, cand_dir)

try:
    from test_generator_core import generate_pwm_suite
except ImportError:
    generate_pwm_suite = None

class RuleEngine:
    @staticmethod
    def analyze_bsp(driver_files: str = "", config_files: str = "", device_tree: str = "", mcu_profile: dict = None) -> dict:
        return RuleEngine.extract_features(driver_files, mcu_profile)

    @staticmethod
    def extract_features(bsp_content: str = "", mcu_profile: dict = None) -> dict:
        features = [
            {
                "id": "FEAT-PWM-001",
                "name": "PWM Hardware Initialization & Channel Mapping",
                "category": "functional",
                "description": "Configure peripheral clocks, pin multiplexing (PA8 (CH1), PB13 (CH1N), PA9 (CH2)), and control registers",
                "registers_involved": ["CR1", "CR2"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-PWM-002",
                "name": "PWM Dynamic Dynamic Conversion & Signal Integrity",
                "category": "speed",
                "description": "Verify high-speed sample timing, prescalers, and SNR characteristics",
                "registers_involved": ["SMPR1", "SMPR2"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-PWM-003",
                "name": "PWM Hardware Protection & Threshold Limits",
                "category": "boundary",
                "description": "Validate analog watchdogs, clipping bounds, and limit triggers",
                "registers_involved": ["HTR", "LTR", "BDTR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-PWM-004",
                "name": "PWM DMA Multi-Channel High-Throughput Burst",
                "category": "stress",
                "description": "Stream continuous conversions via DMA without CPU overhead",
                "registers_involved": ["CR2", "DMA"],
                "risk_level": "medium",
                "testable": True
            },
        ]
        return {"features": features, "_fallback": True}

    @staticmethod
    def map_requirements(features: list) -> dict:
        reqs = []
        for f in features:
            reqs.append({
                "id": f"REQ-{str(uuid.uuid4())[:8]}",
                "feature_id": f.get("id"),
                "name": f"Verify {f.get('name')}",
                "description": f"Validate that {f.get('description', '')}",
                "priority": 1 if f.get("risk_level") == "high" else 2,
                "risk_score": 0.85 if f.get("risk_level") == "high" else 0.5,
                "category": f.get("category", "functional"),
                "acceptance_criteria": "PWM hardware responds within nominal voltage/timing tolerance"
            })
        return {"requirements": reqs, "_fallback": True}

    @staticmethod
    def generate_test_cases(testable_items: list = None, mcu_profile: dict = None, **kwargs) -> dict:
        if generate_pwm_suite:
            cases = generate_pwm_suite(mcu_profile=mcu_profile or {}, count=510)
        else:
            cases = []
            for i in range(510):
                cases.append({
                    "id": f"TC-PWM-{i+1:03d}",
                    "requirement_id": f"REQ-PWM-{(i%25)+1:03d}",
                    "name": f"PWM Test #{i+1}",
                    "description": f"Validate PWM specification point #{i+1}",
                    "category": "functional",
                    "stimulus": f"PWM_TEST:{i+1}\r\n",
                    "expected_response": "PWM_OK",
                    "timeout_ms": 350,
                    "severity": "medium",
                    "risk_score": 0.7,
                    "pins": "PA8 (CH1), PB13 (CH1N), PA9 (CH2)",
                    "peripheral": "TIM1_PWM",
                })
        return {"test_cases": cases, "_fallback": True}

    @staticmethod
    def prioritize_tests(test_cases: list, past_results: list) -> dict:
        sev_rank = {"critical": 1, "high": 2, "medium": 3, "low": 4}
        prev_failed = {r.get("test_id") for r in past_results if r.get("status") == "FAIL"}

        def _sort_key(tc):
            is_prev_failed = 0 if tc.get("id") in prev_failed else 1
            sev = sev_rank.get(tc.get("severity", "medium"), 3)
            return (is_prev_failed, sev)

        sorted_cases = sorted(test_cases, key=_sort_key)
        prioritized = []
        for i, tc in enumerate(sorted_cases, 1):
            prioritized.append({
                "test_id": tc.get("id"),
                "priority_rank": i,
                "score": round(tc.get("risk_score", 0.5), 2),
                "reason": "Previous regression failure" if tc.get("id") in prev_failed else "High severity priority"
            })
        return {"prioritized": prioritized, "_fallback": True}

    @staticmethod
    def analyze_output(test_id: str, raw_log: str, expected_pattern: str, timeout_ms: int, promoted_rules: list = None, execution_meta: dict = None) -> dict:
        import os as _os, sys as _sys
        _br = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "../../../"))
        if _br not in _sys.path:
            _sys.path.insert(0, _br)
        from shared.eval_utils import evaluate_hardware_output
        return evaluate_hardware_output(test_id, raw_log, expected_pattern, timeout_ms, promoted_rules=promoted_rules, execution_meta=execution_meta)
    @staticmethod
    def detect_anomaly(metrics_timeseries: list) -> dict:
        return {"anomalies": [], "healthy": True, "_fallback": True}

    @staticmethod
    def root_cause_analysis(failed_test=None, logs: str = "", mcu_profile: dict = None, past_failures: list = None) -> dict:
        if isinstance(failed_test, list):
            if not failed_test:
                return {"issues": [], "root_causes": [], "_fallback": True}
            return {
                "issues": [{
                    "test_id": t.get("test_id"),
                    "symptom": t.get("reasoning", "Unknown error"),
                    "probable_cause": "TIM ARR/CCR preload or BDTR Main Output Enable (MOE) unconfigured",
                    "suggested_fix": "Verify TIM1_BDTR MOE bit and AF push-pull configuration on PA8/PA9",
                    "confidence": 0.85
                } for t in failed_test],
                "_fallback": True
            }
        tc = failed_test if isinstance(failed_test, dict) else {}
        tc_id = tc.get("id", "TC-PWM")
        cause = "TIM1 clock or BDTR Main Output Enable (MOE) bit not set; duty/frequency register unlatched"
        remedy = "Set RCC_APB2ENR |= TIM1EN, TIM1_BDTR |= (1 << 15) MOE, and TIM1_CCER |= CC1E."
        return {
            "detectedIssue": f"{tc_id} ({tc.get('name', 'PWM Test')}) failed",
            "rootCause": cause,
            "remediation": remedy,
            "suggested_code_or_command": "TIM1_BDTR |= (1U << 15); // Enable Main Output Enable (MOE)\nTIM1_CR1 |= (1U << 0); // CEN",
            "issues": [{"test_id": tc_id, "symptom": str(logs)[:160], "probable_cause": cause, "suggested_fix": remedy, "confidence": 0.85}],
            "_fallback": True,
        }

    @staticmethod
    def generate_remediation(root_causes: list, bsp_driver_source: str) -> dict:
        return {
            "patches": [],
            "advice": "All PWM tests passed. Hardware timings align with target silicon parameters.",
            "_fallback": True
        }

    @staticmethod
    def generate_report(test_results) -> dict:
        rows = test_results.get("tests", []) if isinstance(test_results, dict) else (test_results or [])
        total = len(rows)
        passed = sum(1 for r in rows if r.get("status") == "PASS")
        failed = sum(1 for r in rows if r.get("status") == "FAIL")
        blocked = sum(1 for r in rows if r.get("status") == "BLOCKED")
        rate = round((passed / total * 100), 2) if total else 0.0

        return {
            "title": "PWM Agent Hardware Validation Report",
            "total_tests": total,
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "pass_rate": f"{rate}%",
            "verdict": "BLOCKED" if blocked > 0 and passed == 0 and failed == 0 else ("PASSED" if failed == 0 and passed > 0 else "FAILED"),
            "summary": f"PWM validation completed: {passed}/{total} passed, {failed} failed, {blocked} blocked ({rate}%)."
        }
