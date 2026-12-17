import urllib.request
import json

code_with_semicolon = """#include <stdint.h>

#define RCC_APB2ENR  (*(volatile uint32_t *)0x40021018)
#define GPIOC_CRH    (*(volatile uint32_t *)0x40011004)
#define GPIOC_ODR    (*(volatile uint32_t *)0x4001100C)

void delay_ms(volatile uint32_t count)
{
    while (count--)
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
        delay_ms(800000);

        GPIOC_ODR |= (1U << 13);
        delay_ms(800000);
    }
}
"""

print("Testing /api/ide/analyze-and-fix...")
req_data = json.dumps({
    "code": code_with_semicolon,
    "language": "c",
    "target_mcu": "STM32F103xE",
    "active_file": "main.c",
    "error_log": "error: expected identifier or '(' before '{' token at line 16"
}).encode("utf-8")

r = urllib.request.Request("http://127.0.0.1:8012/api/ide/analyze-and-fix", data=req_data, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(r) as resp:
    res = json.loads(resp.read().decode())
    print("Analyze Source:", res.get("source"))
    print("Diagnosis Summary:", res.get("summary"))
    print("Issues:", len(res.get("issues", [])))
    for iss in res.get("issues", []):
        print(f"  [{iss.get('severity')}] Line {iss.get('line')}: {iss.get('title')}")

print("\nTesting /api/ide/optimize...")
opt_data = json.dumps({
    "code": code_with_semicolon,
    "language": "c",
    "target_mcu": "STM32F103xE",
    "goal": "speed",
    "active_file": "main.c"
}).encode("utf-8")

r_opt = urllib.request.Request("http://127.0.0.1:8012/api/ide/optimize", data=opt_data, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(r_opt) as resp:
    res_opt = json.loads(resp.read().decode())
    print("Optimize Source:", res_opt.get("source"))
    print("Projected Gain:", res_opt.get("projected_gain"))
    print("Techniques:", len(res_opt.get("optimizations", [])))
    for opt in res_opt.get("optimizations", []):
        print(f"  - {opt.get('technique')} ({opt.get('impact')})")

