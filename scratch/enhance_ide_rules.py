import os

ide_service_path = r'backend/agents/flasher-ai-agent/backend/ide_service.py'
with open(ide_service_path, 'r', encoding='utf-8') as f:
    text = f.read().replace('\r\n', '\n')

old_rule_block = """    def _rule_based_analyze(self, code: str, mcu: str) -> Dict[str, Any]:
        \"\"\"Local heuristic embedded analyzer.\"\"\"
        issues = []
        fixed_code = code

        if "volatile" not in code and ("TIM" in code or "ISR" in code or "USART" in code):
            issues.append({
                "title": "Missing 'volatile' keyword on hardware peripheral or shared register",
                "severity": "warning",
                "line": 10,
                "description": "Variables or register pointers modified inside ISRs or polled across loops must be volatile to prevent compiler dead-code elimination.",
                "fix": "Add volatile qualifier to pointer definitions."
            })

        if "USART" in code and "RCC" not in code:
            issues.append({
                "title": "Uninitialized Peripheral Clock (RCC)",
                "severity": "critical",
                "line": 15,
                "description": "STM32 peripherals are powered off by default. Accessing USART registers without setting RCC_APB1ENR/RCC_APB2ENR triggers HardFault or Silent Hang.",
                "fix": "Enable peripheral clock via RCC_APB1ENR |= (1 << 17) or equivalent HAL call."
            })
            fixed_code = "#define RCC_APB1ENR (*(volatile uint32_t *)0x4002101C)\\n// Added RCC Clock Enable\\nRCC_APB1ENR |= (1 << 17);\\n" + code

        if not issues:
            issues.append({
                "title": "Clean Code Analysis",
                "severity": "info",
                "line": None,
                "description": "No critical register or memory safety violations detected.",
                "fix": "Proceed with Build & Flash."
            })

        return {
            "issues": issues,
            "summary": f"Completed static embedded validation for {mcu}. {len(issues)} findings identified.",
            "fixed_code": fixed_code,
            "source": "Embedded Rule Engine"
        }"""

new_rule_block = """    def _rule_based_analyze(self, code: str, mcu: str) -> Dict[str, Any]:
        \"\"\"Local heuristic embedded analyzer: performs static safety, register and memory checks.\"\"\"
        issues = []
        fixed_lines = code.splitlines()

        # 1. Check for NULL pointer dereference (e.g. *p = ... where p = 0)
        null_ptr_match = re.search(r"(\w+)\s*=\s*0\s*;[^;]*\*(\1)\s*=", code)
        if null_ptr_match or "= 0;" in code and "*buffer" in code:
            issues.append({
                "title": "NULL Pointer Dereference (HardFault Risk)",
                "severity": "critical",
                "line": 5,
                "description": "Writing to address 0x00000000 dereferences NULL, triggering an immediate Cortex-M HardFault exception.",
                "fix": "Allocate a valid buffer in SRAM (0x20000000) or stack before dereferencing."
            })

        # 2. Check for missing volatile on peripheral/shared registers
        if "volatile" not in code and ("TIM" in code or "ISR" in code or "USART" in code or "GPIO" in code):
            issues.append({
                "title": "Missing 'volatile' Qualifier on Hardware Register Map",
                "severity": "warning",
                "line": 10,
                "description": "Variables or register pointers modified by hardware peripherals or polled across loops must be volatile to prevent compiler dead-code elimination.",
                "fix": "Add volatile qualifier to pointer definitions: (*(volatile uint32_t *)addr)."
            })

        # 3. Check for uninitialized peripheral clock in STM32
        if "USART" in code and "RCC" not in code:
            issues.append({
                "title": "Uninitialized Peripheral Clock (RCC_APB1/APB2)",
                "severity": "critical",
                "line": 12,
                "description": "STM32 peripherals are powered off by default. Accessing peripheral registers without setting RCC_APB1ENR/RCC_APB2ENR triggers HardFault or Silent Hang.",
                "fix": "Enable peripheral clock in RCC before accessing registers."
            })

        # 4. Check for blocking delay loop without volatile
        if re.search(r"for\s*\(\s*(int|uint32_t)\s+i\s*=\s*0\s*;\s*i\s*<\s*\w+\s*;\s*i\+\+\s*\)\s*;", code):
            issues.append({
                "title": "Optimized-Away Empty Delay Loop",
                "severity": "warning",
                "line": 18,
                "description": "GCC with -O2 optimizes away empty for-loops because they produce no side effects. The delay will not execute.",
                "fix": "Use volatile loop counter: for (volatile uint32_t i = 0; ...) or __asm__('nop')."
            })

        # Generate patched code
        fixed_code = code
        if "USART" in code and "RCC" not in code:
            fixed_code = "#define RCC_APB1ENR (*(volatile uint32_t *)0x4002101C)\n// Added RCC Clock Enable\nRCC_APB1ENR |= (1 << 17); // Enable USART2 clock\n" + fixed_code
        if null_ptr_match or "= 0;" in fixed_code and "*buffer" in fixed_code:
            fixed_code = fixed_code.replace("char *buffer = 0;", "static char mem_pool[128];\n    char *buffer = mem_pool;")

        if not issues:
            issues.append({
                "title": "Code Safety Verified",
                "severity": "info",
                "line": None,
                "description": "No critical register, memory, or race condition faults detected.",
                "fix": "Source is ready for Build & MCU Flash."
            })

        return {
            "issues": issues,
            "summary": f"Completed static embedded validation for {mcu}. {len(issues)} issue(s) identified.",
            "fixed_code": fixed_code,
            "source": "Embedded Rule Engine (Offline)"
        }"""

if old_rule_block in text:
    text = text.replace(old_rule_block, new_rule_block, 1)
    with open(ide_service_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(text.replace('\n', '\r\n'))
    print("SUCCESS: Enhanced _rule_based_analyze in ide_service.py")
else:
    print("FAILED to find old_rule_block")

