"""Deterministic Rule Engine for SPI Peripheral Validation.

Provides deterministic regex/threshold-based fallbacks for SPI AI skills
in case the local Ollama instance is unreachable or fails.

MCU-Aware: test stimulus, expected responses, pin names, clock prescalers,
modes (0, 1, 2, 3) and register flags are tailored per connected silicon family.
"""
import re
import uuid

# ── MCU SPI Profiles ─────────────────────────────────────────────────────────
MCU_SPI_PROFILES = {
    "STM32F103xE": {
        "periph": "SPI1",
        "bus_clk_hz": 72_000_000,
        "nss_pin": "PA4", "sck_pin": "PA5", "miso_pin": "PA6", "mosi_pin": "PA7",
        "pin_str": "PA4(CS)/PA5(SCK)/PA6(MISO)/PA7(MOSI)",
        "modes": [0, 1, 2, 3],
        "prescalers": [2, 4, 8, 16, 32, 64, 128, 256],
        "max_speed_hz": 18_000_000, # 72MHz / 4
        "dma_support": True,
        "crc_hardware": True,
        "sr_txe": "SR[1]", "sr_rxne": "SR[0]", "sr_bsy": "SR[7]",
        "modf_flag": "SR[5]", "ovr_flag": "SR[6]",
    },
    "STM32F4": {
        "periph": "SPI1",
        "bus_clk_hz": 84_000_000,
        "nss_pin": "PA4", "sck_pin": "PA5", "miso_pin": "PA6", "mosi_pin": "PA7",
        "pin_str": "PA4(CS)/PA5(SCK)/PA6(MISO)/PA7(MOSI)",
        "modes": [0, 1, 2, 3],
        "prescalers": [2, 4, 8, 16, 32, 64, 128, 256],
        "max_speed_hz": 42_000_000,
        "dma_support": True,
        "crc_hardware": True,
        "sr_txe": "SR[1]", "sr_rxne": "SR[0]", "sr_bsy": "SR[7]",
        "modf_flag": "SR[5]", "ovr_flag": "SR[6]",
    },
    "ESP32": {
        "periph": "SPI2 (HSPI)",
        "bus_clk_hz": 80_000_000,
        "nss_pin": "GPIO15", "sck_pin": "GPIO14", "miso_pin": "GPIO12", "mosi_pin": "GPIO13",
        "pin_str": "GPIO15(CS)/14(SCK)/12(MISO)/13(MOSI)",
        "modes": [0, 1, 2, 3],
        "prescalers": [2, 4, 8, 16],
        "max_speed_hz": 40_000_000,
        "dma_support": True,
        "crc_hardware": False,
        "sr_txe": "SPI_TRANS_DONE", "sr_rxne": "SPI_TRANS_DONE", "sr_bsy": "SPI_BUSY",
        "modf_flag": "N/A", "ovr_flag": "N/A",
    },
    "RP2040": {
        "periph": "SPI0",
        "bus_clk_hz": 125_000_000,
        "nss_pin": "GPIO17", "sck_pin": "GPIO18", "miso_pin": "GPIO16", "mosi_pin": "GPIO19",
        "pin_str": "GPIO17(CS)/18(SCK)/16(MISO)/19(MOSI)",
        "modes": [0, 1, 2, 3],
        "prescalers": [2, 4, 8, 16, 32],
        "max_speed_hz": 62_500_000,
        "dma_support": True,
        "crc_hardware": False,
        "sr_txe": "SSPSR[1]", "sr_rxne": "SSPSR[2]", "sr_bsy": "SSPSR[4]",
        "modf_flag": "N/A", "ovr_flag": "SSPRIS[0]",
    },
}

def _get_profile(mcu_profile: dict) -> dict:
    target = mcu_profile.get("targetMcu", "")
    for key in MCU_SPI_PROFILES:
        if key.lower() in target.lower() or target.lower() in key.lower():
            return MCU_SPI_PROFILES[key]
    return MCU_SPI_PROFILES["STM32F103xE"]


