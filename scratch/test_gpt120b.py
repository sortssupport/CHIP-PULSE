import httpx
import asyncio
import json

key = ''

async def test_llm():
    client = httpx.AsyncClient(timeout=30, headers={'Authorization': f'Bearer {key}'})
    user_code = """
int main(void);
{
    RCC_APB2ENR |= (1U << 4);
    GPIOC_CRH &= ~(0xFU << 20);
    GPIOC_CRH |=  (0x2U << 20);

    while (1)
    {
        GPIOC_ODR &= ~(1U << 13);
        delay_ms(80000);
        GPIOC_ODR |= (1U << 13);
        delay_ms(80000);
    }
}
"""
    prompt = f"""You are an elite Embedded Systems Firmware Architect and Code Optimizer.
Analyze the following C code for target MCU STM32F103xE.

Code:
```c
{user_code}
```

Identify all syntax errors (such as rogue semicolons like `int main(void);`), type issues, and performance optimizations.
Respond in JSON format with:
{{
  "issues": [
    {{"title": "...", "severity": "critical", "line": 2, "description": "...", "fix": "..."}}
  ],
  "summary": "...",
  "fixed_code": "..."
}}
"""
    r = await client.post('https://api.groq.com/openai/v1/chat/completions', json={
        'model': 'openai/gpt-oss-120b',
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': 0.1,
        'response_format': {'type': 'json_object'}
    })
    print('Status:', r.status_code)
    print('Response:', r.json()['choices'][0]['message']['content'])

asyncio.run(test_llm())

