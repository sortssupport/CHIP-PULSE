"""Deterministic Rule Engine for CAN Bus Peripheral Validation.

Provides deterministic regex/threshold-based fallbacks for CAN AI skills
in case the local Ollama instance is unreachable or fails.

MCU-Aware: bxCAN pin assignments (PA11 RX, PA12 TX / PB8 RX, PB9 TX),
bit timing (SJW, TS1, TS2, BRP for 125k, 250k, 500k, 1M baud),
hardware filter banks, and error state machine (Active, Passive, Bus-Off)
are tailored per connected silicon family.
"""
import re
import uuid

# ── MCU CAN Profiles ─────────────────────────────────────────────────────────
MCU_CAN_PROFILES = {
    "STM32F103xE": {
        "periph": "bxCAN1",
        "bus_clk_hz": 36_000_000, # APB1
        "rx_pin": "PA11", "tx_pin": "PA12",
        "pin_str": "PA11(RX)/PA12(TX)",
        "speeds_kbps": [125, 250, 500, 1000],
        "filter_banks": 14,
        "tx_mailboxes": 3,
        "fifos": 2,
        "msr_inrq": "MSR[0]", "msr_slak": "MSR[1]",
        "esr_ewgf": "ESR[0]", "esr_epvf": "ESR[1]", "esr_boff": "ESR[2]",
    },
    "STM32F4": {
        "periph": "bxCAN1",
        "bus_clk_hz": 42_000_000,
        "rx_pin": "PD0", "tx_pin": "PD1",
        "pin_str": "PD0(RX)/PD1(TX)",
        "speeds_kbps": [125, 250, 500, 1000],
        "filter_banks": 28,
        "tx_mailboxes": 3,
        "fifos": 2,
        "msr_inrq": "MSR[0]", "msr_slak": "MSR[1]",
        "esr_ewgf": "ESR[0]", "esr_epvf": "ESR[1]", "esr_boff": "ESR[2]",
    },
    "ESP32": {
        "periph": "TWAI (CAN)",
        "bus_clk_hz": 80_000_000,
        "rx_pin": "GPIO5", "tx_pin": "GPIO4",
        "pin_str": "GPIO5(RX)/GPIO4(TX)",
        "speeds_kbps": [125, 250, 500, 1000],
        "filter_banks": 1,
        "tx_mailboxes": 1,
        "fifos": 1,
        "msr_inrq": "TWAI_STATE", "msr_slak": "TWAI_STATE",
        "esr_ewgf": "ERR_WARN", "esr_epvf": "ERR_PASSIVE", "esr_boff": "BUS_OFF",
    },
}

def _get_profile(mcu_profile: dict) -> dict:
    target = mcu_profile.get("targetMcu", "")
    for key in MCU_CAN_PROFILES:
        if key.lower() in target.lower() or target.lower() in key.lower():
            return MCU_CAN_PROFILES[key]
    return MCU_CAN_PROFILES["STM32F103xE"]


