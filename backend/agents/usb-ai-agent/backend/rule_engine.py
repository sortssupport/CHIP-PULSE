"""Deterministic Rule Engine for USB Peripheral Validation.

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
                    "name": "USB Initialization",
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
        periph = "USB_FS"
        pins = "PA11(USBDM)/PA12(USBDP)"
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=350, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-USB-{idx:03d}",
                "requirement_id": f"REQ-USB-{(idx % 25) + 1:03d}",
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

        # 1. Functional Enumeration & Control Requests (50 tests)
        reqs = ["GET_DEV_DESC", "GET_CFG_DESC", "GET_STR_DESC", "SET_ADDR", "SET_CONFIG", "GET_STATUS", "GET_INTERFACE"]
        for f in range(50):
            req = reqs[f % len(reqs)]
            _add(f"USB Standard Request {req} #{f+1}",
                 f"Send USB standard setup packet {req} to Control EP0 and verify valid descriptor payload handshake.",
                 "functional", f"USB_SETUP:{req}:{f+1}", f"USB_ACK:{req}",
                 300, "high" if f < 5 else "medium", 0.8, {"standard_request": req})

        # 2. Speeds & Signaling Rates (50 tests)
        speeds = ["LowSpeed_1.5Mbps", "FullSpeed_12Mbps", "HighSpeed_480Mbps"]
        for s_idx in range(50):
            spd = speeds[s_idx % len(speeds)]
            _add(f"USB Signaling Rate Negotiation ({spd}) #{s_idx+1}",
                 f"Verify USB D+/D- pull-up resistor detection and speed negotiation protocol for {spd}.",
                 "speed", f"USB_SPEED_NEGOTIATE:{spd}", f"USB_SPEED_LOCKED:{spd}",
                 350, "critical" if "FullSpeed" in spd else "medium", 0.85, {"speed_mode": spd})

        # 3. Packet Boundaries & MaxPacketSize (60 tests)
        packet_sizes = [0, 1, 8, 16, 32, 64, 128, 256, 512, 1023]
        while len(packet_sizes) < 60: packet_sizes.append(packet_sizes[-1] + 32)
        for sz_idx, sz in enumerate(packet_sizes[:60]):
            _add(f"USB Packet Boundary {sz}-Bytes (ZLP/Short/Max) #{sz_idx+1}",
                 f"Transmit {sz}-byte payload to Bulk endpoint; verify ZLP termination or MPS chunking behavior.",
                 "boundary", f"USB_PACKET_SIZE:{sz}", f"USB_TX_COMPLETE:{sz}",
                 400, "high" if sz in (0, 64, 512) else "medium", 0.75, {"payload_size": sz})

        # 4. Bit Stuffing & NRZI Patterns (50 tests)
        patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x7E", "0x81"]
        while len(patterns) < 50: patterns.append(f"0x{(len(patterns) * 17) & 0xFF:02X}")
        for pat_idx, pat in enumerate(patterns[:50]):
            _add(f"USB NRZI Bit Stuffing Stress {pat} #{pat_idx+1}",
                 f"Transmit byte pattern {pat} on DP/DM to exercise NRZI inversion and 6-consecutive-ones bit stuffing.",
                 "pattern", f"USB_NRZI_PAT:{pat}", f"USB_NRZI_OK:{pat}",
                 350, "medium", 0.7, {"pattern": pat})

        # 5. Transfer Types & Endpoint Modes (50 tests)
        modes = ["Control_EP0", "Bulk_IN", "Bulk_OUT", "Interrupt_IN", "Isochronous_STREAM"]
        for md_idx in range(50):
            mode = modes[md_idx % len(modes)]
            dtoggle = "DATA0" if md_idx % 2 == 0 else "DATA1"
            _add(f"USB Transfer Mode {mode} ({dtoggle}) #{md_idx+1}",
                 f"Execute {mode} transaction and verify {dtoggle} packet sequence synchronization and handshake.",
                 "modes", f"USB_TRANSFER:{mode}:{dtoggle}", f"USB_XFER_OK:{mode}",
                 400, "high", 0.8, {"transfer_mode": mode, "data_toggle": dtoggle})

        # 6. Endpoint & Device Addressing (50 tests)
        for addr_idx in range(50):
            dev_addr = (addr_idx % 32) + 1
            ep_num = (addr_idx % 8) + 1
            _add(f"USB Device Addr {dev_addr} EP{ep_num} Routing #{addr_idx+1}",
                 f"Route packet to assigned device address {dev_addr} targeting endpoint EP{ep_num}.",
                 "addressing", f"USB_ROUTE:ADDR={dev_addr}:EP={ep_num}", f"USB_ROUTE_ACK:{dev_addr}:{ep_num}",
                 350, "high" if dev_addr < 5 else "medium", 0.75, {"device_address": dev_addr, "ep_num": ep_num})

        # 7. Fault Injection & Protocol Stalls (60 tests)
        faults = [
            ("ENDPOINT_STALL", "Force EP HALT/STALL handshake on unsupported vendor command"),
            ("PID_CORRUPTION", "Inject bitflip in Packet Identifier PID check bits"),
            ("CRC5_TOKEN_ERROR", "Transmit SETUP token with corrupted 5-bit CRC"),
            ("CRC16_DATA_ERROR", "Transmit DATA packet with corrupted 16-bit payload CRC"),
            ("BABBLE_DETECT", "Extend packet transmission beyond assigned micro-frame boundary"),
            ("FIFO_BUFFER_OVERRUN", "Flood RX endpoint FIFO before CPU reads packet buffer"),
        ]
        for flt_idx in range(60):
            flt_name, flt_desc = faults[flt_idx % len(faults)]
            _add(f"USB Fault Injection: {flt_name} #{flt_idx+1}",
                 f"Inject {flt_name} condition ({flt_desc}) and verify error interrupt status and recovery.",
                 "fault", f"USB_INJECT_FAULT:{flt_name}", f"USB_FAULT_CAPTURED:{flt_name}",
                 450, "critical" if flt_name in ("ENDPOINT_STALL", "BABBLE_DETECT") else "high", 0.9, {"fault": flt_name})

        # 8. Timing, SOF Intervals & Bus Reset (50 tests)
        for t_idx in range(50):
            sof_interval_us = 1000 + (t_idx % 5) * 5
            _add(f"USB Start-of-Frame (SOF) Interval {sof_interval_us}us #{t_idx+1}",
                 f"Verify SOF token timing jitter remains within USB 2.0 specification tolerance (±500ps).",
                 "timing", f"USB_SOF_TIMING:{sof_interval_us}", f"USB_SOF_OK:{sof_interval_us}",
                 350, "high", 0.8, {"sof_interval_us": sof_interval_us})

        # 9. Error Recovery & Bus Reset Sequence (40 tests)
        for r_idx in range(40):
            rec_mode = ["BUS_RESET_SE0", "CLEAR_FEATURE_HALT", "DTR_RTS_CYCLE", "USB_SUSPEND_RESUME"][r_idx % 4]
            _add(f"USB Recovery Action via {rec_mode} #{r_idx+1}",
                 f"Trigger {rec_mode} recovery sequence to restore stall/suspended USB device back to operational state.",
                 "recovery", f"USB_RECOVER:{rec_mode}", f"USB_RECOVER_OK:{rec_mode}",
                 500, "high", 0.85, {"recovery_action": rec_mode})

        # 10. Stress & High-Throughput Bulk Loopback (50 tests)
        for s_idx in range(50):
            xfer_count = 100 + s_idx * 50
            _add(f"USB Bulk Stream Stress {xfer_count} Packets #{s_idx+1}",
                 f"Sustain continuous Bulk IN/OUT streaming of {xfer_count} packets with zero data drops or CRC mismatches.",
                 "stress", f"USB_BULK_BURST:{xfer_count}", f"USB_BULK_OK:{xfer_count}",
                 600, "critical" if xfer_count > 1500 else "high", 0.85, {"packet_count": xfer_count})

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
            "title": "USB Validation Report",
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
            "recommendations": ["Ensure target MCU USB OTG (PA11 D- / PA12 D+) is connected and enumerated."],
            "markdown": f"# USB Validation Report\n\nTotal: {total}\nPassed: {passed}\nFailed: {failed}\nBlocked: {blocked}\nPass Rate: {rate}%\n",
            "_fallback": True
        }
