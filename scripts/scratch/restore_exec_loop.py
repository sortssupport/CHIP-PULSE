import os
import re

agents = [
    'can-ai-agent', 'emmc-ai-agent', 'ethernet-ai-agent',
    'gpio-ai-agent', 'i2c-ai-agent', 'pcie-ai-agent',
    'spi-ai-agent', 'uart-ai-agent', 'usb-ai-agent'
]

LOOP_CODE = '''            # Executor — start
            await self._emit("execution", "executor", "running", {
                "status": "executing",
                "current_test": None,
                "stimulus_sent": "",
                "response_received": ""
            })

            raw_results = []
            completed_count = 0
            total_framing_errors = 0
            total_parity_errors = 0

            try:
                executor.connect()
                for tc in test_cases:
                    if self.should_stop: raise InterruptedError()
                    await asyncio.sleep(0.005 if self.mode == 'simulation' or str(getattr(executor, 'port', '')).startswith('loop://') else 0.05)

                    res = await executor.execute_test(tc)
                    raw_results.append(res)
                    completed_count += 1
                    total_framing_errors += res.get("framing_errors", 0)
                    total_parity_errors += res.get("parity_errors", 0)

                    if completed_count % 25 == 0 or completed_count == total_tests:
                        await self._emit("execution", "executor", "running", {
                            "status": "executing",
                            "current_test": tc.get("id"),
                            "current_test_name": tc.get("name"),
                            "stimulus_sent": tc.get("stimulus", ""),
                            "response_received": res.get("raw_log", "")[:200],
                            "rtt_ms": res.get("rtt_ms", 0)
                        })
                        await self._emit("execution", "scheduler", "running", {
                            "total": total_tests,
                            "completed": completed_count,
                            "current_test": tc.get("id"),
                            "current_test_name": tc.get("name"),
                            "estimated_remaining_s": round((total_tests - completed_count) * 0.005, 1)
                        })

                    # Monitor — rolling updates'''

for a in agents:
    p = os.path.join(r"f:\office\main_project", a, "backend", "main.py")
    with open(p, "r", encoding="utf-8") as f:
        c = f.read()

    # Pattern from "# Executor — start" down to "# Monitor — rolling updates"
    pattern = r'[ \t]*# Executor — start[\s\S]*?# Monitor — rolling updates'
    if re.search(pattern, c):
        c = re.sub(pattern, LOOP_CODE, c, count=1)
        with open(p, "w", encoding="utf-8") as f:
            f.write(c)
        print(f"Restored loop in {a}")
    else:
        print(f"Pattern not found in {a}")
