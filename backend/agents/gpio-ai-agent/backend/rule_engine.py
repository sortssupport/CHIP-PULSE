"""Deterministic Rule Engine for GPIO Peripheral Validation.

Provides deterministic regex/threshold-based fallbacks for GPIO AI skills
in case the local Ollama instance is unreachable or fails.

MCU-Aware: pin assignments (PC13 LED, PA0 EXTI, PA1/PA2 loopback),
speed configurations (2MHz, 10MHz, 50MHz), and atomic registers (BSRR, BRR, ODR, IDR)
are tailored per connected silicon family.
"""
import re
import uuid

# ── MCU GPIO Profiles ────────────────────────────────────────────────────────
MCU_GPIO_PROFILES = {
    "STM32F103xE": {
        "led_pin": "PC13", "btn_pin": "PA0",
        "loop_out": "PA1", "loop_in": "PA2",
        "pin_str": "PC13(LED)/PA0(EXTI)/PA1(OUT)/PA2(IN)",
        "registers": ["CRL", "CRH", "IDR", "ODR", "BSRR", "BRR"],
        "exti_line": "EXTI0",
        "speeds": ["2MHz", "10MHz", "50MHz"],
    },
    "STM32F4": {
        "led_pin": "PD12", "btn_pin": "PA0",
        "loop_out": "PA1", "loop_in": "PA2",
        "pin_str": "PD12(LED)/PA0(EXTI)/PA1(OUT)/PA2(IN)",
        "registers": ["MODER", "OTYPER", "OSPEEDR", "PUPDR", "IDR", "ODR", "BSRR"],
        "exti_line": "EXTI0",
        "speeds": ["Low(2MHz)", "Medium(25MHz)", "Fast(50MHz)", "High(100MHz)"],
    },
    "ESP32": {
        "led_pin": "GPIO2", "btn_pin": "GPIO0",
        "loop_out": "GPIO4", "loop_in": "GPIO5",
        "pin_str": "GPIO2(LED)/GPIO0(BOOT)/GPIO4(OUT)/GPIO5(IN)",
        "registers": ["GPIO_ENABLE", "GPIO_OUT", "GPIO_IN", "GPIO_STATUS"],
        "exti_line": "GPIO_INTR",
        "speeds": ["Standard"],
    },
    "RP2040": {
        "led_pin": "GPIO25", "btn_pin": "GPIO20",
        "loop_out": "GPIO14", "loop_in": "GPIO15",
        "pin_str": "GPIO25(LED)/GPIO20(BTN)/GPIO14(OUT)/GPIO15(IN)",
        "registers": ["GPIO_OUT", "GPIO_IN", "GPIO_OE", "GPIO_CTRL"],
        "exti_line": "IO_BANK0_INTR",
        "speeds": ["Slow Slew", "Fast Slew"],
    },
}

def _get_profile(mcu_profile: dict) -> dict:
    target = mcu_profile.get("targetMcu", "")
    for key in MCU_GPIO_PROFILES:
        if key.lower() in target.lower() or target.lower() in key.lower():
            return MCU_GPIO_PROFILES[key]
    return MCU_GPIO_PROFILES["STM32F103xE"]


