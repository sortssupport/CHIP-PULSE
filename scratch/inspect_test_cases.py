import os
import re

with open('backend/test_generator_core.py', 'r', encoding='utf-8') as f:
    text = f.read()

funcs = ['uart', 'spi', 'i2c', 'can', 'gpio', 'adc', 'dac', 'pwm']
for name in funcs:
    func_pattern = rf"def generate_{name}_suite.*?return cases"
    m = re.search(func_pattern, text, re.DOTALL)
    if m:
        block = m.group(0)
        stims = re.findall(r'_make_tc\([^)]*?,\s*(?:f[\'"]([^\'"]+)[\'"]|[\'"]([^\'"]+)[\'"])', block)
        prefixes = set()
        for s1, s2 in stims:
            s = s1 or s2
            if ':' in s:
                prefixes.add(s.split(':')[0])
        print(f"{name.upper()} ({len(stims)} tests): {sorted(list(prefixes))}")
