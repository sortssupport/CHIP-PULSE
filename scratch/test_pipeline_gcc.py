import asyncio, sys, os
sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
from ide_service import EmbeddedIDEService, AIAnalyzeRequest, AIOptimizeRequest, CompileRequest

broken_firmware = """#include <stdint.h>
#include "telemetry.h"

#define RCC_APB2ENR   (*(volatile uint32_t *)0x40021018)
#define GPIOC_CRH     (*(volatile uint32_t *)0x40011004)
#define GPIOC_ODR     (*(volatile uint32_t *)0x4001100C)

void delay(uint32_t count) {
    while (count--) {
        __asm__("nop");
    }
}

int main(void) {
    RCC_APB2ENR |= (1 << 4);
    GPIOC_CRH &= ~(0xF << 20);
    GPIOC_CRH |= (0x2 << 20);

    while (1) {
        GPIOC_ODR ^= (1 << 13);
        delay(800000);
        telemetry_send_uart("STATUS: ACTIVE\\r\\n");
"""

ide = EmbeddedIDEService()

async def run():
    print("=== TESTING AI ERROR RESOLVER ===")
    req_analyze = AIAnalyzeRequest(
        code=broken_firmware,
        language="c",
        target_mcu="STM32F103xE",
        active_file="main.c",
        error_log="error: expected '}' at end of input"
    )
    res_analyze = await ide.analyze_and_fix(req_analyze)
    fixed_code = res_analyze.get("fixed_code", "")
    print("Resolved by:", res_analyze.get("source"))
    print("Line count:", len(fixed_code.splitlines()))
    print("First 3 lines:\n", "\n".join(fixed_code.splitlines()[:3]))
    print("Last 3 lines:\n", "\n".join(fixed_code.splitlines()[-3:]))

    print("\n=== COMPILING FIXED CODE WITH GCC ===")
    comp_req = CompileRequest(
        files={"main.c": fixed_code},
        active_file="main.c",
        target_mcu="STM32F103xE",
        optimization="-O2"
    )
    comp_res = await ide.compile_code(comp_req)
    print("Compile Success:", comp_res.get("success"))
    print("Return Code:", comp_res.get("return_code"))
    if not comp_res.get("success"):
        print("Compile Log:\n", comp_res.get("log"))
    else:
        print("Flash Usage:", comp_res.get("flash_used_bytes"), "bytes")
        print("RAM Usage:", comp_res.get("ram_used_bytes"), "bytes")

    print("\n=== TESTING AI CODE OPTIMIZER ===")
    opt_req = AIOptimizeRequest(
        code=fixed_code,
        language="c",
        target_mcu="STM32F103xE",
        active_file="main.c",
        goal="speed"
    )
    res_opt = await ide.optimize_code(opt_req)
    opt_code = res_opt.get("optimized_code", "")
    print("Optimized by:", res_opt.get("source"))
    print("Line count:", len(opt_code.splitlines()))

    comp_req_opt = CompileRequest(
        files={"main.c": opt_code},
        active_file="main.c",
        target_mcu="STM32F103xE",
        optimization="-O2"
    )
    comp_res_opt = await ide.compile_code(comp_req_opt)
    print("Optimized Code Compile Success:", comp_res_opt.get("success"))
    if not comp_res_opt.get("success"):
        print("Optimize Compile Log:\n", comp_res_opt.get("log"))
    else:
        print("Flash Usage (Optimized):", comp_res_opt.get("flash_used_bytes"), "bytes")

asyncio.run(run())
