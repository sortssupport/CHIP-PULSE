"""
verify_new_agents.py — Verifies ADC, DAC, and PWM agents, their test generation, and evaluation.
"""
import sys
import os
import importlib
import importlib.util

ROOT_DIR = r"f:\office\main_project"

agents = [
    ("adc-ai-agent", "ADC"),
    ("dac-ai-agent", "DAC"),
    ("pwm-ai-agent", "PWM")
]

for agent_dir, name in agents:
    backend_path = os.path.join(ROOT_DIR, "backend", "agents", agent_dir, "backend")
    if not os.path.exists(backend_path):
        backend_path = os.path.join(ROOT_DIR, agent_dir, "backend")
    sys.path.insert(0, backend_path)
    
    rule_engine_path = os.path.join(backend_path, "rule_engine.py")
    spec = importlib.util.spec_from_file_location(f"{name.lower()}_rule_engine", rule_engine_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    
    RuleEngine = mod.RuleEngine
    res = RuleEngine.generate_test_cases()
    cases = res.get("test_cases", [])
    print(f"[{name}] Generated {len(cases)} test cases.")
    assert len(cases) == 510, f"Expected 510 test cases, got {len(cases)}"
    
    # Check sample evaluation
    sample = cases[0]
    eval_res = RuleEngine.analyze_output(
        sample["id"], sample["expected_response"], sample["expected_response"], 500
    )
    print(f"[{name}] Test #1 Evaluation: status={eval_res.get('status')}, match={eval_res.get('match_found')}")
    assert eval_res.get("status") == "PASS", f"Sample evaluation failed for {name}"

print("\n[SUCCESS] All 3 Low Speed Agents (ADC, DAC, PWM) successfully verified with 510 test cases each!")
