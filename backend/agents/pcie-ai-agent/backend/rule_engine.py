"""Deterministic Rule Engine for PCIe Peripheral Validation.

Provides deterministic regex/threshold-based fallbacks for the 8 LLM skills
in case the local Ollama instance is unreachable or fails.
"""
import re
import uuid

class RuleEngine:
    """Fallback logic when AI is unavailable."""

    @staticmethod
    def analyze_bsp(driver_files: str, config_files: str, device_tree: str) -> dict:
        return {
            "features": [
                {
                    "id": "FEAT-001",
                    "name": "PCIe Initialization",
                    "category": "initialization",
                    "description": "Basic port initialization (rule-based)",
                    "registers_involved": [],
                    "risk_level": "high",
                    "testable": True
                },
                {
                    "id": "FEAT-002",
                    "name": "Basic TX/RX",
                    "category": "data_transfer",
                    "description": "Send and receive raw bytes (rule-based)",
                    "registers_involved": [],
                    "risk_level": "high",
                    "testable": True
                }
            ],
            "_fallback": True
        }

    @staticmethod
    def map_requirements(features: list) -> dict:
        reqs = []
        for f in features:
            reqs.append({
                "id": f"REQ-{str(uuid.uuid4())[:8]}",
                "feature_id": f.get("id"),
                "name": f"Verify {f.get('name')}",
                "description": "Auto-generated rule requirement",
                "priority": 1,
                "risk_score": 0.5,
                "category": "functional",
                "acceptance_criteria": "No framing errors"
            })
        return {"requirements": reqs, "_fallback": True}

    @staticmethod
    def generate_test_cases(testable_items: list = None, mcu_profile: dict = None, **kwargs) -> dict:
        periph = "PCIe_Controller"
        pins = "PCIE_TXP/TXN/RXP/RXN/REFCLK"
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=350, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-PCIE-{idx:03d}",
                "requirement_id": f"REQ-PCIE-{(idx % 25) + 1:03d}",
                "name": name,
                "description": desc,
                "category": cat,
                "stimulus": stim if stim.endswith("\r\n") else f"{stim}\r\n",
                "stimulus_type": "hex" if stim.startswith("0x") else "ascii",
                "expected_response": resp,
                "timeout_ms": timeout_ms,
                "severity": sev,
                "risk_score": round(risk, 2),
                "pins": pins,
                "peripheral": periph,
            }
            if extra: tc.update(extra)
            cases.append(tc)
            idx += 1

        # 1. Functional Link Training & LTSSM (50 tests)
        ltssm_states = ["Detect.Quiet", "Detect.Active", "Polling.Active", "Polling.Configuration", "Config.Linkwidth", "Config.Lanenum", "L0_Active"]
        for f in range(50):
            st = ltssm_states[f % len(ltssm_states)]
            _add(f"PCIe LTSSM State Transition {st} #{f+1}",
                 f"Verify LTSSM state machine advances cleanly to {st} with valid TS1/TS2 ordered sets.",
                 "functional", f"PCIE_LTSSM:{st}:{f+1}", f"PCIE_LTSSM_LOCKED:{st}",
                 300, "high" if f < 5 else "medium", 0.8, {"target_state": st})

        # 2. Speeds & Generation Sweeps (50 tests)
        gens = [
            ("Gen1_2.5GTs", "8b/10b encoding, 2.5 Gbps per lane"),
            ("Gen2_5.0GTs", "8b/10b encoding, 5.0 Gbps per lane"),
            ("Gen3_8.0GTs", "128b/130b encoding, equalization phase 1-3"),
            ("Gen4_16.0GTs", "128b/130b encoding, 16 Gbps high-speed link"),
        ]
        for g_idx in range(50):
            gen_name, gen_desc = gens[g_idx % len(gens)]
            width = [1, 2, 4, 8, 16][(g_idx // len(gens)) % 5]
            _add(f"PCIe Link Speed {gen_name} x{width} Lanes #{g_idx+1}",
                 f"Negotiate link speed {gen_name} across x{width} lanes ({gen_desc}) and verify PLL lock.",
                 "speed", f"PCIE_SPEED_NEGOTIATE:{gen_name}:x{width}", f"PCIE_SPEED_OK:{gen_name}:x{width}",
                 400, "critical" if "Gen3" in gen_name or "Gen4" in gen_name else "medium", 0.85, {"gen": gen_name, "lanes": width})

        # 3. Payload Boundaries & Max Payload Size (60 tests)
        payload_sizes = [128, 256, 512, 1024, 2048, 4096]
        while len(payload_sizes) < 60: payload_sizes.append(payload_sizes[-1] + 128)
        for sz_idx, sz in enumerate(payload_sizes[:60]):
            _add(f"PCIe TLP MaxPayloadSize {sz}-Bytes #{sz_idx+1}",
                 f"Transmit Memory Write TLP payload of {sz} bytes; verify device MPS capability bit compliance.",
                 "boundary", f"PCIE_TLP_MPS:{sz}", f"PCIE_TLP_MPS_OK:{sz}",
                 400, "high" if sz in (128, 512, 4096) else "medium", 0.75, {"mps_bytes": sz})

        # 4. Scrambling & Pattern Stress (50 tests)
        patterns = ["PRBS7", "PRBS23", "PRBS31", "COMPLIANCE_PAT", "MODIFIED_COMPLIANCE", "SKP_ORDERED_SET"]
        for p_idx in range(50):
            pat = patterns[p_idx % len(patterns)]
            _add(f"PCIe PHY Signal Integrity {pat} Stress #{p_idx+1}",
                 f"Transmit continuous {pat} test pattern to measure eye diagram opening and lane jitter.",
                 "pattern", f"PCIE_PAT_TEST:{pat}", f"PCIE_PAT_OK:{pat}",
                 350, "medium", 0.7, {"pattern": pat})

        # 5. TLP Transaction Types & Routing (50 tests)
        tlps = ["MRd32", "MRd64", "MWr32", "MWr64", "CfgRd0", "CfgWr0", "CfgRd1", "CfgWr1", "Msg_INTA", "MSI_XFER"]
        for t_idx in range(50):
            tlp_type = tlps[t_idx % len(tlps)]
            _add(f"PCIe TLP Header Verification {tlp_type} #{t_idx+1}",
                 f"Format and transmit {tlp_type} transaction packet; verify header fields, byte enables, and completion.",
                 "modes", f"PCIE_TLP_SEND:{tlp_type}", f"PCIE_TLP_CPLD_OK:{tlp_type}",
                 400, "high", 0.8, {"tlp_type": tlp_type})

        # 6. Configuration Space & BAR Addressing (50 tests)
        for bar_idx in range(50):
            bar_num = bar_idx % 6
            is_64bit = (bar_idx % 2 == 1)
            bar_type = "64-bit Memory" if is_64bit else "32-bit Memory"
            _add(f"PCIe Base Address Register BAR{bar_num} ({bar_type}) #{bar_idx+1}",
                 f"Write 0xFFFFFFFF to BAR{bar_num} to probe aperture size, assign base address, and verify decode.",
                 "addressing", f"PCIE_BAR_PROBE:BAR{bar_num}:{bar_type}", f"PCIE_BAR_OK:BAR{bar_num}",
                 350, "high" if bar_num == 0 else "medium", 0.75, {"bar": bar_num, "is_64bit": is_64bit})

        # 7. Fault Injection & AER (Advanced Error Reporting) (60 tests)
        aer_errors = [
            ("POISONED_TLP", "Inject EP bit in TLP header indicating corrupted payload data"),
            ("MALFORMED_TLP", "Violate length or reserved header field constraints"),
            ("UNSUPPORTED_REQ", "Target invalid memory address or unsupported message code"),
            ("COMPLETER_ABORT", "Simulate target abort during Memory Read completion"),
            ("ECRC_CHECK_FAIL", "Corrupt 32-bit end-to-end CRC in TLP digest suffix"),
            ("RECEIVER_OVERFLOW", "Exceed allocated flow control buffer credits (Flow Control Protocol Error)"),
        ]
        for flt_idx in range(60):
            flt_name, flt_desc = aer_errors[flt_idx % len(aer_errors)]
            _add(f"PCIe AER Fault: {flt_name} #{flt_idx+1}",
                 f"Inject {flt_name} ({flt_desc}) and verify AER Uncorrectable / Correctable Status Register flags.",
                 "fault", f"PCIE_FAULT:{flt_name}", f"PCIE_AER_LOGGED:{flt_name}",
                 450, "critical" if flt_name in ("MALFORMED_TLP", "POISONED_TLP") else "high", 0.9, {"fault": flt_name})

        # 8. Timing, ASPM & Latency Validation (50 tests)
        for tm_idx in range(50):
            aspm_state = "L0s_Entry_Exit" if tm_idx % 2 == 0 else "L1_Substate"
            _add(f"PCIe ASPM Power State {aspm_state} Latency #{tm_idx+1}",
                 f"Measure transition time and wake-up latency when exiting low power {aspm_state} back to L0.",
                 "timing", f"PCIE_ASPM_TEST:{aspm_state}", f"PCIE_ASPM_OK:{aspm_state}",
                 350, "high", 0.8, {"aspm_state": aspm_state})

        # 9. Error Recovery & Link Retrain (40 tests)
        for r_idx in range(40):
            action = ["LINK_RETRAIN", "HOT_RESET", "WARM_RESET", "CLEAR_AER_STATUS"][r_idx % 4]
            _add(f"PCIe Link Recovery via {action} #{r_idx+1}",
                 f"Execute {action} sequence following simulated hardware link failure and re-establish L0 state.",
                 "recovery", f"PCIE_RECOVER:{action}", f"PCIE_RECOVER_OK:{action}",
                 500, "high", 0.85, {"recovery_action": action})

        # 10. Stress & High-Throughput DMA Saturation (50 tests)
        for s_idx in range(50):
            dma_mb = 16 + s_idx * 16
            _add(f"PCIe Scatter-Gather DMA Saturation {dma_mb}MB #{s_idx+1}",
                 f"Execute continuous bidirectional DMA transfers of {dma_mb}MB across all lanes to saturate link bandwidth.",
                 "stress", f"PCIE_DMA_BURST:{dma_mb}MB", f"PCIE_DMA_OK:{dma_mb}MB",
                 600, "critical" if dma_mb > 500 else "high", 0.85, {"dma_mb": dma_mb})

        return {"test_cases": cases, "_fallback": True}
    

    @staticmethod
    def prioritize_tests(test_cases: list, past_results: list) -> dict:
        prioritized = []
        for i, tc in enumerate(test_cases):
            prioritized.append({
                "test_id": tc.get("id"),
                "priority_rank": i + 1,
                "score": 0.5,
                "reason": "Rule-based default ordering"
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
        # Simple thresholding
        anomalies = []
        for m in metrics_timeseries:
            if m.get("error_count", 0) > 0:
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "error_count",
                    "value": m.get("error_count"),
                    "expected_range": "0",
                    "severity": "high",
                    "explanation": "Framing/parity errors detected",
                    "possible_causes": ["Baud mismatch", "Noise"]
                })
        return {
            "anomalies": anomalies,
            "summary": "Rule-based scan complete",
            "health_score": 1.0 if not anomalies else 0.5,
            "_fallback": True
        }

    @staticmethod
    def root_cause_analysis(failed_test: dict, logs: str, mcu_profile: dict, past_failures: list) -> dict:
        return {
            "test_id": failed_test.get("id"),
            "root_cause": "Unknown (Rule-based engine cannot infer root cause)",
            "confidence": 0.1,
            "evidence": [],
            "suggested_fix": "Check wiring, baud rate, and device power.",
            "affected_components": ["Unknown"],
            "similar_past_issues": [],
            "severity": "medium",
            "category": "environment",
            "_fallback": True
        }

    @staticmethod
    def generate_report(all_results: dict) -> dict:
        tests = all_results.get("tests", []) if isinstance(all_results, dict) else (all_results or [])
        total = len(tests)
        passed = sum(1 for r in tests if r.get("status") == "PASS")
        failed = sum(1 for r in tests if r.get("status") == "FAIL")
        blocked = sum(1 for r in tests if r.get("status") == "BLOCKED")
        rate = round((passed / total * 100), 2) if total > 0 else 0.0
        return {
            "title": "PCIe Validation Report",
            "summary": f"Completed {total} test(s): {passed} passed, {failed} failed, {blocked} blocked ({rate}% pass rate).",
            "total_tests": total,
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "pass_rate": rate,
            "sections": [
                {
                    "heading": "Results",
                    "content": f"{passed}/{total} passed, {failed} failed, {blocked} blocked."
                }
            ],
            "recommendations": ["Inspect PCIe root complex link negotiation and LTSSM state."],
            "markdown": f"# PCIe Validation Report\n\nTotal: {total}\nPassed: {passed}\nFailed: {failed}\nBlocked: {blocked}\nPass Rate: {rate}%\n",
            "_fallback": True
        }
