import os

path = r'backend/agents/flasher-ai-agent/backend/ide_service.py'
with open(path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
skip = False
for i, line in enumerate(lines):
    if '# Generate patched code' in line:
        new_lines.append("        # Generate patched code\n")
        new_lines.append("        fixed_code = code\n")
        new_lines.append("        if 'USART' in code and 'RCC' not in code:\n")
        new_lines.append("            rcc_prefix = '#define RCC_APB1ENR (*(volatile uint32_t *)0x4002101C)\\nRCC_APB1ENR |= (1 << 17);\\n'\n")
        new_lines.append("            fixed_code = rcc_prefix + fixed_code\n")
        new_lines.append("        if null_ptr_match or ('= 0;' in fixed_code and '*buffer' in fixed_code):\n")
        new_lines.append("            fixed_code = fixed_code.replace('char *buffer = 0;', 'static char mem_pool[128];\\n    char *buffer = mem_pool;')\n")
        skip = True
    elif skip and 'if not issues:' in line:
        skip = False
        new_lines.append(line)
    elif not skip:
        new_lines.append(line)

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Fixed ide_service.py!")

