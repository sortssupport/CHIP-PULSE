"""Deterministic Rule Engine for eMMC / SDIO Peripheral Validation.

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
                    "name": "EMMC Initialization",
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
        periph = "eMMC_Host"
        pins = "CLK/CMD/DAT[0:7]/RST_N"
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=350, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-EMMC-{idx:03d}",
                "requirement_id": f"REQ-EMMC-{(idx % 25) + 1:03d}",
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

        # 1. Functional Initialization & Command Sequence (50 tests)
        cmds = ["CMD0_IDLE", "CMD1_SEND_OP_COND", "CMD2_ALL_SEND_CID", "CMD3_SET_RELATIVE_ADDR", "CMD9_SEND_CSD", "CMD7_SELECT_CARD"]
        for f in range(50):
            cmd = cmds[f % len(cmds)]
            _add(f"eMMC Command Handshake {cmd} #{f+1}",
                 f"Issue {cmd} to card and verify valid response token and card state transition in status register.",
                 "functional", f"EMMC_CMD:{cmd}:{f+1}", f"EMMC_RESP_OK:{cmd}",
                 300, "high" if f < 5 else "medium", 0.8, {"command": cmd})

        # 2. Bus Speed & Timing Modes (50 tests)
        modes = [
            ("Identification_400kHz", "400 kHz open-drain mode"),
            ("DefaultSpeed_26MHz", "26 MHz push-pull SDR mode"),
            ("HighSpeed_52MHz", "52 MHz push-pull SDR mode"),
            ("HighSpeed_DDR52", "52 MHz dual data rate mode"),
            ("HS200_200MHz", "200 MHz SDR high-speed timing"),
            ("HS400_200MHz_DDR", "400 MB/s DDR high-speed timing"),
        ]
        for s_idx in range(50):
            m_name, m_desc = modes[s_idx % len(modes)]
            _add(f"eMMC Bus Timing Mode {m_name} #{s_idx+1}",
                 f"Switch eMMC bus clock and voltage to {m_name} ({m_desc}) and verify stable clock train.",
                 "speed", f"EMMC_MODE_SWITCH:{m_name}", f"EMMC_MODE_OK:{m_name}",
                 400, "critical" if "HS" in m_name else "medium", 0.85, {"timing_mode": m_name})

        # 3. Block Boundaries & Sector Sizes (60 tests)
        block_counts = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
        while len(block_counts) < 60: block_counts.append(block_counts[-1] + 16)
        for b_idx, cnt in enumerate(block_counts[:60]):
            _add(f"eMMC Multi-Block Transfer {cnt} Blocks ({cnt*512}B) #{b_idx+1}",
                 f"Execute multi-block transfer of {cnt} standard 512-byte sectors with AUTO_CMD12 stop signal.",
                 "boundary", f"EMMC_XFER_BLOCKS:{cnt}", f"EMMC_BLOCKS_OK:{cnt}",
                 400, "high" if cnt in (1, 64, 512) else "medium", 0.75, {"blocks": cnt, "bytes": cnt * 512})

        # 4. Bit Patterns & Data Bus Integrity (50 tests)
        patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "WALK_1S", "WALK_0S"]
        for p_idx in range(50):
            pat = patterns[p_idx % len(patterns)]
            _add(f"eMMC DAT[0:7] Signal Integrity Pattern {pat} #{p_idx+1}",
                 f"Stream data pattern {pat} across 8-bit bus lines to test crosstalk and skew between DAT lines.",
                 "pattern", f"EMMC_PAT_TEST:{pat}", f"EMMC_PAT_OK:{pat}",
                 350, "medium", 0.7, {"pattern": pat})

        # 5. Bus Widths & Partition Access (50 tests)
        partitions = ["User_Data_Area", "Boot_Partition_1", "Boot_Partition_2", "RPMB_Partition", "General_Purpose_1"]
        widths = [1, 4, 8]
        for m_idx in range(50):
            part = partitions[m_idx % len(partitions)]
            w = widths[m_idx % len(widths)]
            _add(f"eMMC {w}-Bit Bus Width Access to {part} #{m_idx+1}",
                 f"Switch bus to {w}-bit mode via EXT_CSD byte 183 and access target partition {part}.",
                 "modes", f"EMMC_BUS_CFG:{w}BIT:{part}", f"EMMC_BUS_OK:{w}BIT",
                 400, "high", 0.8, {"bus_width": w, "partition": part})

        # 6. Sector LBA & High-Capacity Addressing (50 tests)
        for lba_idx in range(50):
            lba = (lba_idx * 131072) # LBA step 64MB
            _add(f"eMMC Sector LBA 0x{lba:08X} Addressing #{lba_idx+1}",
                 f"Verify sector-mode 32-bit LBA address decode and data read/write at block 0x{lba:08X}.",
                 "addressing", f"EMMC_LBA_READ:0x{lba:08X}", f"EMMC_LBA_OK:0x{lba:08X}",
                 350, "high" if lba == 0 else "medium", 0.75, {"lba": hex(lba)})

        # 7. Fault Injection & CRC Check (60 tests)
        faults = [
            ("CMD_CRC7_ERROR", "Transmit command packet with corrupted 7-bit CRC checksum"),
            ("DAT_CRC16_ERROR", "Transmit data block with corrupted 16-bit payload CRC"),
            ("RESPONSE_TIMEOUT", "Simulate card not responding within 64 clock cycles"),
            ("WRITE_PROTECTION_VIOLATION", "Attempt write to write-protected boot partition"),
            ("OUT_OF_BOUNDS_LBA", "Request read from LBA beyond card capacity boundary"),
            ("FIFO_UNDERRUN", "Simulate host DMA starving FIFO during active write"),
        ]
        for flt_idx in range(60):
            flt_name, flt_desc = faults[flt_idx % len(faults)]
            _add(f"eMMC Fault Injection: {flt_name} #{flt_idx+1}",
                 f"Inject {flt_name} condition ({flt_desc}) and verify host interrupt status and card error flags.",
                 "fault", f"EMMC_FAULT:{flt_name}", f"EMMC_ERR_CAPTURED:{flt_name}",
                 450, "critical" if flt_name in ("CMD_CRC7_ERROR", "DAT_CRC16_ERROR") else "high", 0.9, {"fault": flt_name})

        # 8. Timing, Tuning & Phase Delay (50 tests)
        for t_idx in range(50):
            delay_step = t_idx % 32
            _add(f"eMMC Tuning Block Phase Step {delay_step}/32 #{t_idx+1}",
                 f"Issue CMD21 send tuning block and measure data window margin at delay tap {delay_step}.",
                 "timing", f"EMMC_TUNING_STEP:{delay_step}", f"EMMC_TUNING_OK:{delay_step}",
                 350, "high", 0.8, {"tuning_step": delay_step})

        # 9. Error Recovery & Bus Reset (40 tests)
        for r_idx in range(40):
            action = ["HARDWARE_RST_N", "SOFTWARE_CMD0_RESET", "CMD12_ABORT_STOP", "CLEAR_SDIO_FIFO"][r_idx % 4]
            _add(f"eMMC Recovery via {action} #{r_idx+1}",
                 f"Trigger {action} sequence following simulated bus lockup and re-initialize to Transfer State.",
                 "recovery", f"EMMC_RECOVER:{action}", f"EMMC_RECOVER_OK:{action}",
                 500, "high", 0.85, {"recovery_action": action})

        # 10. Stress & High-Throughput Block Streaming (50 tests)
        for s_idx in range(50):
            mb = 10 + s_idx * 10
            _add(f"eMMC Sustained I/O Stress {mb}MB Streaming #{s_idx+1}",
                 f"Execute continuous sequential write and verify stream of {mb}MB across multiple sectors.",
                 "stress", f"EMMC_IO_BURST:{mb}MB", f"EMMC_IO_OK:{mb}MB",
                 600, "critical" if mb > 250 else "high", 0.85, {"stress_mb": mb})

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
            "title": "EMMC Validation Report",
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
            "recommendations": ["Inspect eMMC interface routing and block device state."],
            "markdown": f"# EMMC Validation Report\n\nTotal: {total}\nPassed: {passed}\nFailed: {failed}\nBlocked: {blocked}\nPass Rate: {rate}%\n",
            "_fallback": True
        }
