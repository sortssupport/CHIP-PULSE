"""Deterministic Rule Engine for I2C Peripheral Validation.

Provides deterministic regex/threshold-based fallbacks for I2C AI skills
in case the local Ollama instance is unreachable or fails.

MCU-Aware: test stimulus, expected responses, pin names (PB6/PB7),
bus speeds (100kHz, 400kHz, 1MHz), and register error flags (BERR, ARLO, AF, OVR)
are tailored per connected silicon family.
"""
import re
import uuid

# ── MCU I2C Profiles ─────────────────────────────────────────────────────────
MCU_I2C_PROFILES = {
    "STM32F103xE": {
        "periph": "I2C1",
        "bus_clk_hz": 36_000_000, # APB1
        "scl_pin": "PB6", "sda_pin": "PB7",
        "pin_str": "PB6(SCL)/PB7(SDA)",
        "speeds_hz": [100_000, 400_000],
        "pullup_required": True,
        "dma_support": True,
        "sr1_sb": "SR1[0]", "sr1_addr": "SR1[1]", "sr1_btf": "SR1[2]",
        "sr1_af": "SR1[10]", "sr1_arlo": "SR1[9]", "sr1_berr": "SR1[8]",
        "sr1_ovr": "SR1[11]",
    },
    "STM32F4": {
        "periph": "I2C1",
        "bus_clk_hz": 42_000_000, # APB1
        "scl_pin": "PB8", "sda_pin": "PB9",
        "pin_str": "PB8(SCL)/PB9(SDA)",
        "speeds_hz": [100_000, 400_000],
        "pullup_required": True,
        "dma_support": True,
        "sr1_sb": "SR1[0]", "sr1_addr": "SR1[1]", "sr1_btf": "SR1[2]",
        "sr1_af": "SR1[10]", "sr1_arlo": "SR1[9]", "sr1_berr": "SR1[8]",
        "sr1_ovr": "SR1[11]",
    },
    "ESP32": {
        "periph": "I2C0",
        "bus_clk_hz": 80_000_000,
        "scl_pin": "GPIO22", "sda_pin": "GPIO21",
        "pin_str": "GPIO22(SCL)/GPIO21(SDA)",
        "speeds_hz": [100_000, 400_000, 1_000_000],
        "pullup_required": True,
        "dma_support": False,
        "sr1_sb": "I2C_STATUS", "sr1_addr": "I2C_STATUS", "sr1_btf": "I2C_STATUS",
        "sr1_af": "NACK_ERR", "sr1_arlo": "ARBITRATION_LOST", "sr1_berr": "BUS_ERR",
        "sr1_ovr": "RXFIFO_OVF",
    },
    "RP2040": {
        "periph": "I2C0",
        "bus_clk_hz": 125_000_000,
        "scl_pin": "GPIO5", "sda_pin": "GPIO4",
        "pin_str": "GPIO5(SCL)/GPIO4(SDA)",
        "speeds_hz": [100_000, 400_000, 1_000_000],
        "pullup_required": True,
        "dma_support": True,
        "sr1_sb": "IC_STATUS[0]", "sr1_addr": "IC_STATUS[1]", "sr1_btf": "IC_STATUS[2]",
        "sr1_af": "TX_ABRT[0]", "sr1_arlo": "TX_ABRT[1]", "sr1_berr": "TX_ABRT[2]",
        "sr1_ovr": "RAW_INTR[0]",
    },
}

def _get_profile(mcu_profile: dict) -> dict:
    target = mcu_profile.get("targetMcu", "")
    for key in MCU_I2C_PROFILES:
        if key.lower() in target.lower() or target.lower() in key.lower():
            return MCU_I2C_PROFILES[key]
    return MCU_I2C_PROFILES["STM32F103xE"]


