"""Deterministic Rule Engine Fallback.

Provides deterministic regex/threshold-based fallbacks for the 8 LLM skills
in case the local Ollama instance is unreachable or fails.

MCU-Aware: test stimulus, expected values, pin names, baud divisors and
register addresses are customised per connected silicon family.
"""
import re
import uuid

# ── MCU Profiles ─────────────────────────────────────────────────────────────
# Each profile defines the concrete hardware parameters used to build
# real, meaningful test cases for that specific silicon family.
MCU_UART_PROFILES = {
    "STM32F103xE": {
        "tx_pin": "PA2",  "rx_pin": "PA3",   # USART2 loopback pins
        "periph": "USART2",
        "apb_clk_hz": 36_000_000,
        "baud_list": [9600, 115200, 921600],
        "dma_support": True,
        "hw_flow": True,
        "stop_bits_list": [1, 2],
        "parity_list": ["N", "E", "O"],
        "brr_115200": "0x0138",              # APB1=36MHz / 115200
        "ore_flag": "SR[3]",
        "fe_flag":  "SR[1]",
        "pe_flag":  "SR[0]",
        "wake_from_stop": True,
    },
    "STM32F4": {
        "tx_pin": "PA2",  "rx_pin": "PA3",
        "periph": "USART2",
        "apb_clk_hz": 42_000_000,
        "baud_list": [9600, 115200, 2_000_000],
        "dma_support": True,
        "hw_flow": True,
        "stop_bits_list": [1, 2],
        "parity_list": ["N", "E", "O"],
        "brr_115200": "0x016D",
        "ore_flag": "SR[3]",
        "fe_flag":  "SR[1]",
        "pe_flag":  "SR[0]",
        "wake_from_stop": True,
    },
    "ESP32": {
        "tx_pin": "GPIO1", "rx_pin": "GPIO3",
        "periph": "UART0",
        "apb_clk_hz": 80_000_000,
        "baud_list": [9600, 115200, 2_000_000],
        "dma_support": False,
        "hw_flow": False,
        "stop_bits_list": [1],
        "parity_list": ["N", "E", "O"],
        "brr_115200": "N/A (clock-divider register)",
        "ore_flag": "UART_STATUS.FRM_ERR",
        "fe_flag":  "UART_STATUS.FRM_ERR",
        "pe_flag":  "UART_STATUS.PARITY_ERR",
        "wake_from_stop": False,
    },
    "RP2040": {
        "tx_pin": "GPIO0", "rx_pin": "GPIO1",
        "periph": "UART0 (PL011)",
        "apb_clk_hz": 125_000_000,
        "baud_list": [9600, 115200, 921600],
        "dma_support": True,
        "hw_flow": False,
        "stop_bits_list": [1, 2],
        "parity_list": ["N", "E", "O"],
        "brr_115200": "IBRD=67, FBRD=52",
        "ore_flag": "UARTRSR[3]",
        "fe_flag":  "UARTRSR[1]",
        "pe_flag":  "UARTRSR[0]",
        "wake_from_stop": False,
    },
}

def _get_profile(mcu_profile: dict) -> dict:
    """Return best-matching MCU profile from the connected board info."""
    target = mcu_profile.get("targetMcu", "")
    for key in MCU_UART_PROFILES:
        if key.lower() in target.lower() or target.lower() in key.lower():
            return MCU_UART_PROFILES[key]
    # Default to STM32F103xE (our test board)
    return MCU_UART_PROFILES["STM32F103xE"]


