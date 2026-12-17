import httpx, json

key = ''
prompt = """You are an elite Embedded Systems Firmware Architect and MCU Debugger.
Analyze the following C code for target MCU: STM32F103xE.

Active File to Correct: main.c
```c
#include <stdint.h>
int main(void) {
    while(1) {
    return 0;
}
```

Compiler Output / User Defect Context:
error: expected '}' before 'return'

CRITICAL RULES:
1. Provide the COMPLETE corrected code for 'main.c' with zero markdown formatting inside the json string.
2. Every issue must have title, severity (critical/warning/info), file, line, description, and fix.

Respond in STRICT JSON with this schema:
{
  "issues": [
    {
      "title": "Clear Defect Title",
      "severity": "critical",
      "file": "main.c",
      "line": 15,
      "description": "Exact explanation",
      "fix": "Specific fix applied"
    }
  ],
  "summary": "1-2 sentence engineering diagnosis",
  "active_file": "main.c",
  "fixed_code": "The COMPLETE corrected source code for 'main.c'"
}
"""

r = httpx.post('https://api.groq.com/openai/v1/chat/completions',
    headers={'Authorization': f'Bearer {key}'},
    json={
        'model': 'openai/gpt-oss-120b',
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': 0.1,
        'response_format': {'type': 'json_object'}
    }, timeout=15)
print('STATUS:', r.status_code)
content = r.json()['choices'][0]['message']['content']
print('RAW CONTENT PREVIEW:', repr(content[:200]))
parsed = json.loads(content)
fixed = parsed.get('fixed_code', '')
print('PARSED FIXED CODE PREVIEW:', repr(fixed[:200]))
print('CONTAINS REAL NEWLINES?', '\n' in fixed)
print('CONTAINS LITERAL ESCAPED \\n?', '\\n' in fixed)
