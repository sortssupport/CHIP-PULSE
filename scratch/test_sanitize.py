import re

raw = open(r'C:\Users\koluk\AppData\Local\Temp\mcu_ide_builds\build_1794982107513\main.c').read()
print('BEFORE LINE COUNT:', len(raw.splitlines()))

def sanitize_code_formatting(code: str) -> str:
    if not code or not isinstance(code, str):
        return ''
    cleaned = code
    if r'\n' in cleaned:
        real_newlines = cleaned.count('\n')
        escaped_newlines = cleaned.count(r'\n')
        if real_newlines < 3 and escaped_newlines >= 1:
            cleaned = cleaned.replace(r'\r\n', '\n').replace(r'\n', '\n')
    if r'\t' in cleaned and '\t' not in cleaned:
        cleaned = cleaned.replace(r'\t', '    ')
    cleaned = re.sub(r'#include\s+\\"([^"\\]+)\\"', r'#include "\1"', cleaned)
    cleaned = re.sub(r'#include\s+\\"([^"\\]+)>', r'#include <\1>', cleaned)
    if r'\"' in cleaned:
        cleaned = cleaned.replace(r'\"', '"')
    cleaned = re.sub(r'^```[a-zA-Z0-9_-]*\s*\n?', '', cleaned.strip())
    cleaned = re.sub(r'\n?```\s*$', '', cleaned.strip())
    return cleaned.strip() + '\n'

fixed = sanitize_code_formatting(raw)
print('AFTER LINE COUNT:', len(fixed.splitlines()))
print('--- PREVIEW ---')
print(fixed[:300])