class RuleEngine:
    """Fallback logic for SPI agent when AI model is unavailable."""

    @staticmethod
    def analyze_bsp(driver_files: str, config_files: str, device_tree: str) -> dict:
        features = [
            {
                "id": "FEAT-SPI-001",
                "name": "SPI Master Initialization & Clock Config",
                "category": "initialization",
                "description": "Initialize SPI Master with configurable prescaler, CPOL, CPHA, 8/16-bit frames",
                "registers_involved": ["CR1", "CR2", "SR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-SPI-002",
                "name": "Full-Duplex Polling Transfer",
                "category": "data_transfer",
                "description": "Synchronous bidirectional byte transmission via TXE/RXNE polling",
                "registers_involved": ["DR", "SR", "TXE", "RXNE"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-SPI-003",
                "name": "SPI Modes 0, 1, 2, 3 Validation",
                "category": "timing",
                "description": "Clock polarity (CPOL) and clock phase (CPHA) shift combinations",
                "registers_involved": ["CR1", "CPOL", "CPHA"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-SPI-004",
                "name": "High-Speed Clock Prescaler Stress",
                "category": "stress",
                "description": "Validate SPI operation from lowest prescaler (/256) to maximum speed (/2)",
                "registers_involved": ["CR1", "BR"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-SPI-005",
                "name": "DMA Circular/Normal Stream Transfer",
                "category": "dma",
                "description": "DMA channel TX and RX streaming without CPU polling",
                "registers_involved": ["CR2", "TXDMAEN", "RXDMAEN"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-SPI-006",
                "name": "Overrun & Mode Fault Error Recovery",
                "category": "robustness",
                "description": "Handle OVR (Overrun) and MODF (Mode Fault) flags and recover bus",
                "registers_involved": ["SR", "CR1", "CR2"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-SPI-007",
                "name": "JEDEC Flash ID Read Probe",
                "category": "device_probe",
                "description": "Send command 0x9F to read JEDEC manufacturer ID from slave device",
                "registers_involved": ["DR", "SR"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-SPI-008",
                "name": "Hardware CRC Generation & Checking",
                "category": "integrity",
                "description": "Hardware CRC8/CRC16 calculation and polynomial verification",
                "registers_involved": ["CR1", "CRCPR", "RXCRCR", "TXCRCR"],
                "risk_level": "low",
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
                "acceptance_criteria": "MISO data valid, no OVR or MODF errors, clock timing meets spec"
            })
        return {"requirements": reqs, "_fallback": True}

    @staticmethod
    def generate_test_cases(testable_items: list = None, mcu_profile: dict = None, **kwargs) -> dict:
        p = _get_profile(mcu_profile or {}) if "_get_profile" in globals() else (mcu_profile or {})
        periph = p.get("periph", "SPI1")
        pins = p.get("pin_str", "PA4(CS)/PA5(SCK)/PA6(MISO)/PA7(MOSI)")
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=350, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-SPI-{idx:03d}",
                "requirement_id": f"REQ-SPI-{(idx % 25) + 1:03d}",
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

        # 1. Functional Handshake & Echo (50 tests)
        for f in range(50):
            _add(f"SPI Full-Duplex Ping Echo #{f+1} ({periph})",
                 f"Transmit full-duplex sync word and verify slave loopback response on MISO line.",
                 "functional", f"SPI_PING:{f+1}", f"SPI_PONG:{f+1}",
                 300, "high" if f < 5 else "medium", 0.8)

        # 2. Clock Prescaler & Frequency Sweeps (50 tests)
        prescalers = [2, 4, 8, 16, 32, 64, 128, 256]
        speeds = [100000, 250000, 500000, 1000000, 2000000, 4000000, 8000000, 10000000, 12000000, 18000000, 24000000, 36000000, 42000000]
        while len(speeds) < 50: speeds.append(speeds[-1] + 500000)
        for s_idx, spd in enumerate(speeds[:50]):
            psc = prescalers[s_idx % len(prescalers)]
            _add(f"SPI Clock Prescaler Div{psc} ({spd//1000}kHz)",
                 f"Configure SPI CR1 BR[2:0] to Prescaler /{psc} and verify SCK waveform frequency.",
                 "speed", f"SPI_CLK_DIV:{psc}:{spd}", f"SPI_CLK_OK:{psc}",
                 400, "critical" if psc in (2, 256) else "medium", 0.85, {"speed_hz": spd, "prescaler": psc})

        # 3. Burst Buffer & Boundary Limits (60 tests)
        sizes = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024]
        while len(sizes) < 60: sizes.append(sizes[-1] + 64)
        for sz in sizes[:60]:
            _add(f"SPI Burst Buffer Transfer {sz}-Bytes ({periph})",
                 f"Transmit {sz} bytes in back-to-back stream and monitor TXE/RXNE buffer flags.",
                 "boundary", f"SPI_BURST:{sz}", f"SPI_BURST_OK:{sz}",
                 450 + sz // 2, "high" if sz in (1, 64, 1024) else "medium", 0.75, {"burst_size": sz})

        # 4. Bit Transition Patterns & Inter-Symbol Stress (50 tests)
        patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x5A", "0xA5"]
        while len(patterns) < 50: patterns.append(f"0x{(len(patterns) * 29) & 0xFF:02X}")
        for pat in patterns[:50]:
            _add(f"SPI Bit Transition Stress {pat} ({periph})",
                 f"Transmit alternating bit pattern {pat} to detect inter-symbol interference and clock phase jitter.",
                 "pattern", f"SPI_PAT:{pat}", f"SPI_PAT_OK:{pat}",
                 350, "medium", 0.7, {"pattern": pat})

        # 5. SPI Modes 0, 1, 2, 3 & Frame Formats (50 tests)
        modes = [
            (0, 0, "Mode 0: CPOL=0, CPHA=0 (Sample on Leading Edge)"),
            (0, 1, "Mode 1: CPOL=0, CPHA=1 (Sample on Trailing Edge)"),
            (1, 0, "Mode 2: CPOL=1, CPHA=0 (Sample on Leading Edge)"),
            (1, 1, "Mode 3: CPOL=1, CPHA=1 (Sample on Trailing Edge)"),
        ]
        for m_idx in range(50):
            cpol, cpha, m_desc = modes[m_idx % len(modes)]
            dff = 16 if (m_idx % 2 == 1) else 8
            _add(f"SPI Mode CPOL={cpol} CPHA={cpha} {dff}-bit Frame #{m_idx+1}",
                 f"Validate SPI timing with CPOL={cpol}, CPHA={cpha}, DFF={dff}-bit frame format: {m_desc}.",
                 "modes", f"SPI_MODE:CPOL={cpol}:CPHA={cpha}:DFF={dff}", f"SPI_MODE_OK:{cpol}_{cpha}_{dff}",
                 400, "high", 0.8, {"cpol": cpol, "cpha": cpha, "dff": dff})

        # 6. Chip Select (NSS/CS) Addressing & Multi-Slave Routing (50 tests)
        for cs_idx in range(50):
            cs_id = cs_idx % 4
            mgmt = "Hardware" if cs_idx % 2 == 0 else "Software_GPIO"
            _add(f"Chip Select CS{cs_id} ({mgmt}) Routing #{cs_idx+1}",
                 f"Assert slave select line CS{cs_id} via {mgmt} control, transfer payload, and verify de-assertion.",
                 "addressing", f"SPI_CS_SELECT:{cs_id}:{mgmt}", f"SPI_CS_OK:{cs_id}",
                 350, "high" if cs_id == 0 else "medium", 0.75, {"cs_channel": cs_id, "cs_management": mgmt})

        # 7. Fault Injection & Error Flag Handling (60 tests)
        fault_types = [
            ("OVR", "Overrun Error: Data received while RXNE is still high"),
            ("MODF", "Mode Fault: Multi-master conflict, NSS pulled low in master mode"),
            ("CRCERR", "CRC Check Failure: Mismatch between received CRC and calculated polynomial"),
            ("UNDERRUN", "Underrun Error: Slave transmission requested before TXE loaded"),
            ("DESELECT_MID_BYTE", "NSS prematurely deasserted mid-byte transfer"),
            ("FLOATING_MISO", "High-impedance floating MISO line detected as stuck high (0xFF)"),
        ]
        for flt_idx in range(60):
            flt_name, flt_desc = fault_types[flt_idx % len(fault_types)]
            _add(f"Fault Injection: {flt_name} Verification #{flt_idx+1}",
                 f"Deliberately inject {flt_name} condition ({flt_desc}) and verify interrupt flag and recovery.",
                 "fault", f"SPI_INJECT_FAULT:{flt_name}:{flt_idx+1}", f"SPI_FAULT_CAPTURED:{flt_name}",
                 450, "critical" if flt_name in ("MODF", "OVR") else "high", 0.9, {"fault_type": flt_name})

        # 8. Timing, Setup/Hold & Latency Validation (50 tests)
        for t_idx in range(50):
            nss_setup_ns = 20 + t_idx * 15
            nss_hold_ns = 20 + t_idx * 15
            _add(f"SPI NSS Setup {nss_setup_ns}ns & Hold {nss_hold_ns}ns #{t_idx+1}",
                 f"Validate CS assertion setup ({nss_setup_ns}ns) and hold ({nss_hold_ns}ns) margin before/after SCK clock trains.",
                 "timing", f"SPI_TIMING:SETUP={nss_setup_ns}:HOLD={nss_hold_ns}", f"SPI_TIMING_OK:{nss_setup_ns}",
                 400, "high" if nss_setup_ns < 50 else "medium", 0.75, {"setup_ns": nss_setup_ns, "hold_ns": nss_hold_ns})

        # 9. Error Recovery & Bus Reset (40 tests)
        for r_idx in range(40):
            rec_type = ["CLEAR_OVR_BY_READ", "SPE_DISABLE_ENABLE", "SOFTWARE_BUS_RESET", "DMA_FIFO_FLUSH"][r_idx % 4]
            _add(f"SPI Error Recovery via {rec_type} #{r_idx+1}",
                 f"Trigger recovery action {rec_type} following forced fault condition and verify clean communication restored.",
                 "recovery", f"SPI_RECOVER:{rec_type}", f"SPI_RECOVERY_OK:{rec_type}",
                 500, "high", 0.85, {"recovery_type": rec_type})

        # 10. Stress & Continuous Streaming (50 tests)
        for s_idx in range(50):
            packets = 100 + s_idx * 50
            _add(f"SPI Continuous Stream Stress {packets} Packets #{s_idx+1}",
                 f"Execute sustained uninterrupted stream of {packets} SPI frames with zero inter-byte dead-time.",
                 "stress", f"SPI_STRESS:{packets}", f"SPI_STRESS_OK:{packets}",
                 600, "critical" if s_idx > 40 else "high", 0.8, {"stream_packets": packets})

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
            if m.get("miso_floating"):
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "miso_state",
                    "value": "0xFF",
                    "severity": "high",
                    "explanation": "MISO pin floating high — slave not driving bus",
                    "possible_causes": ["Chip select (CS) not asserted", "Loose jumper wire", "Slave unpowered"]
                })
            if m.get("rtt_ms", 0) > 300:
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "latency",
                    "value": m.get("rtt_ms"),
                    "severity": "medium",
                    "explanation": f"SPI transaction latency ({m.get('rtt_ms')}ms) exceeds normal bounds",
                    "possible_causes": ["CPU interrupt starvation", "DMA queue delay"]
                })
        return {
            "anomalies": anomalies,
            "summary": f"{len(anomalies)} SPI anomalies detected",
            "health_score": 1.0 if not anomalies else max(0.0, 1.0 - len(anomalies) * 0.25),
            "_fallback": True
        }

    @staticmethod
    def root_cause_analysis(failed_test: dict, logs: str, mcu_profile: dict, past_failures: list) -> dict:
        p = _get_profile(mcu_profile)
        cat = failed_test.get("category", "")
        causes = {
            "initialization": (f"SPI prescaler or pin alternate function CRL/CRH configuration invalid on {p['nss_pin']}/{p['sck_pin']}",
                               f"Verify AFIO clock enabled in RCC_APB2ENR; configure {p['sck_pin']} as AF Push-Pull 50MHz"),
            "data_transfer":  (f"MISO pin ({p['miso_pin']}) floating or loopback jumper disconnected from {p['mosi_pin']}",
                               f"Connect jumper wire between {p['mosi_pin']} (MOSI) and {p['miso_pin']} (MISO) for loopback testing"),
            "timing":         ("Clock polarity/phase mismatch between master and slave mode settings",
                               "Ensure CPOL and CPHA in SPI_CR1 match slave device SPI mode (0, 1, 2, or 3)"),
            "stress":         ("Clock frequency exceeds board trace capabilities or slave max clock",
                               f"Increase prescaler in SPI_CR1 to reduce SPI clock frequency below {p['max_speed_hz'] // 1_000_000}MHz"),
            "dma":            ("DMA channel not linked to SPI peripheral; TXDMAEN/RXDMAEN not set in CR2",
                               "Enable TXDMAEN/RXDMAEN in SPI_CR2 and verify DMA channel memory addresses"),
            "device_probe":   ("Slave device not responding to JEDEC probe command 0x9F",
                               f"Verify NSS pin {p['nss_pin']} is pulled LOW during transaction; check slave power rail"),
        }
        cause, fix = causes.get(cat, ("SPI transfer failed — unexpected response payload", "Inspect logic analyzer captures and verify pin wiring"))
        return {
            "test_id": failed_test.get("id"),
            "root_cause": cause,
            "confidence": 0.85,
            "evidence": [f"Category: {cat}", f"Peripheral: {p['periph']}", f"Pins: {p['pin_str']}"],
            "suggested_fix": fix,
            "affected_components": [p["periph"], p["nss_pin"], p["sck_pin"], p["miso_pin"], p["mosi_pin"]],
            "severity": "high" if cat in ("initialization", "data_transfer") else "medium",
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
            "title": "SPI Bus Validation Report",
            "summary": f"{passed}/{total} SPI tests passed ({pass_rate}%). {failed} failures.",
            "total_tests": total,
            "passed": passed, "failed": failed, "blocked": 0,
            "pass_rate": pass_rate,
            "markdown": f"# SPI Validation Report\n\n**Pass Rate:** {pass_rate}% ({passed}/{total} passed)\n",
            "_fallback": True
        }
