import os
import glob
import re

ROOT = r"f:\office\main_project"

# 1. Optimize executor sleep delay in simulation
for exec_file in glob.glob(os.path.join(ROOT, "*-ai-agent", "backend", "*_executor.py")):
    with open(exec_file, "r", encoding="utf-8") as f:
        content = f.read()
    if "await asyncio.sleep(0.05)" in content:
        content = content.replace("await asyncio.sleep(0.05)", "await asyncio.sleep(0.002)")
        with open(exec_file, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Optimized sleep delay in {os.path.basename(exec_file)}")

# 2. Throttle evaluation emissions in main.py
EVAL_THROTTLE = '''                # Throttled Output Analysis & Expected vs Actual
                if (pass_count + fail_count + blocked_count) % 25 == 0 or (pass_count + fail_count + blocked_count) == len(raw_results):
                    await self._emit("evaluation", "output_analysis", "running", {
                        "test_id": tc_id,
                        "test_name": tc.get("name", ""),
                        "raw_output": rr.get("raw_log", "")[:300],
                        "ai_interpretation": rr.get("reasoning", ""),
                        "status": rr.get("status", "UNKNOWN"),
                        "confidence": rr.get("confidence", 0)
                    })
                    await self._emit("evaluation", "expected_actual", "running", {
                        "test_id": tc_id,
                        "test_name": tc.get("name", ""),
                        "expected": tc.get("expected_response", ""),
                        "actual": rr.get("matched_text", rr.get("raw_log", "")[:100]),
                        "match": rr.get("match_found", False),
                        "status": rr.get("status", "UNKNOWN")
                    })'''

for main_file in glob.glob(os.path.join(ROOT, "*-ai-agent", "backend", "main.py")):
    with open(main_file, "r", encoding="utf-8") as f:
        content = f.read()

    # Match old per-test evaluation emits
    old_eval_pattern = r'[ \t]*# Output Analysis — per-test update[\s\S]*?# Expected vs Actual — per-test update[\s\S]*?status = rr\.get\("status", "UNKNOWN"\)'
    if re.search(old_eval_pattern, content):
        replacement = EVAL_THROTTLE + '\n\n                status = rr.get("status", "UNKNOWN")'
        content = re.sub(old_eval_pattern, replacement, content, count=1)
        with open(main_file, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Throttled evaluation emissions in {main_file.split(os.sep)[-3]}")

print("Speed optimization completed!")
