path = "backend/agents/flasher-ai-agent/backend/ide_service.py"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Update analyze_and_fix target_code
old1 = """        project_context = "\\n\\n".join(all_code_blocks)
        target_file = req.active_file or "main.c\""""

new1 = """        project_context = "\\n\\n".join(all_code_blocks)
        target_file = req.active_file or "main.c"
        target_code = req.code or (req.files.get(target_file, "") if req.files else "")"""

if old1 in content:
    content = content.replace(old1, new1)

old2 = """        # Fallback embedded static analyzer
        return self._rule_based_analyze(req.code or "", req.target_mcu, target_file)"""

new2 = """        # Fallback embedded static analyzer
        return self._rule_based_analyze(target_code, req.target_mcu, target_file)"""

if old2 in content:
    content = content.replace(old2, new2)

# 2. Update semicolon detection
old3 = """if any(kw in stripped for kw in ["return", "delay", "uart2_send", "=", "init"]):"""
new3 = """if any(kw in stripped for kw in ["return", "delay", "uart2_send", "=", "init"]) or ("(" in stripped and ")" in stripped):"""

if old3 in content:
    content = content.replace(old3, new3)

# 3. Update optimize_code target_code
old4 = """    async def optimize_code(self, req: AIOptimizeRequest) -> Dict[str, Any]:
        \"\"\"AI Engine: optimizes embedded code for execution speed, code size, low power, or DMA utilization.\"\"\"
        client = self._get_groq_client()
        target_file = req.active_file or "main.c"

        prompt = f\"\"\"You are an elite Embedded Systems Firmware Optimizer.
Optimize the following {req.language.upper()} code for target MCU: {req.target_mcu}.
Optimization Goal: {req.goal.upper()} (speed, size, low-power, dma)

Code for {target_file}:
```c
{req.code}
```\"\"\""""

new4 = """    async def optimize_code(self, req: AIOptimizeRequest) -> Dict[str, Any]:
        \"\"\"AI Engine: optimizes embedded code for execution speed, code size, low power, or DMA utilization.\"\"\"
        client = self._get_groq_client()
        target_file = req.active_file or "main.c"
        target_code = req.code or (req.files.get(target_file, "") if req.files else "")

        prompt = f\"\"\"You are an elite Embedded Systems Firmware Optimizer.
Optimize the following {req.language.upper()} code for target MCU: {req.target_mcu}.
Optimization Goal: {req.goal.upper()} (speed, size, low-power, dma)

Code for {target_file}:
```c
{target_code}
```\"\"\""""

if old4 in content:
    content = content.replace(old4, new4)

with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print("ide_service.py target_code logic updated successfully!")