class RuleEngine:
    """Fallback logic for GPIO agent when AI model is unavailable."""

    @staticmethod
    def analyze_bsp(driver_files: str, config_files: str, device_tree: str) -> dict:
        features = [
            {
                "id": "FEAT-GPIO-001",
                "name": "GPIO Pin Mode & Direction Config",
                "category": "initialization",
                "description": "Configure Input (Floating/PullUp/PullDown) and Output (PushPull/OpenDrain) modes",
                "registers_involved": ["CRL", "CRH", "MODER"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-GPIO-002",
                "name": "Output Drive High & Low Toggle",
                "category": "output_drive",
                "description": "Drive pin HIGH (Vdd 3.3V) and LOW (GND 0V) and verify state via ODR/IDR",
                "registers_involved": ["ODR", "IDR", "BSRR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-GPIO-003",
                "name": "Pin Loopback Readback (Out to In)",
                "category": "data_transfer",
                "description": "Output bit pattern on TX pin and verify mirrored bit pattern on coupled RX pin",
                "registers_involved": ["ODR", "IDR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-GPIO-004",
                "name": "Atomic Bit Set/Reset Register (BSRR/BRR)",
                "category": "atomic_ops",
                "description": "Set and reset individual pin bits atomically without read-modify-write hazard",
                "registers_involved": ["BSRR", "BRR"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-GPIO-005",
                "name": "External Interrupt (EXTI) Edge Trigger",
                "category": "interrupt",
                "description": "Configure EXTI on rising and falling edge; verify ISR handler trigger",
                "registers_involved": ["EXTI_IMR", "EXTI_RTSR", "EXTI_FTSR", "EXTI_PR"],
                "risk_level": "high",
                "testable": True
            },
            {
                "id": "FEAT-GPIO-006",
                "name": "High-Frequency Slew Rate & Speed Stress",
                "category": "stress",
                "description": "Stress GPIO toggle at maximum output speed setting (50MHz)",
                "registers_involved": ["CRL", "CRH"],
                "risk_level": "medium",
                "testable": True
            },
            {
                "id": "FEAT-GPIO-007",
                "name": "Open-Drain Mode with External Pull-Up",
                "category": "robustness",
                "description": "Drive open-drain line LOW and release HIGH via pull-up resistor",
                "registers_involved": ["ODR", "IDR"],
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
                "acceptance_criteria": "Pin state matches expected logic level (0 or 1), interrupt fires within 10us"
            })
        return {"requirements": reqs, "_fallback": True}

    @staticmethod
    def generate_test_cases(testable_items: list = None, mcu_profile: dict = None, **kwargs) -> dict:
        p = _get_profile(mcu_profile or {}) if "_get_profile" in globals() else (mcu_profile or {})
        periph = "GPIO"
        pins = p.get("pin_str", "PC13(LED)/PA0(EXTI)/PA1(OUT)/PA2(IN)")
        cases = []
        idx = 1

        def _add(name, desc, cat, stim, resp, timeout_ms=300, sev="medium", risk=0.7, extra=None):
            nonlocal idx
            tc = {
                "id": f"TC-GPIO-{idx:03d}",
                "requirement_id": f"REQ-GPIO-{(idx % 25) + 1:03d}",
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

        # 1. Functional Pin Toggles & Readback (50 tests)
        for f in range(50):
            target_pin = f"PA{f % 16}"
            level = 1 if f % 2 == 1 else 0
            _add(f"GPIO Pin {target_pin} Atomic Write & Readback #{f+1}",
                 f"Assert logic {level} on {target_pin} via BSRR/BRR and read back state via IDR.",
                 "functional", f"GPIO_SET:{target_pin}:{level}", f"GPIO_VAL:{target_pin}:{level}",
                 250, "high" if f < 5 else "medium", 0.75, {"pin": target_pin, "level": level})

        # 2. Slew Rate & Frequency Switching (50 tests)
        speeds = ["2MHz_Low", "10MHz_Medium", "50MHz_High"]
        for s_idx in range(50):
            spd = speeds[s_idx % len(speeds)]
            pin = f"PB{s_idx % 16}"
            _add(f"GPIO Slew Rate Config {spd} ({pin}) #{s_idx+1}",
                 f"Configure OSPEEDR / CRL/CRH MODE bits for {spd} slew rate and verify output rise time.",
                 "speed", f"GPIO_SPEED:{pin}:{spd}", f"GPIO_SPEED_OK:{pin}:{spd}",
                 300, "critical" if "50MHz" in spd else "medium", 0.8, {"pin": pin, "speed_grade": spd})

        # 3. Port Bitmask & Boundary Limits (60 tests)
        port_masks = [0x0000, 0xFFFF, 0x0001, 0x8000, 0x5555, 0xAAAA, 0x00FF, 0xFF00, 0x0F0F, 0xF0F0]
        while len(port_masks) < 60: port_masks.append((len(port_masks) * 0x1357) & 0xFFFF)
        for m_idx, mask in enumerate(port_masks[:60]):
            _add(f"GPIO Port 16-bit Parallel Mask 0x{mask:04X} #{m_idx+1}",
                 f"Write 16-bit word 0x{mask:04X} directly to GPIO ODR and verify atomic parallel bit update.",
                 "boundary", f"GPIO_PORT_WRITE:0x{mask:04X}", f"GPIO_PORT_VAL:0x{mask:04X}",
                 350, "high" if mask in (0x0000, 0xFFFF) else "medium", 0.75, {"mask": hex(mask)})

        # 4. Walking 1s & Walking 0s Patterns (50 tests)
        for pat_idx in range(50):
            bit = pat_idx % 16
            is_walk_1 = (pat_idx % 2 == 0)
            pat_val = (1 << bit) if is_walk_1 else (~(1 << bit) & 0xFFFF)
            pat_name = f"Walking {'1' if is_walk_1 else '0'} (Bit {bit})"
            _add(f"GPIO Signal Integrity {pat_name} #{pat_idx+1}",
                 f"Drive Port ODR with {pat_name} (0x{pat_val:04X}) to test adjacent pin crosstalk and parasitic capacitance.",
                 "pattern", f"GPIO_PATTERN:0x{pat_val:04X}", f"GPIO_PATTERN_OK:0x{pat_val:04X}",
                 300, "medium", 0.7, {"pattern": hex(pat_val), "bit": bit})

        # 5. Pin Drive Modes & Pull Configurations (50 tests)
        modes = ["PushPull", "OpenDrain", "PullUp", "PullDown", "FloatingInput", "Analog"]
        for md_idx in range(50):
            mode = modes[md_idx % len(modes)]
            pin = f"PA{md_idx % 16}"
            _add(f"GPIO Drive Mode {mode} on {pin} #{md_idx+1}",
                 f"Configure {pin} in {mode} configuration and verify bias voltage and input/output behavior.",
                 "modes", f"GPIO_MODE:{pin}:{mode}", f"GPIO_MODE_OK:{pin}:{mode}",
                 350, "high" if mode in ("OpenDrain", "Analog") else "medium", 0.8, {"pin": pin, "mode": mode})

        # 6. Alternate Function & Pin Multiplexing (50 tests)
        for af_idx in range(50):
            pin = f"PA{af_idx % 16}"
            af_num = af_idx % 8
            _add(f"GPIO Alternate Function AF{af_num} on {pin} #{af_idx+1}",
                 f"Map {pin} to Alternate Function {af_num} (AFIO/AFRH/AFRL) and verify peripheral interconnect.",
                 "addressing", f"GPIO_AF_MAP:{pin}:AF{af_num}", f"GPIO_AF_OK:{pin}:AF{af_num}",
                 350, "high" if af_num < 3 else "medium", 0.75, {"pin": pin, "af": af_num})

        # 7. Fault Injection & Contention Detection (60 tests)
        faults = [
            ("BUS_CONTENTION", "Simulate external driver forcing pin low while MCU drives high"),
            ("GLITCH_PULSE", "Inject 5ns sub-threshold glitch pulse to test Schmitt trigger filter"),
            ("ESD_CLAMP_OVERVOLT", "Simulate transient overvoltage triggering internal ESD clamping diodes"),
            ("FLOATING_INPUT_NOISE", "Leave high-Z floating input in noisy EMI environment"),
            ("EXTI_BOUNCE", "Simulate contact chatter generating repeated EXTI interrupts"),
            ("SHORT_CIRCUIT_LIMIT", "Simulate maximum sink/source current threshold (25mA)"),
        ]
        for flt_idx in range(60):
            flt_name, flt_desc = faults[flt_idx % len(faults)]
            pin = f"PC{flt_idx % 16}"
            _add(f"GPIO Fault Injection: {flt_name} on {pin} #{flt_idx+1}",
                 f"Inject {flt_name} condition ({flt_desc}) on {pin} and verify silicon protection / flag assertion.",
                 "fault", f"GPIO_FAULT:{pin}:{flt_name}", f"GPIO_FAULT_DETECTED:{flt_name}",
                 400, "critical" if flt_name in ("BUS_CONTENTION", "SHORT_CIRCUIT_LIMIT") else "high", 0.9, {"pin": pin, "fault": flt_name})

        # 8. Timing, Propagation & EXTI Latency (50 tests)
        for t_idx in range(50):
            line = t_idx % 16
            _add(f"GPIO EXTI{line} Interrupt Response Latency #{t_idx+1}",
                 f"Trigger rising edge on pin line {line} and measure interrupt latency to ISR entry (< 12 cycles).",
                 "timing", f"GPIO_EXTI_TRIGGER:{line}:RISING", f"GPIO_EXTI_ISR_ENTER:{line}",
                 350, "high", 0.85, {"exti_line": line})

        # 9. Error Recovery & Lock Register (LCKR) (40 tests)
        for r_idx in range(40):
            rec_action = ["CLEAR_EXTI_PR", "LCKR_PIN_LOCK", "IO_PORT_RESET", "PUPDR_DEFAULT_RESTORE"][r_idx % 4]
            pin = f"PA{r_idx % 16}"
            _add(f"GPIO Configuration Recovery via {rec_action} ({pin}) #{r_idx+1}",
                 f"Execute {rec_action} sequence to recover GPIO port subsystem from fault/lock state.",
                 "recovery", f"GPIO_RECOVERY:{pin}:{rec_action}", f"GPIO_RECOVERY_OK:{rec_action}",
                 450, "high", 0.8, {"pin": pin, "action": rec_action})

        # 10. Stress & High-Frequency Toggle (50 tests)
        for s_idx in range(50):
            cycles = 1000 + s_idx * 500
            pin = f"PC13"
            _add(f"GPIO Pin High-Frequency Toggle Stress {cycles} Cycles #{s_idx+1}",
                 f"Execute sustained uninterrupted square wave burst of {cycles} cycles at maximum slew rate on {pin}.",
                 "stress", f"GPIO_TOGGLE_BURST:{pin}:{cycles}", f"GPIO_TOGGLE_OK:{pin}",
                 500, "critical" if cycles > 20000 else "high", 0.85, {"pin": pin, "toggle_cycles": cycles})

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
                    "metric": "pin_toggle_glitch",
                    "value": m.get("framing_errors"),
                    "severity": "high",
                    "explanation": "Spurious bounce or voltage sag detected on GPIO output line",
                    "possible_causes": ["Missing decoupling capacitor", "Excessive capacitive load", "Floating input pin"]
                })
        return {
            "anomalies": anomalies,
            "summary": f"{len(anomalies)} GPIO anomalies detected",
            "health_score": 1.0 if not anomalies else max(0.0, 1.0 - len(anomalies) * 0.25),
            "_fallback": True
        }

    @staticmethod
    def root_cause_analysis(failed_test: dict, logs: str, mcu_profile: dict, past_failures: list) -> dict:
        p = _get_profile(mcu_profile)
        cat = failed_test.get("category", "")
        causes = {
            "initialization": (f"GPIO port clock not enabled in RCC_APB2ENR (IOPAEN/IOPCEN)",
                               f"Enable clock for target port in RCC_APB2ENR before writing to CRL/CRH registers"),
            "output_drive":   (f"Pin state did not change; check pin mode in CRL/CRH or short circuit to GND/Vdd",
                               f"Verify pin is configured as Output (CNF=00, MODE=11) and not held externally"),
            "data_transfer":  (f"Loopback line open between {p['loop_out']} and {p['loop_in']}",
                               f"Verify jumper wire connects {p['loop_out']} to {p['loop_in']}"),
            "interrupt":      (f"EXTI line not mapped to port in AFIO_EXTICR or NVIC EXTI IRQ not enabled",
                               f"Map {p['btn_pin']} to EXTI0 in AFIO_EXTICR1; enable EXTI0_IRQn in NVIC"),
            "atomic_ops":     (f"BSRR / BRR register offset write invalid",
                               f"Write 1 to bits [15:0] for set, or bits [31:16] for reset in BSRR"),
            "stress":         (f"Output slew rate degraded due to excessive capacitive loading",
                               f"Reduce load capacitance or switch pin output speed from 50MHz to 10MHz in CRL/CRH"),
        }
        cause, fix = causes.get(cat, ("GPIO pin logic level mismatch", "Check pin wiring and verify alternate function registers"))
        return {
            "test_id": failed_test.get("id"),
            "root_cause": cause,
            "confidence": 0.85,
            "evidence": [f"Category: {cat}", f"Pins: {p['pin_str']}"],
            "suggested_fix": fix,
            "affected_components": [p["led_pin"], p["btn_pin"], p["loop_out"], p["loop_in"]],
            "severity": "high" if cat in ("initialization", "output_drive", "interrupt") else "medium",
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
            "title": "GPIO Port Validation Report",
            "summary": f"{passed}/{total} GPIO tests passed ({pass_rate}%). {failed} failures.",
            "total_tests": total,
            "passed": passed, "failed": failed, "blocked": 0,
            "pass_rate": pass_rate,
            "markdown": f"# GPIO Validation Report\n\n**Pass Rate:** {pass_rate}% ({passed}/{total} passed)\n",
            "_fallback": True
        }
