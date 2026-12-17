import httpx, time, json

c = httpx.Client(trust_env=False, timeout=30.0)
prompt = """Optimize this C code for speed. Reply ONLY with a JSON object having keys: optimizations (list of {technique, impact, explanation}), projected_gain, optimized_code.

#include <stdint.h>
#define RCC_APB2ENR (*(volatile uint32_t *)(0x40021018UL))
#define GPIOC_ODR   (*(volatile uint32_t *)(0x4001100CUL))
void delay(volatile uint32_t n) { while(n--) __asm__ volatile("nop"); }
int main(void) {
    RCC_APB2ENR |= (1<<4);
    while(1) { GPIOC_ODR ^= (1<<13); delay(800000); }
    return 0;
}"""

t0 = time.time()
tokens = 0
with c.stream("POST", "http://127.0.0.1:11434/api/chat", json={
    "model": "qwen3.5:4b",
    "messages": [{"role": "user", "content": prompt}],
    "stream": True,
    "think": False,
    "options": {"temperature": 0.1, "num_predict": 512}
}) as r:
    for line in r.iter_lines():
        if not line: continue
        d = json.loads(line)
        tok = d.get("message", {}).get("content", "")
        if tok:
            tokens += 1
            print(tok, end="", flush=True)
        if d.get("done"):
            print(f"\nDONE in {time.time()-t0:.2f}s | eval_count={d.get('eval_count')}", flush=True)
