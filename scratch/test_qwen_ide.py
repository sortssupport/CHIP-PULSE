import httpx, time, json

c = httpx.Client(trust_env=False, timeout=45.0)
prompt = """Fix this STM32F103xE C code for standalone arm-none-eabi-gcc (-nostdlib, NO stm32f10x.h).
Reply ONLY with raw JSON: {"summary": "...", "issues": [{"title": "...", "severity": "critical", "file": "main.c", "line": 1, "description": "...", "fix": "..."}], "fixed_code": "..."}

Code:
#include <stdint.h>
int main(void) {
    RCC_APB2ENR |= (1 << 4);
    GPIOC_CRH |= (0x02 << 20);
    while (1) { GPIOC_ODR ^= (1 << 13); }
    return 0;
}
"""
t0 = time.time()
r = c.post("http://127.0.0.1:11434/api/chat", json={
    "model": "qwen3.5:4b",
    "messages": [{"role": "user", "content": prompt}],
    "stream": False,
    "think": False,
    "options": {"temperature": 0.1, "num_predict": 900}
})
d = r.json()
print(f"Elapsed: {time.time()-t0:.2f}s | tokens: {d.get('eval_count')}")
print(d.get("message", {}).get("content", "")[:1000])