class RuleEngine:
    """Fallback logic when AI is unavailable."""

    @staticmethod
    def analyze_bsp(driver_files: str, config_files: str, device_tree: str) -> dict:
        """Parse real driver/header content to extract testable UART features."""
        features = []

        # Feature 1 — always present
        features.append({
            "id": "FEAT-001",
            "name": "UART Initialization & Clock Config",
            "category": "initialization",
            "description": "Peripheral init: baud rate divisor, word length, stop bits, parity, oversampling",
            "registers_involved": ["BRR", "CR1", "CR2", "CR3"],
            "risk_level": "high",
            "testable": True
        })

        # Feature 2 — always present
        features.append({
            "id": "FEAT-002",
            "name": "Basic TX/RX Polling",
            "category": "data_transfer",
            "description": "Send and receive raw bytes in blocking/polling mode",
            "registers_involved": ["DR", "SR", "TXE", "RXNE"],
            "risk_level": "high",
            "testable": True
        })

        # Feature 3 — detect interrupt support from driver source
        # Matches bare keywords AND STM32 macro style (USART_CR1_RXNEIE, USART_CR1_TXEIE)
        irq_kws = ["TXEIE", "RXNEIE", "IRQ", "interrupt", "ISR", "isr",
                   "USART_CR1_RXNEIE", "USART_CR1_TXEIE", "NVIC", "nvic",
                   "_IRQHandler", "HAL_UART_IRQHandler"]
        if any(kw in driver_files or kw in config_files for kw in irq_kws):
            features.append({
                "id": "FEAT-003",
                "name": "Interrupt-Driven TX/RX",
                "category": "interrupt",
                "description": "TXEIE/RXNEIE interrupt enable, ISR handler: ORE, NE, FE, PE error flags",
                "registers_involved": ["CR1", "SR", "NVIC"],
                "risk_level": "high",
                "testable": True
            })

        # Feature 4 — DMA
        dma_kws = ["DMA", "dma", "DMAT", "DMAR",
                   "USART_CR3_DMAT", "USART_CR3_DMAR", "HAL_UART_Transmit_DMA"]
        if any(kw in driver_files for kw in dma_kws):
            features.append({
                "id": "FEAT-004",
                "name": "DMA TX/RX Transfer",
                "category": "dma",
                "description": "DMA channel configuration for UART TX and RX circular/normal mode",
                "registers_involved": ["CR3", "DMAT", "DMAR", "DMA_CCR"],
                "risk_level": "medium",
                "testable": True
            })

        # Feature 5 — Flow control
        flow_kws = ["CTSE", "RTSE", "rtscts", "hw_flow", "CTS", "RTS",
                    "USART_CR3_CTSE", "USART_CR3_RTSE", "HAL_RTS", "HAL_CTS"]
        if any(kw in driver_files for kw in flow_kws):
            features.append({
                "id": "FEAT-005",
                "name": "Hardware Flow Control (RTS/CTS)",
                "category": "flow_control",
                "description": "CTS/RTS hardware flow control handshake at high baud rates",
                "registers_involved": ["CR3", "CTSE", "RTSE"],
                "risk_level": "medium",
                "testable": True
            })

        # Feature 6 — baud rate stress
        features.append({
            "id": "FEAT-006",
            "name": "Baud Rate Tolerance & Stress",
            "category": "stress",
            "description": "Baud rate accuracy at 9600/115200/921600, clock drift tolerance +/-2%",
            "registers_involved": ["BRR", "OVER8"],
            "risk_level": "medium",
            "testable": True
        })

        # Feature 7 — error detection (always present in STM32 USART)
        features.append({
            "id": "FEAT-007",
            "name": "Error Detection & Recovery",
            "category": "robustness",
            "description": "Overrun Error (ORE), Framing Error (FE), Noise Error (NE), Parity Error (PE) handling",
            "registers_involved": ["SR", "CR1", "PEIE", "EIE"],
            "risk_level": "high",
            "testable": True
        })

        # Feature 8 — low power / wake-up
        wake_kws = ["WAKE", "RWU", "stop", "sleep", "power", "low_power",
                    "USART_CR1_WAKE", "USART_CR3_WUS", "HAL_UART_WakeupCallback"]
        if any(kw in driver_files for kw in wake_kws):
            features.append({
                "id": "FEAT-008",
                "name": "Low Power & Wake-Up Mode",
                "category": "power",
                "description": "UART wake-up from Stop mode, mute mode, address mark detection",
                "registers_involved": ["CR1", "WAKE", "RWU", "CR3"],
                "risk_level": "low",
                "testable": True
            })

        # Feature 9 — runtime reconfiguration (hal_uart_set_baud / hal_uart_set_parity etc.)
        reconf_kws = ["hal_uart_set_baud", "hal_uart_set_parity", "hal_uart_set_stop",
                      "HAL_UART_Init", "set_baud", "reconfigure", "USART2_BRR"]
        if any(kw in driver_files or kw in config_files for kw in reconf_kws):
            features.append({
                "id": "FEAT-009",
                "name": "Runtime Reconfiguration",
                "category": "reconfiguration",
                "description": "Dynamically change baud rate, parity, and stop bits without full re-init",
                "registers_involved": ["BRR", "CR1", "CR2"],
                "risk_level": "medium",
                "testable": True
            })

        # Feature 10 — error injection (hal_uart_inject_framing_error / inject_parity_error)
        inject_kws = ["inject_framing", "inject_parity", "send_break", "SBK",
                      "USART_CR1_SBK", "hal_uart_inject", "hal_uart_send_break"]
        if any(kw in driver_files for kw in inject_kws):
            features.append({
                "id": "FEAT-010",
                "name": "Error Injection & Break Detection",
                "category": "error_injection",
                "description": "Hardware break generation (SBK), deliberate framing/parity error injection for robustness testing",
                "registers_involved": ["CR1", "SR", "SBK"],
                "risk_level": "high",
                "testable": True
            })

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
                "acceptance_criteria": "No framing errors, response matches expected pattern within timeout"
            })
        return {"requirements": reqs, "_fallback": True}

    @staticmethod
    def generate_test_cases(testable_items: list = None, mcu_profile: dict = None, **kwargs) -> dict:
        p = _get_profile(mcu_profile or {}) if "_get_profile" in globals() else (mcu_profile or {})
        periph = p.get("periph", "USART2")
        pins = f"{p.get('tx_pin', 'PA2')}/{p.get('rx_pin', 'PA3')}"
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=350, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-UART-{idx:03d}",
                "requirement_id": f"REQ-UART-{(idx % 25) + 1:03d}",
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

        # 1. Functional Handshake (50 tests)
        for f in range(50):
            _add(f"UART Echo & Ping Handshake #{f+1} ({periph})",
                 "Send ASCII handshake packet and verify exact loopback echo.",
                 "functional", f"UART_PING:{f+1}", f"UART_PONG:{f+1}",
                 300, "high" if f < 5 else "medium", 0.8)

        # 2. Baud Rate Sweeps (50 tests)
        standard_bauds = [300, 600, 1200, 2400, 4800, 9600, 14400, 19200, 28800, 38400, 57600, 115200, 230400, 460800, 921600, 1000000, 1500000, 2000000, 3000000]
        bauds = list(standard_bauds)
        while len(bauds) < 50: bauds.append(9600 + len(bauds) * 1234)
        for b in bauds[:50]:
            _add(f"Baud Rate Validation {b} Baud ({periph})",
                 f"Configure BRR divisor for {b} baud and verify bit timing accuracy.",
                 "speed", f"INIT:{b}", f"INIT_OK:{b}",
                 400, "critical" if b in (9600, 115200, 921600) else "medium", 0.85, {"baudrate": b})

        # 3. Payload Boundaries & Buffer Saturation (60 tests)
        sizes = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
        while len(sizes) < 60: sizes.append(len(sizes) * 8)
        for sz in sizes[:60]:
            _add(f"Burst FIFO Transfer {sz}-Bytes ({periph})",
                 f"Transmit burst buffer of {sz} bytes and verify RXNE & TXE interrupts.",
                 "boundary", f"BURST:{sz}", f"BURST_OK:{sz}",
                 500 + sz * 2, "high" if sz in (1, 64, 256) else "medium", 0.75)

        # 4. Bit Patterns & Signal Integrity (50 tests)
        patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x5A", "0xA5"]
        while len(patterns) < 50: patterns.append(f"0x{(len(patterns) * 23) & 0xFF:02X}")
        for pat in patterns[:50]:
            _add(f"Bit Transition Stress {pat} ({periph})",
                 f"Transmit alternating bit pattern {pat} to detect inter-symbol interference.",
                 "pattern", f"UART_PATTERN:{pat}", f"UART_PATTERN_OK:{pat}",
                 350, "medium", 0.7)

        # 5. Framing & Parity Modes (50 tests)
        modes = ["8N1", "8E1", "8O1", "7E1", "7O1", "8N2", "8E2", "8O2", "9N1", "9E1"]
        for m_idx in range(50):
            mode_str = modes[m_idx % len(modes)]
            _add(f"Frame Format Verification {mode_str} #{m_idx+1}",
                 f"Configure UART for {mode_str} frame format and verify parity bit check.",
                 "modes", f"UART_MODE:{mode_str}", f"UART_MODE_OK:{mode_str}",
                 400, "high", 0.8)

        # 6. Channels & Pin Alternate Functions (50 tests)
        for ch in range(50):
            _add(f"Channel Flow Control / Pin Routing #{ch+1} ({periph})",
                 f"Verify CTS/RTS hardware flow control toggle and DMA channel stream {ch+1}.",
                 "addressing", f"FLOW:{115200}:{ch+1}", "FLOW_OK",
                 450, "medium", 0.7)

        # 7. Hardware Fault Injections (60 tests)
        faults = ["FE", "PE", "ORE", "NE", "BREAK", "IDLE_TIMEOUT", "BUFFER_OVERFLOW"]
        for f_idx in range(60):
            fault = faults[f_idx % len(faults)]
            _add(f"Fault Injection: {fault} Error Injection #{f_idx+1}",
                 f"Inject intentional {fault} condition on RX line and verify error flag asserted.",
                 "fault_injection", f"ERR:{fault}", f"ERR_DETECTED:{fault}",
                 500, "high", 0.88)

        # 8. Inter-byte Timing & Deadlines (50 tests)
        for ms in range(1, 51):
            _add(f"Inter-byte Silence Timeout {ms}ms ({periph})",
                 f"Measure receiver timeout handling when gap between bytes reaches {ms}ms.",
                 "timing", f"UART_GAP_TEST:{ms}", "UART_GAP_OK",
                 300 + ms * 10, "medium", 0.65)

        # 9. Recovery & Auto-Baud Lock (40 tests)
        for r in range(40):
            _add(f"Auto-Baud / FIFO Recovery Cycle #{r+1} ({periph})",
                 "Clear receiver overrun error, reset FIFO pointers, and resume communications.",
                 "recovery", f"UART_RECOVER:{r+1}", "UART_RECOVER_OK",
                 500, "high", 0.85)

        # 10. Concurrency & High-Throughput Stress (50 tests)
        for s in range(50):
            _add(f"Full-Duplex Maximum Throughput Stress #{s+1}",
                 f"Sustained simultaneous TX and RX continuous packet loop {s+1}.",
                 "stress", f"STRESS:{115200}:{s+1}", f"STRESS_OK:{115200}",
                 600, "high", 0.82)

        return {"test_cases": cases[:510], "_fallback": True}
    

    @staticmethod
    def prioritize_tests(test_cases: list, past_results: list) -> dict:
        """Prioritise by severity -> past_failures -> risk_score."""
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        # Build set of previously-failed test IDs
        prev_failed = {r.get("test_id") for r in past_results if r.get("status") == "FAIL"}

        def _score(tc):
            sev = severity_order.get(tc.get("severity", "medium"), 2)
            was_failing = 0 if tc.get("id") in prev_failed else 1
            risk = 1.0 - tc.get("risk_score", 0.5)
            return (was_failing, sev, risk)

        sorted_cases = sorted(test_cases, key=_score)
        prioritized = []
        for rank, tc in enumerate(sorted_cases, 1):
            reason = "High severity"
            if tc.get("id") in prev_failed:
                reason = "Previously failed — regression risk"
            elif tc.get("risk_score", 0) >= 0.8:
                reason = "High risk score"
            prioritized.append({
                "test_id": tc.get("id"),
                "priority_rank": rank,
                "score": round(tc.get("risk_score", 0.5), 2),
                "reason": reason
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
            if m.get("error_count", 0) > 0:
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "error_count",
                    "value": m.get("error_count"),
                    "expected_range": "0",
                    "severity": "high",
                    "explanation": "Framing/parity errors detected on UART bus",
                    "possible_causes": ["Baud rate mismatch", "Cable noise", "Voltage level mismatch", "Missing loopback jumper"]
                })
            if m.get("rtt_ms", 0) > 500:
                anomalies.append({
                    "timestamp": m.get("timestamp"),
                    "metric": "rtt_ms",
                    "value": m.get("rtt_ms"),
                    "expected_range": "<200",
                    "severity": "medium",
                    "explanation": "Response latency exceeds 500ms",
                    "possible_causes": ["Firmware busy loop", "ISR blocked", "DMA not configured"]
                })
        return {
            "anomalies": anomalies,
            "summary": f"Rule-based scan: {len(anomalies)} anomalies detected",
            "health_score": 1.0 if not anomalies else max(0.0, 1.0 - len(anomalies) * 0.2),
            "_fallback": True
        }

    @staticmethod
    def root_cause_analysis(failed_test: dict, logs: str, mcu_profile: dict, past_failures: list) -> dict:
        p = _get_profile(mcu_profile)
        cat = failed_test.get("category", "")
        causes = {
            "initialization":  ("BRR register value incorrect or APB clock not enabled (RCC_APB1ENR/APB2ENR)",
                                f"Check RCC_APB1ENR bit for {p['periph']}; verify BRR = APB_CLK/baud = {p.get('brr_115200','N/A')} for 115200"),
            "data_transfer":   ("DR register not read before next byte, causing overrun on RX FIFO",
                                f"Ensure firmware reads {p['periph']}_DR on each RXNE; add loopback jumper {p['tx_pin']}->{p['rx_pin']}"),
            "interrupt":       ("ISR not installed or NVIC priority too low causing interrupt masking",
                                f"Set NVIC priority ≤ 5 for {p['periph']} IRQ; verify RXNEIE bit set in CR1"),
            "dma":             ("DMA channel not linked to UART peripheral — DMAT/DMAR bits not set in CR3",
                                f"Set DMAT bit in {p['periph']}_CR3; configure DMA CCR: MEM2MEM=0, CIRC=0, MINC=1"),
            "flow_control":    ("CTS pin not wired or CTSE not enabled — TX proceeds even when buffer full",
                                "Wire CTS/RTS lines; set CTSE+RTSE in CR3; verify at 921600 baud"),
            "stress":          ("BRR rounding error at non-standard baud rates causing >2% clock drift",
                                f"Use OVER8 mode for high baud rates; compute BRR = 2×APB_CLK/baud when OVER8=1"),
            "robustness":      (f"Error flag {p['ore_flag']} not cleared — subsequent reads return garbage",
                                f"Clear {p['ore_flag']} by reading SR then DR; enable EIE in CR3 for DMA mode"),
            "power":           ("MCU did not re-initialise PLLs after Stop mode exit, causing wrong baud rate",
                                "After WAKEUP, call SystemClock_Config() before re-initialising UART"),
        }
        cause, fix = causes.get(cat, ("Unknown failure mode — inspect raw logs", "Check hardware connections and firmware logic"))
        return {
            "test_id": failed_test.get("id"),
            "root_cause": cause,
            "confidence": 0.75,
            "evidence": [f"Category: {cat}", f"MCU: {mcu_profile.get('targetMcu','Unknown')}", f"Peripheral: {p['periph']}"],
            "suggested_fix": fix,
            "affected_components": [p["periph"], p["tx_pin"], p["rx_pin"]],
            "similar_past_issues": [r.get("test_id") for r in past_failures[:3] if r.get("category") == cat],
            "severity": "high" if cat in ("initialization", "data_transfer", "robustness") else "medium",
            "category": cat,
            "_fallback": True
        }

    @staticmethod
    def generate_report(all_results: dict) -> dict:
        tests = all_results.get("tests", [])
        total = len(tests)
        passed = sum(1 for t in tests if t.get("status") == "PASS")
        failed = sum(1 for t in tests if t.get("status") == "FAIL")
        blocked = sum(1 for t in tests if t.get("status") == "BLOCKED")
        pass_rate = round(passed / total * 100, 1) if total > 0 else 0.0
        return {
            "title": "UART Validation Report",
            "summary": f"{passed}/{total} tests passed ({pass_rate}%). {failed} failed, {blocked} blocked.",
            "total_tests": total,
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "pass_rate": pass_rate,
            "sections": [
                {"heading": "Results Summary", "content": f"Pass Rate: {pass_rate}%"},
                {"heading": "Failed Tests", "content": ", ".join(t.get("id","") for t in tests if t.get("status")=="FAIL") or "None"},
            ],
            "recommendations": [
                "Ensure loopback jumper is fitted between TX and RX pins.",
                "Verify APB clock configuration matches BRR divisor.",
                "Enable Ollama for deeper AI-driven root cause analysis.",
            ] if failed > 0 else ["All tests passed. System is nominal."],
            "markdown": f"# UART Validation Report\n\n**Pass Rate:** {pass_rate}%  \n**Total:** {total}  **Passed:** {passed}  **Failed:** {failed}  **Blocked:** {blocked}\n",
            "_fallback": True
        }
