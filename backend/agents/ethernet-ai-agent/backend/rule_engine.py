"""Deterministic Rule Engine for Ethernet Peripheral Validation.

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
                    "name": "Ethernet Initialization",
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
        periph = "Ethernet_MAC"
        pins = "ETH_TXD[0:3]/RXD[0:3]/MDIO/MDC/REFCLK"
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=350, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-ETH-{idx:03d}",
                "requirement_id": f"REQ-ETH-{(idx % 25) + 1:03d}",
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

        # 1. Functional Link & ICMP/ARP Echo (50 tests)
        for f in range(50):
            seq = f + 1
            _add(f"Ethernet ICMP Ping Echo Request Seq#{seq}",
                 f"Transmit ICMP Echo Request frame to target IP 192.168.1.{100 + (f % 50)} and verify valid Echo Reply.",
                 "functional", f"ETH_PING:192.168.1.{100 + (f % 50)}:SEQ={seq}", f"ETH_PONG:SEQ={seq}",
                 300, "high" if f < 5 else "medium", 0.8, {"icmp_seq": seq})

        # 2. Speeds & Duplex Configurations (50 tests)
        configs = [
            ("10BASE-T_HalfDuplex", "10 Mbps half-duplex CSMA/CD"),
            ("10BASE-T_FullDuplex", "10 Mbps full-duplex simultaneous TX/RX"),
            ("100BASE-TX_HalfDuplex", "100 Mbps Fast Ethernet half-duplex"),
            ("100BASE-TX_FullDuplex", "100 Mbps Fast Ethernet full-duplex"),
            ("1000BASE-T_Gigabit", "1 Gbps Gigabit Ethernet GMII/RGMII"),
        ]
        for s_idx in range(50):
            cfg_name, cfg_desc = configs[s_idx % len(configs)]
            _add(f"Ethernet Speed/Duplex Config {cfg_name} #{s_idx+1}",
                 f"Negotiate PHY speed and duplex to {cfg_name} ({cfg_desc}) and verify link pulse status.",
                 "speed", f"ETH_SPEED_SET:{cfg_name}", f"ETH_LINK_UP:{cfg_name}",
                 400, "critical" if "100BASE" in cfg_name or "1000BASE" in cfg_name else "medium", 0.85, {"speed_config": cfg_name})

        # 3. Frame Boundaries & MTU Sizes (60 tests)
        sizes = [64, 128, 256, 512, 1024, 1518, 2048, 9000]
        while len(sizes) < 60: sizes.append(sizes[-1] + 64)
        for sz_idx, sz in enumerate(sizes[:60]):
            _add(f"Ethernet Frame Boundary {sz}-Bytes (Min/Standard/Jumbo) #{sz_idx+1}",
                 f"Transmit Ethernet frame with total wire length of {sz} bytes; verify MTU parsing and padding.",
                 "boundary", f"ETH_FRAME_SIZE:{sz}", f"ETH_FRAME_ACK:{sz}",
                 400, "high" if sz in (64, 1518, 9000) else "medium", 0.75, {"frame_bytes": sz})

        # 4. Preamble & IPG Bit Stress (50 tests)
        patterns = ["0x55_PREAMBLE", "0xD5_SFD", "IPG_96BIT", "BROADCAST_ALL_ONES", "WALKING_ONES_PAYLOAD"]
        for p_idx in range(50):
            pat = patterns[p_idx % len(patterns)]
            _add(f"Ethernet Signal Integrity {pat} Stress #{p_idx+1}",
                 f"Transmit Ethernet frames exercising {pat} inter-packet timing and MII preamble framing integrity.",
                 "pattern", f"ETH_PAT_TEST:{pat}", f"ETH_PAT_OK:{pat}",
                 350, "medium", 0.7, {"pattern": pat})

        # 5. MAC Filter Modes & VLAN Tags (50 tests)
        modes = ["Unicast_ExactMatch", "Multicast_HashFilter", "Broadcast_Accept", "Promiscuous_All", "VLAN_8021Q_Tag"]
        for m_idx in range(50):
            mode = modes[m_idx % len(modes)]
            vlan_id = (m_idx * 10) % 4096
            _add(f"Ethernet MAC Filter Mode {mode} #{m_idx+1}",
                 f"Configure MAC address filtering for {mode} (VLAN={vlan_id}) and verify selective frame acceptance.",
                 "modes", f"ETH_FILTER_MODE:{mode}:VLAN={vlan_id}", f"ETH_FILTER_OK:{mode}",
                 400, "high", 0.8, {"filter_mode": mode, "vlan_id": vlan_id})

        # 6. PHY Management (MDIO/MDC) Addressing (50 tests)
        for reg_idx in range(50):
            phy_addr = (reg_idx % 4)
            reg_num = (reg_idx % 32)
            _add(f"MDIO PHY Addr {phy_addr} Register 0x{reg_num:02X} Read/Write #{reg_idx+1}",
                 f"Execute SMI/MDIO management clause 22 frame reading register 0x{reg_num:02X} of PHY{phy_addr}.",
                 "addressing", f"ETH_MDIO_READ:PHY={phy_addr}:REG=0x{reg_num:02X}", f"ETH_MDIO_VAL:0x{reg_num:02X}",
                 350, "high" if reg_num in (0, 1) else "medium", 0.75, {"phy_addr": phy_addr, "reg": reg_num})

        # 7. Fault Injection & FCS/CRC Check (60 tests)
        faults = [
            ("CRC32_FCS_ERROR", "Transmit frame with inverted 32-bit Frame Check Sequence"),
            ("RUNT_FRAME", "Transmit undersized packet (< 64 bytes) without padding"),
            ("GIANT_FRAME", "Transmit oversized packet exceeding MAC maximum MTU register"),
            ("ALIGNMENT_ERROR", "Inject non-integer number of nibbles/octets in MII receive stream"),
            ("JABBER_TIMEOUT", "Drive continuous TX line exceeding maximum jabber timer limit"),
            ("PHY_LOSS_OF_CARRIER", "Simulate loss of carrier signal during active packet transmission"),
        ]
        for flt_idx in range(60):
            flt_name, flt_desc = faults[flt_idx % len(faults)]
            _add(f"Ethernet Fault: {flt_name} #{flt_idx+1}",
                 f"Inject {flt_name} ({flt_desc}) and verify MAC drop counter increment and MMC error interrupt.",
                 "fault", f"ETH_FAULT:{flt_name}", f"ETH_ERR_LOGGED:{flt_name}",
                 450, "critical" if flt_name in ("CRC32_FCS_ERROR", "RUNT_FRAME") else "high", 0.9, {"fault": flt_name})

        # 8. Timing, Propagation & IEEE 1588 PTP (50 tests)
        for t_idx in range(50):
            ptp_clock_ns = 100 + t_idx * 20
            _add(f"Ethernet IEEE 1588 PTP Hardware Timestamping #{t_idx+1}",
                 f"Verify hardware nanosecond ingress/egress timestamp accuracy (jitter < 10ns) on Sync frames.",
                 "timing", f"ETH_PTP_TIMESTAMP:{ptp_clock_ns}", f"ETH_PTP_OK:{ptp_clock_ns}",
                 350, "high", 0.8, {"ptp_time_ns": ptp_clock_ns})

        # 9. Error Recovery & PHY Auto-Negotiation (40 tests)
        for r_idx in range(40):
            action = ["PHY_SOFT_RESET", "AUTONEG_RESTART", "DMA_RX_RING_RESET", "LINK_RENEGOTIATE"][r_idx % 4]
            _add(f"Ethernet Recovery via {action} #{r_idx+1}",
                 f"Trigger {action} sequence following link carrier loss and restore normal full-duplex traffic.",
                 "recovery", f"ETH_RECOVER:{action}", f"ETH_RECOVER_OK:{action}",
                 500, "high", 0.85, {"recovery_action": action})

        # 10. Stress & Line-Rate Traffic Flooding (50 tests)
        for s_idx in range(50):
            pkts = 1000 + s_idx * 1000
            _add(f"Ethernet Line-Rate Burst Stress {pkts} Frames #{s_idx+1}",
                 f"Transmit continuous line-rate burst of {pkts} frames; confirm zero frame drops in DMA RX buffers.",
                 "stress", f"ETH_BURST:{pkts}", f"ETH_BURST_OK:{pkts}",
                 600, "critical" if pkts > 20000 else "high", 0.85, {"frame_count": pkts})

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
            "title": "Ethernet Validation Report",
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
            "recommendations": ["Inspect physical PHY link state and MAC RMII clock routing."],
            "markdown": f"# Ethernet Validation Report\n\nTotal: {total}\nPassed: {passed}\nFailed: {failed}\nBlocked: {blocked}\nPass Rate: {rate}%\n",
            "_fallback": True
        }
