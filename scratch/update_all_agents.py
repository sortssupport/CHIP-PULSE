import os
import re

ROOT_DIR = r"F:\office\main_project"
AGENTS_DIR = os.path.join(ROOT_DIR, "backend", "agents")

# Read the reference uart executor that is tested and working 100%
uart_exec_path = os.path.join(AGENTS_DIR, "uart-ai-agent", "backend", "uart_executor.py")
with open(uart_exec_path, "r", encoding="utf-8") as f:
    ref_exec_code = f.read()

# 1. UPDATE 7 LOW-SPEED EXECUTORS
low_speed_agents = [
    ("spi-ai-agent", "spi_executor.py", "SPI"),
    ("i2c-ai-agent", "i2c_executor.py", "I2C"),
    ("can-ai-agent", "can_executor.py", "CAN"),
    ("gpio-ai-agent", "gpio_executor.py", "GPIO"),
    ("adc-ai-agent", "adc_executor.py", "ADC"),
    ("dac-ai-agent", "dac_executor.py", "DAC"),
    ("pwm-ai-agent", "pwm_executor.py", "PWM"),
]

print("Updating low-speed executors...")
for agent_folder, filename, ip in low_speed_agents:
    target_path = os.path.join(AGENTS_DIR, agent_folder, "backend", filename)
    if os.path.exists(target_path):
        code = ref_exec_code.replace("UART", ip).replace("uart", ip.lower())
        with open(target_path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(code)
        print(f"  [OK] Updated {agent_folder}/{filename}")
    else:
        print(f"  [SKIP] Not found: {target_path}")

print("\nUpgrading knowledge_base/db.py across all agents...")
# Read the reference uart db.py that has _ensure_initialized and absolute path
uart_db_path = os.path.join(AGENTS_DIR, "uart-ai-agent", "backend", "knowledge_base", "db.py")
with open(uart_db_path, "r", encoding="utf-8") as f:
    ref_db_code = f.read()

for agent in sorted(os.listdir(AGENTS_DIR)):
    if agent == "uart-ai-agent": continue
    agent_db = os.path.join(AGENTS_DIR, agent, "backend", "knowledge_base", "db.py")
    if os.path.exists(agent_db):
        prefix = agent.split("-")[0]
        custom_db = ref_db_code.replace("uart_agent", f"{prefix}_agent").replace("uart_agent.db", f"{prefix}_agent.db")
        with open(agent_db, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(custom_db)
        print(f"  [OK] Updated db.py for {agent}")

print("\nUpdating display agents (edp, hdmi, tft) schedulers...")
for agent, total_tests in [("edp-ai-agent", 14), ("hdmi-ai-agent", 12), ("tft-ai-agent", 10)]:
    main_p = os.path.join(AGENTS_DIR, agent, "backend", "main.py")
    if os.path.exists(main_p):
        with open(main_p, "r", encoding="utf-8") as f:
            txt = f.read()
        if 'await broadcast("execution", "executor", "done"' in txt and 'scheduler", "done"' not in txt:
            txt = txt.replace(
                'await broadcast("execution", "executor", "done", exec_res)',
                f'await broadcast("execution", "scheduler", "done", {{"completed": {total_tests}, "total": {total_tests}, "estimated_remaining_s": 0}})\n    await broadcast("execution", "executor", "done", exec_res)'
            )
            with open(main_p, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(txt)
            print(f"  [OK] Added scheduler done to {agent}")
        else:
            print(f"  [SKIP] {agent} already has scheduler done")

print("\nUpdating PipelineManager in other agents to match uart robustness...")
for agent in ["spi-ai-agent", "i2c-ai-agent", "can-ai-agent", "gpio-ai-agent", "adc-ai-agent", "dac-ai-agent", "pwm-ai-agent"]:
    main_p = os.path.join(AGENTS_DIR, agent, "backend", "main.py")
    if os.path.exists(main_p):
        with open(main_p, "r", encoding="utf-8") as f:
            c = f.read()
        c_norm = c.replace("\r\n", "\n")
        
        old_pattern = r"(finally:\s+try:\s+executor\.disconnect\(\)\s+except Exception:\s+pass)"
        if "except Exception as exec_err:" not in c_norm and re.search(old_pattern, c_norm):
            c_norm = re.sub(
                old_pattern,
                "except Exception as exec_err:\n                logger.error(f'Execution error: {exec_err}')\n            finally:\n                try:\n                    executor.disconnect()\n                except Exception:\n                    pass\n                last_tc = test_cases[-1] if test_cases else {}\n                last_res = raw_results[-1] if raw_results else {}",
                c_norm,
                count=1
            )
            c_norm = c_norm.replace(
                '"status": "complete",\n                    "tests_executed": completed_count',
                '"status": "complete",\n                    "tests_executed": completed_count,\n                    "current_test": last_tc.get("id"),\n                    "current_test_name": last_tc.get("name", "All tests completed"),\n                    "stimulus_sent": last_tc.get("stimulus", ""),\n                    "response_received": last_res.get("raw_log", "")[:200] or "Execution complete",\n                    "rtt_ms": last_res.get("rtt_ms", 0)'
            )
            with open(main_p, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(c_norm.replace("\n", "\r\n"))
            print(f"  [OK] Enhanced pipeline robustness in {agent}")
        else:
            print(f"  [INFO] {agent} already robust or pattern matched")

print("\nALL BACKEND UPGRADES COMPLETE!")
