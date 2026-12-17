import httpx
import asyncio
import json

key = ''

async def test_optimize_and_fix():
    client = httpx.AsyncClient(timeout=30, headers={'Authorization': f'Bearer {key}'})
    
    code = """#include <stdint.h>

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

    prompt = f"""You are an elite Embedded Systems Firmware Architect and Code Optimizer for ARM Cortex-M microcontrollers.
Analyze and optimize the following C code for target MCU STM32F103xE.
Optimization Goal: SPEED (+Throughput & Low Latency)

Code:
```c
{code}
```

Respond in valid JSON:
{{
  "optimizations": [
    {{"technique": "...", "impact": "...", "explanation": "..."}}
  ],
  "projected_gain": "...",
  "optimized_code": "..."
}}
"""
    r = await client.post('https://api.groq.com/openai/v1/chat/completions', json={
        'model': 'openai/gpt-oss-120b',
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': 0.1,
        'response_format': {'type': 'json_object'}
    })
    print('Status:', r.status_code)
    data = r.json()
    content = json.loads(data['choices'][0]['message']['content'])
    print('Projected Gain:', content.get('projected_gain'))
    print('Optimizations count:', len(content.get('optimizations', [])))
    for opt in content.get('optimizations', []):
        print(' -', opt.get('technique'), ':', opt.get('impact'))
    print('Optimized code preview:\n', content.get('optimized_code')[:200])

asyncio.run(test_optimize_and_fix())