class RuleEngine:
    """Fallback logic for I2C agent when AI model is unavailable."""

    @staticmethod
    def analyze_bsp(driver_files: str, config_files: str, device_tree: str) -> dict:
        features = [
            {
                "id": "FEAT-I2C-001",
                "name": "I2C Master Initialization & Bus Speed",
                "category": "initialization",
                "description": "Configure I2C clock frequency (100kHz standard / 400kHz fast mode), CCR and TRISE registers",
                "registers_involved": ["CR1", "CR2", "CCR", "TRISE"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-I2C-002",
                "name": "7-Bit & 10-Bit Slave Address Probing",
                "category": "addressing",
                "description": "Send START condition, transmit target slave address (0x08-0x77), and check for ACK",
                "registers_involved": ["CR1", "SR1", "SR2", "DR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-I2C-003",
                "name": "Single & Burst Register Byte Write",
                "category": "data_transfer",
                "description": "Transmit register offset followed by data payload with proper ACK verification",
                "registers_involved": ["DR", "SR1", "BTF", "TXE"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-I2C-004",
                "name": "Repeated START Condition (Sr) Sequential Read",
                "category": "timing",
                "description": "Generate Repeated START without bus STOP to change direction from write to read atomically",
                "registers_involved": ["CR1", "START", "SR1", "SB"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-I2C-005",
                "name": "Clock Stretching (SCL Low Holding) Tolerance",
                "category": "timing",
                "description": "Verify master waits when slave pulls SCL LOW to pause transfer",
                "registers_involved": ["CR1", "NOSTRETCH", "SR1"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-I2C-006",
                "name": "Acknowledge Failure (NACK) Detection & Recovery",
                "category": "robustness",
                "description": "Detect NACK flag when addressed slave is absent or unpowered; clear AF and issue STOP",
                "registers_involved": ["SR1", "AF", "CR1", "STOP"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-I2C-007",
                "name": "Arbitration Lost (ARLO) & Bus Error Handling",
                "category": "robustness",
                "description": "Handle multi-master collision (ARLO) or invalid START/STOP sequence (BERR)",
                "registers_involved": ["SR1", "ARLO", "BERR"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-I2C-008",
                "name": "9-Clock Bus Lockup Recovery Sequence",
                "category": "recovery",
                "description": "Clock out 9 SCL pulses to unfreeze slave holding SDA LOW after abrupt reset",
                "registers_involved": ["CR1", "SWRST", "GPIO"],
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
                "acceptance_criteria": "Slave responds with ACK, no BERR/ARLO flags, bus clears to idle"
            })
        return {"requirements": reqs, "_fallback": True}

    @staticmethod
    def generate_test_cases(testable_items: list = None, mcu_profile: dict = None, **kwargs) -> dict:
        p = _get_profile(mcu_profile or {}) if "_get_profile" in globals() else (mcu_profile or {})
        periph = p.get("periph", "I2C1")
        pins = p.get("pin_str", "PB6(SCL)/PB7(SDA)")
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=400, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-I2C-{idx:03d}",
                "requirement_id": f"REQ-I2C-{(idx % 25) + 1:03d}",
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

        # 1. Functional Handshake & Base Transfer (50 tests)
        for r in range(50):
            reg = f"0x{r:02X}"
            val = f"0x{(r * 3 + 7) & 0xFF:02X}"
            _add(f"I2C Read/Write Reg {reg} ({periph})",
                 f"Write {val} to sensor reg {reg} and verify ACK acknowledgment.",
                 "functional", f"I2C_WRITE:0x68:{reg}:{val}", "I2C_WRITE_OK",
                 400, "high" if r < 5 else "medium", 0.85)

        # 2. Speeds & Frequency Clocking (50 tests)
        speeds = [100000, 400000, 1000000]
        for f in range(20000, 1000000, 20000):
            if len(speeds) < 50 and f not in speeds: speeds.append(f)
        while len(speeds) < 50: speeds.append(100000 + len(speeds) * 15000)
        for spd in speeds[:50]:
            _add(f"Bus Frequency Verification {spd // 1000}kHz ({periph})",
                 f"Initialize I2C bus at clock rate {spd} Hz and verify CCR divider lock.",
                 "speed", f"I2C_INIT:{spd}", f"I2C_INIT_OK:{spd}",
                 300, "critical" if spd in (100000, 400000, 1000000) else "medium", 0.9 if spd > 400000 else 0.7,
                 {"speed_hz": spd})

        # 3. Payload Boundaries & Buffer Saturation (60 tests)
        payload_sizes = [0, 1, 2, 3, 4, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128, 129, 255, 256]
        for sz in range(len(payload_sizes), 60): payload_sizes.append(sz * 4)
        for sz in payload_sizes[:60]:
            _add(f"Payload Buffer Size {sz}-Bytes Burst ({periph})",
                 f"Transmit a continuous burst payload of {sz} bytes across I2C bus.",
                 "boundary", f"I2C_BURST_WRITE:0x68:0x10:{sz}", f"I2C_BURST_OK:{sz}",
                 500 + sz * 2, "high" if sz in (0, 1, 256) else "medium", 0.75)

        # 4. Bit Patterns & Signal Noise (50 tests)
        patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x5A", "0xA5"]
        for b in range(16):
            patterns.append(f"0x{(1 << (b % 8)):02X}")
            patterns.append(f"0x{(0xFF ^ (1 << (b % 8))):02X}")
        while len(patterns) < 50: patterns.append(f"0x{(len(patterns) * 17) & 0xFF:02X}")
        for pat in patterns[:50]:
            _add(f"Signal Integrity Bit-Pattern {pat} ({periph})",
                 f"Write repeating pattern {pat} to verify data line noise margin & rise time.",
                 "pattern", f"I2C_WRITE:0x68:0x20:{pat}", "I2C_WRITE_OK",
                 400, "medium", 0.7)

        # 5. Protocol Framing & Modes (50 tests)
        for m in range(50):
            mode_name = f"Repeated START Sr Sequence #{m+1}" if m < 25 else f"10-Bit Addr Header Mode #{m-24}"
            stim = f"I2C_READ_REG:0x68:0x{m:02X}" if m < 25 else f"I2C_10BIT_WRITE:0x3A{m%8}:0x{m:02X}"
            resp = "I2C_REG_VAL:0x68" if m < 25 else "I2C_10BIT_OK"
            _add(f"Protocol Framing: {mode_name}",
                 f"Execute atomic restart framing and verify bus state machine transition.",
                 "modes", stim, resp,
                 450, "high" if m < 10 else "medium", 0.8)

        # 6. Addressing & Slave Scans (50 tests)
        for addr_int in range(8, 58):
            addr_hex = f"0x{addr_int:02X}"
            _add(f"Slave Address Scan Probe {addr_hex} ({periph})",
                 f"Send START + Address {addr_hex} + R/W to map devices on the physical bus.",
                 "addressing", f"I2C_PROBE:{addr_hex}", f"I2C_ACK:{addr_hex}" if addr_int == 0x68 else f"I2C_NACK:{addr_hex}",
                 350, "critical" if addr_hex == "0x68" else "low", 0.85 if addr_hex == "0x68" else 0.4,
                 {"slave_addr": addr_hex})

        # 7. Fault Injections & Error Flags (60 tests)
        faults = ["AF", "BERR", "ARLO", "OVR", "PECERR", "TIMEOUT", "SMBALERT"]
        for f_idx in range(60):
            f_type = faults[f_idx % len(faults)]
            _add(f"Hardware Fault Injection: {f_type} Case #{f_idx+1}",
                 f"Inject simulated hardware fault {f_type} and verify error flag and ISR recovery.",
                 "fault_injection", f"I2C_ERR_TEST:{f_type}", f"I2C_ERR_HANDLED:{f_type}",
                 500, "high", 0.85)

        # 8. Timing & Clock Stretching (50 tests)
        for ms in range(1, 51):
            _add(f"Slave Clock Stretching Tolerance {ms}ms ({periph})",
                 f"Simulate slave holding SCL line LOW for {ms}ms before releasing clock.",
                 "timing", f"I2C_STRETCH_TEST:{ms}", "I2C_STRETCH_OK",
                 400 + ms * 10, "medium", 0.72)

        # 9. Robustness & Bus Recovery (40 tests)
        for r in range(40):
            _add(f"SCL 9-Clock Bus Unfreeze Cycle #{r+1} ({periph})",
                 "Clock out 9 SCL pulses to unfreeze slave state machine holding SDA low.",
                 "recovery", f"I2C_RECOVER_BUS:{r+1}", "I2C_BUS_CLEARED",
                 600, "high", 0.88)

        # 10. Concurrency & Stress Flooding (50 tests)
        for s in range(50):
            _add(f"High-Throughput Burst Stress #{s+1} ({periph})",
                 f"Transmit zero-delay back-to-back transfer stream iteration {s+1}.",
                 "stress", f"I2C_STRESS_BURST:{s+1}", f"I2C_STRESS_OK:{s+1}",
                 700, "high", 0.8)

        return {"test_cases": cases[:510], "_fallback": True}
    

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
            if m.get("ack_failures", 0) > 0:
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "ack_failures",
                    "value": m.get("ack_failures"),
                    "severity": "high",
                    "explanation": "I2C slave NACK received — device not acknowledging address or register write",
                    "possible_causes": ["Missing pull-up resistors (4.7k to 3.3V)", "Wrong slave I2C address", "Slave device unpowered"]
                })
            if m.get("bus_errors", 0) > 0:
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "bus_errors",
                    "value": m.get("bus_errors"),
                    "severity": "high",
                    "explanation": "BERR / ARLO condition detected on I2C bus",
                    "possible_causes": ["Noise spike on SDA/SCL lines", "Multi-master contention", "SDA held LOW by slave"]
                })
        return {
            "anomalies": anomalies,
            "summary": f"{len(anomalies)} I2C anomalies detected",
            "health_score": 1.0 if not anomalies else max(0.0, 1.0 - len(anomalies) * 0.25),
            "_fallback": True
        }

    @staticmethod
    def root_cause_analysis(failed_test: dict, logs: str, mcu_profile: dict, past_failures: list) -> dict:
        p = _get_profile(mcu_profile)
        cat = failed_test.get("category", "")
        causes = {
            "initialization": (f"I2C CCR clock divisor calculated incorrectly or APB1 clock disabled in RCC",
                               f"Verify APB1 frequency = {p['bus_clk_hz'] // 1_000_000}MHz; configure TRISE = APB1_MHz + 1"),
            "addressing":     (f"Slave device not acknowledging on {p['pin_str']}; missing external pull-up resistors",
                               f"Connect 4.7k pull-up resistors from {p['scl_pin']} and {p['sda_pin']} to 3.3V power rail"),
            "data_transfer":  ("Slave buffer full or register address auto-increment not supported",
                               "Add small 50us delay between sequential byte transmissions; verify register map"),
            "timing":         ("Clock stretching held beyond master timeout threshold",
                               "Increase master timeout setting or verify slave firmware interrupt latency"),
            "robustness":     (f"Error flag {p['sr1_af']} or {p['sr1_berr']} not cleared before next transfer",
                               "Read SR1 then write 0 to AF/BERR flags; ensure clean STOP condition generated"),
            "recovery":       ("SDA line remains clamped LOW by hung slave device",
                               f"Execute 9 SCL toggle pulses on {p['scl_pin']} to force slave shift register out of latchup"),
        }
        cause, fix = causes.get(cat, ("I2C transaction failed — NACK or bus timeout", "Check SCL/SDA wiring and verify 4.7k pull-up resistors"))
        return {
            "test_id": failed_test.get("id"),
            "root_cause": cause,
            "confidence": 0.85,
            "evidence": [f"Category: {cat}", f"Peripheral: {p['periph']}", f"Pins: {p['pin_str']}"],
            "suggested_fix": fix,
            "affected_components": [p["periph"], p["scl_pin"], p["sda_pin"]],
            "severity": "high" if cat in ("initialization", "addressing", "data_transfer") else "medium",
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
            "title": "I2C Bus Validation Report",
            "summary": f"{passed}/{total} I2C tests passed ({pass_rate}%). {failed} failures.",
            "total_tests": total,
            "passed": passed, "failed": failed, "blocked": 0,
            "pass_rate": pass_rate,
            "markdown": f"# I2C Validation Report\n\n**Pass Rate:** {pass_rate}% ({passed}/{total} passed)\n",
            "_fallback": True
        }
