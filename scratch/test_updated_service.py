import sys
import asyncio
import json
sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
import ide_service

service = ide_service.EmbeddedIDEService()

buggy_code = """#include <stdint.h>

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
        delay_ms(80000);

        GPIOC_ODR |= (1U << 13);
        delay_ms(80000);
    }
}
"""

async def run_tests():
    print("--- 1. Testing AI Analyze & Fix ---")
    req_analyze = ide_service.AIAnalyzeRequest(
        code=buggy_code,
        language="c",
        target_mcu="STM32F103xE",
        active_file="main.c",
        error_log="fatal error: expected identifier or '(' before '{' token at line 16"
    )
    res_analyze = await service.analyze_and_fix(req_analyze)
    print("Analyze Source:", res_analyze.get("source"))
    print("Summary:", res_analyze.get("summary"))
    print("Issues count:", len(res_analyze.get("issues", [])))
    for iss in res_analyze.get("issues", []):
        print(f"  * [{iss.get('severity')}] Line {iss.get('line')}: {iss.get('title')} -> {iss.get('description')}")
    print("Fixed code contains 'int main(void);'?", "int main(void);" in res_analyze.get("fixed_code", ""))
    print("Fixed code contains 'int main(void)'?", "int main(void)" in res_analyze.get("fixed_code", ""))

    print("\n--- 2. Testing AI Optimize ---")
    req_opt = ide_service.AIOptimizeRequest(
        code=buggy_code,
        language="c",
        target_mcu="STM32F103xE",
        goal="speed",
        active_file="main.c"
    )
    res_opt = await service.optimize_code(req_opt)
    print("Optimize Source:", res_opt.get("source"))
    print("Projected Gain:", res_opt.get("projected_gain"))
    print("Optimizations count:", len(res_opt.get("optimizations", [])))
    for opt in res_opt.get("optimizations", []):
        print(f"  * {opt.get('technique')} ({opt.get('impact')}): {opt.get('explanation')}")

asyncio.run(run_tests())

