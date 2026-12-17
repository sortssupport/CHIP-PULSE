import re

def test_deep_analyze(code: str, target_file: str = "main.c", mcu: str = "STM32F103xE"):
    issues = []
    fixed_lines = code.splitlines()

    # 1. Check for rogue semicolon after function signature before opening brace
    # e.g., "int main(void);" followed by "{"
    for i in range(len(fixed_lines)):
        line_clean = fixed_lines[i].strip()
        # Pattern: function header ending in ';'
        m_func = re.match(r"^(int|void|uint32_t|uint16_t|uint8_t|bool)\s+[a-zA-Z0-9_]+\s*\([^)]*\)\s*;\s*$", line_clean)
        if m_func:
            # Check if next non-empty line starts with '{'
            next_line_idx = i + 1
            while next_line_idx < len(fixed_lines) and not fixed_lines[next_line_idx].strip():
                next_line_idx += 1
            if next_line_idx < len(fixed_lines) and fixed_lines[next_line_idx].strip().startswith("{"):
                issues.append({
                    "title": "Illegal Function Trailing Semicolon",
                    "severity": "critical",
                    "file": target_file,
                    "line": i + 1,
                    "description": f"Function '{line_clean}' has an illegal trailing semicolon before its body block '{{'. In C/C++, function definitions must not end with a semicolon.",
                    "fix": "Removed rogue ';' to permit valid function implementation."
                })
                # Remove trailing semicolon
                fixed_lines[i] = re.sub(r";\s*$", "", fixed_lines[i])

    # 2. Check for missing stdint.h
    has_stdint = any("#include <stdint.h>" in l for l in fixed_lines)
    uses_fixed_int = any(kw in code for kw in ["uint32_t", "int32_t", "uint16_t", "int16_t", "uint8_t", "int8_t"])
    if uses_fixed_int and not has_stdint:
        issues.append({
            "title": "Missing Header <stdint.h>",
            "severity": "warning",
            "file": target_file,
            "line": 1,
            "description": "Code utilizes fixed-width types (uint32_t, etc.) without including <stdint.h>.",
            "fix": "Added '#include <stdint.h>' to top of file."
        })
        fixed_lines.insert(0, "#include <stdint.h>")

    # 3. Check for non-volatile pointer to hardware registers
    for i, line in enumerate(fixed_lines):
        if re.search(r"\(\*\s*\(\s*(uint32_t|int32_t)\s*\*\s*\)\s*0x[0-9a-fA-F]{8}\s*\)", line):
            issues.append({
                "title": "Non-Volatile Hardware Register Access",
                "severity": "critical",
                "file": target_file,
                "line": i + 1,
                "description": "Direct memory-mapped peripheral register pointer is not declared 'volatile'. The compiler optimizer may cache or eliminate register reads/writes.",
                "fix": "Changed pointer cast to '(volatile uint32_t *)'."
            })
            fixed_lines[i] = re.sub(r"\(\*\s*\(\s*(uint32_t|int32_t)\s*\*\s*\)", r"(*(volatile uint32_t *)", line)

    print(f"Detected {len(issues)} issue(s):")
    for iss in issues:
        print(f" - [{iss['severity'].upper()}] Line {iss['line']}: {iss['title']} -> {iss['description']}")
    return "\n".join(fixed_lines)

sample_buggy_code = """#include <stdint.h>

#define RCC_APB2ENR  (*(volatile uint32_t *)0x40021018)
#define GPIOC_CRH    (*(volatile uint32_t *)0x40011004)
#define GPIOC_ODR    (*(volatile uint32_t *)0x4001100C)

void delay_1sec(void)
{
    volatile uint32_t i;
    for (i = 0; i < 800000; i++)
    {
        __asm volatile ("nop");
    }
}

int main(void);
{
    RCC_APB2ENR |= (1U << 4);

    GPIOC_CRH &= ~(0xFU << 20);
    GPIOC_CRH |=  (0x2U << 20);

    while (1)
    {
        GPIOC_ODR &= ~(1U << 13);
        delay_1sec();

        GPIOC_ODR |= (1U << 13);
        delay_1sec();
    }
}
"""

fixed = test_deep_analyze(sample_buggy_code)
print("\nFixed Code:\n", fixed[:400])