class RuleEngine:
    """Fallback logic for CAN agent when AI model is unavailable."""

    @staticmethod
    def analyze_bsp(driver_files: str, config_files: str, device_tree: str) -> dict:
        features = [
            {
                "id": "FEAT-CAN-001",
                "name": "CAN Bit Timing & Prescaler Initialization",
                "category": "initialization",
                "description": "Initialize bxCAN with BTR register configuring SJW, TS1, TS2, and BRP for target baud rates",
                "registers_involved": ["MCR", "MSR", "BTR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-CAN-002",
                "name": "Silent Loopback Self-Test Mode",
                "category": "loopback",
                "description": "Enable BTR SILM and LBKM bits; transmit frame and receive in own FIFO without bus disturbance",
                "registers_involved": ["BTR", "TSR", "RFR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-CAN-003",
                "name": "Standard (11-bit) & Extended (29-bit) Frame TX",
                "category": "data_transfer",
                "description": "Transmit 11-bit standard ID and 29-bit extended ID data frames with DLC up to 8 bytes",
                "registers_involved": ["TI0R", "TDT0R", "TDL0R", "TDH0R", "TSR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-CAN-004",
                "name": "Remote Transmission Request (RTR) Frame",
                "category": "data_transfer",
                "description": "Transmit RTR frame with DLC requesting remote node data transmission",
                "registers_involved": ["TI0R", "RTR"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-CAN-005",
                "name": "14-Bank Hardware Filter Acceptance Matching",
                "category": "filtering",
                "description": "Configure 32-bit and 16-bit mask/list filter banks to route matching IDs to FIFO0/FIFO1",
                "registers_involved": ["FMR", "FM1R", "FS1R", "FFA1R", "FA1R"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-CAN-006",
                "name": "Bus Error & Bus-Off Recovery State Machine",
                "category": "robustness",
                "description": "Monitor TEC/REC error counters; handle Error Passive and automatic Bus-Off recovery",
                "registers_involved": ["ESR", "REC", "TEC", "BOFF", "MCR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-CAN-007",
                "name": "Mailbox Full & High-Throughput Burst Stress",
                "category": "stress",
                "description": "Flood 3 TX mailboxes in rapid succession; verify TXOK and no frame drops",
                "registers_involved": ["TSR", "TME0", "TME1", "TME2"],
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
                "risk_score": 0.9 if f.get("risk_level") == "high" else 0.5,
                "category": f.get("category", "functional"),
                "acceptance_criteria": "CAN frame ACK received, zero error warnings, filter accepts targeted IDs"
            })
        return {"requirements": reqs, "_fallback": True}

    @staticmethod
    def generate_test_cases(testable_items: list = None, mcu_profile: dict = None, **kwargs) -> dict:
        p = _get_profile(mcu_profile or {}) if "_get_profile" in globals() else (mcu_profile or {})
        periph = p.get("periph", "bxCAN1")
        pins = p.get("pin_str", "PA11(RX)/PA12(TX)")
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=350, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-CAN-{idx:03d}",
                "requirement_id": f"REQ-CAN-{(idx % 25) + 1:03d}",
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

        # 1. Functional Loopback & Echo (50 tests)
        for f in range(50):
            can_id = 0x100 + (f % 64)
            _add(f"CAN Loopback Echo ID 0x{can_id:03X} #{f+1} ({periph})",
                 f"Transmit 8-byte frame with ID 0x{can_id:03X} in Silent Loopback Mode and verify RX FIFO reception.",
                 "functional", f"CAN_SEND:0x{can_id:03X}:8:01020304050607{f:02X}", f"CAN_RX:0x{can_id:03X}",
                 300, "high" if f < 5 else "medium", 0.8, {"can_id": hex(can_id), "dlc": 8})

        # 2. Bit Timing & Bitrates (50 tests)
        standard_bauds = [10, 20, 50, 100, 125, 250, 500, 800, 1000]
        rates = list(standard_bauds)
        while len(rates) < 50: rates.append(rates[-1] + 20)
        for r_idx, kbps in enumerate(rates[:50]):
            _add(f"CAN Bitrate {kbps} kbps Timing Validation",
                 f"Configure BTR register (BRP, TS1, TS2, SJW) for {kbps} kbps with 87.5% nominal sample point.",
                 "speed", f"CAN_BAUD:{kbps}", f"CAN_BAUD_OK:{kbps}",
                 400, "critical" if kbps in (125, 250, 500, 1000) else "medium", 0.85, {"bitrate_kbps": kbps})

        # 3. Payload Boundary & DLC Validation (60 tests)
        for dlc_idx in range(60):
            dlc = dlc_idx % 9 # 0 to 8
            is_rtr = 1 if (dlc_idx % 5 == 0) else 0
            frame_type = "RTR" if is_rtr else "DATA"
            _add(f"CAN Frame DLC={dlc} ({frame_type}) Boundary #{dlc_idx+1}",
                 f"Validate CAN data frame with DLC {dlc} payload bytes ({frame_type} format) across mailboxes.",
                 "boundary", f"CAN_FRAME:DLC={dlc}:RTR={is_rtr}", f"CAN_FRAME_ACK:{dlc}",
                 350, "high" if dlc in (0, 8) else "medium", 0.75, {"dlc": dlc, "rtr": is_rtr})

        # 4. Bit Transition & Stuffing Stress (50 tests)
        patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x5A", "0xA5"]
        while len(patterns) < 50: patterns.append(f"0x{(len(patterns) * 31) & 0xFF:02X}")
        for p_idx, pat in enumerate(patterns[:50]):
            _add(f"CAN Bit Stuffing Stress {pat} #{p_idx+1}",
                 f"Transmit payload {pat} inducing repeated 5 consecutive identical bits to trigger hardware bit-stuffing.",
                 "pattern", f"CAN_STUFF_TEST:{pat}", f"CAN_STUFF_OK:{pat}",
                 350, "medium", 0.7, {"pattern": pat})

        # 5. Standard (11-bit) vs Extended (29-bit) ID Formats (50 tests)
        for id_idx in range(50):
            is_ext = (id_idx % 2 == 1)
            raw_id = (0x18DA0000 + id_idx * 0x10) if is_ext else (0x200 + id_idx * 5)
            fmt = "Extended (29-bit)" if is_ext else "Standard (11-bit)"
            _add(f"CAN Identifier {fmt} 0x{raw_id:08X} #{id_idx+1}",
                 f"Validate frame transmission using {fmt} identifier 0x{raw_id:08X} with IDE bit assertion.",
                 "modes", f"CAN_ID_FMT:{raw_id:X}:{'EXT' if is_ext else 'STD'}", f"CAN_ID_OK:{raw_id:X}",
                 400, "high", 0.8, {"can_id": hex(raw_id), "is_extended": is_ext})

        # 6. Acceptance Filter Banks & Mask Routing (50 tests)
        for fb_idx in range(50):
            bank = fb_idx % 14
            mode = "32-Bit Mask" if fb_idx % 2 == 0 else "16-Bit List"
            fifo = fb_idx % 2
            _add(f"Acceptance Filter Bank {bank} ({mode} -> FIFO{fifo})",
                 f"Configure filter bank {bank} in {mode} mode to route matching IDs to FIFO{fifo} and reject alien traffic.",
                 "addressing", f"CAN_FILTER:BANK={bank}:FIFO={fifo}", f"CAN_FILTER_OK:{bank}",
                 350, "high" if bank < 4 else "medium", 0.75, {"filter_bank": bank, "target_fifo": fifo})

        # 7. Fault Injection & Error State Machine (60 tests)
        errors = [
            ("STUFF_ERROR", "Inject 6 consecutive identical bits on bus to trigger Stuff Error"),
            ("FORM_ERROR", "Violate fixed-form bit field (CRC Delimiter / ACK Delimiter)"),
            ("ACK_ERROR", "Simulate transmitter receiving recessive bit during ACK slot"),
            ("BIT_MONITOR_ERROR", "Drive dominant bit while attempting to send recessive bit"),
            ("CRC_ERROR", "Transmit frame with deliberate 15-bit CRC calculation mismatch"),
            ("BUS_OFF_INDUCED", "Accumulate TEC > 255 to transition bxCAN to BOFF state"),
        ]
        for e_idx in range(60):
            err_name, err_desc = errors[e_idx % len(errors)]
            _add(f"CAN Fault Injection: {err_name} #{e_idx+1}",
                 f"Inject {err_name} ({err_desc}) and verify ESR (Error Status Register) flags and TEC/REC counters.",
                 "fault", f"CAN_FAULT:{err_name}:{e_idx+1}", f"CAN_ERR_CAPTURED:{err_name}",
                 450, "critical" if err_name in ("ACK_ERROR", "BUS_OFF_INDUCED") else "high", 0.9, {"error_type": err_name})

        # 8. Timing, Propagation Delay & Arbitration (50 tests)
        for t_idx in range(50):
            lead_id = 0x100 + t_idx
            rival_id = 0x200 + t_idx
            _add(f"CAN Bus Arbitration Priority (0x{lead_id:03X} vs 0x{rival_id:03X})",
                 f"Simulate simultaneous transmission of 0x{lead_id:03X} and 0x{rival_id:03X}; confirm 0x{lead_id:03X} wins arbitration non-destructively.",
                 "timing", f"CAN_ARBITRATE:0x{lead_id:03X}:0x{rival_id:03X}", f"CAN_WINNER:0x{lead_id:03X}",
                 400, "high", 0.8, {"winning_id": hex(lead_id), "losing_id": hex(rival_id)})

        # 9. Error Recovery & Bus-Off Transition (40 tests)
        for rec_idx in range(40):
            mode = "ABOM_AUTO" if rec_idx % 2 == 0 else "SOFTWARE_REQUEST"
            _add(f"CAN Bus-Off Recovery via {mode} #{rec_idx+1}",
                 f"Trigger bus recovery sequence via {mode} after bus-off condition (wait 128 x 11 recessive bits).",
                 "recovery", f"CAN_RECOVER:{mode}", f"CAN_RECOVER_OK:{mode}",
                 500, "high", 0.85, {"recovery_mode": mode})

        # 10. Stress & Mailbox Saturation (50 tests)
        for s_idx in range(50):
            burst_count = 50 + s_idx * 20
            _add(f"CAN Mailbox Saturation {burst_count} Frames #{s_idx+1}",
                 f"Queue {burst_count} consecutive CAN frames across TX Mailboxes 0, 1, 2 to test scheduler under 100% bus load.",
                 "stress", f"CAN_STRESS:{burst_count}", f"CAN_STRESS_OK:{burst_count}",
                 600, "critical" if s_idx > 35 else "high", 0.8, {"frame_count": burst_count})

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
        anomalies = []
        for m in metrics_timeseries:
            if m.get("framing_errors", 0) > 0:
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "can_bit_stuffing_error",
                    "value": m.get("framing_errors"),
                    "severity": "high",
                    "explanation": "Form error or bit stuffing violation detected on CAN bus",
                    "possible_causes": ["Missing 120-ohm termination resistor", "Baud rate prescaler mismatch", "CANH/CANL swapped"]
                })
        return {
            "anomalies": anomalies,
            "summary": f"{len(anomalies)} CAN anomalies detected",
            "health_score": 1.0 if not anomalies else max(0.0, 1.0 - len(anomalies) * 0.25),
            "_fallback": True
        }

    @staticmethod
    def root_cause_analysis(failed_test: dict, logs: str, mcu_profile: dict, past_failures: list) -> dict:
        p = _get_profile(mcu_profile)
        cat = failed_test.get("category", "")
        causes = {
            "initialization": (f"CAN bit timing register BTR configuration error or APB1 clock disabled in RCC",
                               f"Verify APB1 frequency = {p['bus_clk_hz'] // 1_000_000}MHz; compute BRP = APB1 / (Baud * (1 + TS1 + TS2))"),
            "speed":          (f"Bitrate prescaler or sample point mismatch for target baud",
                               f"Recalculate BTR prescaler and configure TS1=12, TS2=5, SJW=1 for 87.5% nominal sample point"),
            "loopback":       ("Loopback mode bit LBKM in CAN_BTR not set before exiting initialization mode",
                               "Set SILM=1 and LBKM=1 in BTR; clear INRQ in MCR to enter normal/loopback mode"),
            "data_transfer":  (f"No ACK delimiter on CAN bus; check external 120-ohm termination between CANH and CANL",
                               "Install 120-ohm split termination resistors at both cable ends; check transceiver 5V/3.3V Vcc"),
            "functional":     ("CAN frame transmission unacknowledged or mailbox FIFO overrun",
                               "Verify transceiver loopback, ensure at least one other node asserts ACK, or enable LBKM"),
            "boundary":       ("CAN DLC exceeds 8 bytes or payload byte count mismatch",
                               "Clamp DLC to 0-8 bytes for classic CAN 2.0B, or switch to CAN-FD for up to 64 bytes"),
            "pattern":        ("Bit stuffing error triggered by consecutive identical bits (NRZ encoding)",
                               "Hardware bit stuffing active; check transceiver slew rate and termination to avoid reflections"),
            "modes":          ("Identifier IDE bit mismatch between Standard (11-bit) and Extended (29-bit) format",
                               "Assert IDE bit in TIxR for extended 29-bit frame, or shift 11-bit ID to bits 31:21"),
            "filtering":      ("Filter bank not activated (FA1R bit not set) or filter mask value too restrictive",
                               "Set FINIT in FMR; configure filter registers; clear FINIT and assert FA1R bit"),
            "addressing":     ("Acceptance filter rejected frame ID or routed to unexpected FIFO",
                               "Verify filter mask (CAN_FMR/FM1R) and target FIFO assignment (FFA1R)"),
            "robustness":     (f"TEC exceeded 255 entering Bus-Off state ({p['esr_boff']})",
                               "Enable ABOM (Automatic Bus-Off Management) in MCR to auto-recover when bus idle"),
            "fault":          ("Simulated hardware error injection verified (Stuff/Form/ACK/CRC/Bit error)",
                               "Fault injection test confirmed error handling state machine and ESR error counters"),
            "fault_injection": ("Simulated hardware error injection verified (Stuff/Form/ACK/CRC/Bit error)",
                                "Fault injection test confirmed error handling state machine and ESR error counters"),
            "timing":         ("Propagation delay segment or phase buffer timing violation",
                               "Ensure sample point is between 75% and 87.5% of bit time; verify crystal oscillator accuracy"),
            "recovery":       ("CAN bus recovery sequence incomplete or missing 128 occurrences of 11 recessive bits",
                               "Assert ABOM bit in MCR for automatic bus-off recovery, or issue software re-initialization"),
            "stress":         ("All 3 TX mailboxes full; transmission rate exceeds bus bandwidth",
                               "Check TXOK flags in TSR before writing to mailbox; increase baud rate or reduce frame frequency"),
        }
        cause, fix = causes.get(cat, ("CAN frame transmission failed", "Check 120-ohm termination and verify transceiver wiring"))
        return {
            "test_id": failed_test.get("id"),
            "root_cause": cause,
            "confidence": 0.85,
            "evidence": [f"Category: {cat}", f"Pins: {p['pin_str']}"],
            "suggested_fix": fix,
            "affected_components": [p["periph"], p["rx_pin"], p["tx_pin"]],
            "severity": "high" if cat in ("initialization", "data_transfer", "robustness", "speed") else "medium",
            "category": cat,
            "_fallback": True
        }

    @staticmethod
    def generate_report(all_results: dict) -> dict:
        tests = all_results.get("tests", [])
        total = len(tests)
        passed = sum(1 for t in tests if t.get("status") == "PASS")
        failed = sum(1 for t in tests if t.get("status") == "FAIL")
        pass_rate = round(passed / total * 100, 1) if total > 0 else 0.0
        return {
            "title": "CAN Bus Validation Report",
            "summary": f"{passed}/{total} CAN tests passed ({pass_rate}%). {failed} failures.",
            "total_tests": total,
            "passed": passed, "failed": failed, "blocked": 0,
            "pass_rate": pass_rate,
            "markdown": f"# CAN Validation Report\n\n**Pass Rate:** {pass_rate}% ({passed}/{total} passed)\n",
            "_fallback": True
        }
