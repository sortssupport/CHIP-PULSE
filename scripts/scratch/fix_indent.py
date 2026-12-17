import os
import re

agents = [
    'can-ai-agent', 'emmc-ai-agent', 'ethernet-ai-agent',
    'gpio-ai-agent', 'i2c-ai-agent', 'pcie-ai-agent',
    'spi-ai-agent', 'uart-ai-agent', 'usb-ai-agent'
]

for a in agents:
    p = os.path.join(r"f:\office\main_project", a, "backend", "main.py")
    with open(p, "r", encoding="utf-8") as f:
        c = f.read()

    # Search for the block starting with if completed_count % 25
    bad_block = re.search(r'([ \t]*)if completed_count % 25 == 0 or completed_count == total_tests:[\s\S]*?\n[ \t]*# Monitor', c)
    if bad_block:
        target = bad_block.group(0)
        # Determine the indentation of "# Monitor"
        mon_indent = re.search(r'(\n[ \t]*)# Monitor', target).group(1)
        base_ind = mon_indent.replace("\n", "")
        body_ind = base_ind + "    "
        
        replacement = f"""{base_ind}if completed_count % 25 == 0 or completed_count == total_tests:
{body_ind}await self._emit("execution", "executor", "running", {{
{body_ind}    "status": "executing",
{body_ind}    "current_test": tc.get("id"),
{body_ind}    "current_test_name": tc.get("name"),
{body_ind}    "stimulus_sent": tc.get("stimulus", ""),
{body_ind}    "response_received": res.get("raw_log", "")[:200],
{body_ind}    "rtt_ms": res.get("rtt_ms", 0)
{body_ind}}})
{body_ind}await self._emit("execution", "scheduler", "running", {{
{body_ind}    "total": total_tests,
{body_ind}    "completed": completed_count,
{body_ind}    "current_test": tc.get("id"),
{body_ind}    "current_test_name": tc.get("name"),
{body_ind}    "estimated_remaining_s": round((total_tests - completed_count) * 0.005, 1)
{body_ind}}})
{base_ind}# Monitor"""
        c = c.replace(target, replacement)
        with open(p, "w", encoding="utf-8") as f:
            f.write(c)
        print(f"Fixed indent in {a}")
    else:
        print(f"Block not found in {a}")
