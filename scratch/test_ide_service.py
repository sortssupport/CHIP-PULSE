import asyncio
import sys
import os

sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
from ide_service import ide_service, CompileRequest, AIAnalyzeRequest, AIOptimizeRequest, STARTER_TEMPLATES

async def test():
    print("Testing C compilation...")
    c_sample = STARTER_TEMPLATES["c_stm32_uart_echo"]["code"]
    res = await ide_service.compile_code(CompileRequest(code=c_sample, language="c", target_mcu="STM32F103xE"))
    print("Compilation Success:", res["success"])
    print("Compiler used:", res["compiler"])
    print("Memory stats:", res["memory_stats"])
    print("HEX Path:", res.get("hex_path"))
    print("BIN Path:", res.get("bin_path"))

    print("\nTesting Python compilation/verification...")
    py_sample = STARTER_TEMPLATES["python_mcu_test_bench"]["code"]
    py_res = await ide_service.compile_code(CompileRequest(code=py_sample, language="python", target_mcu="STM32F103xE"))
    print("Python check Success:", py_res["success"])
    print("Python compiler:", py_res["compiler"])

    print("\nTesting AI Analysis & Error Resolver...")
    buggy_c = """
    #include <stdint.h>
    int main(void) {
        // Missing RCC APB2ENR clock enable
        *(volatile uint32_t *)0x40010800 = 0x1234; // Direct GPIO write without clock
        char *buffer = 0;
        *buffer = 'A'; // NULL pointer dereference
        while(1);
    }
    """
    ai_res = await ide_service.analyze_and_fix(AIAnalyzeRequest(code=buggy_c, language="c", target_mcu="STM32F103xE"))
    print("AI Analysis source:", ai_res.get("source"))
    print("Issues detected:", len(ai_res.get("issues", [])))
    for iss in ai_res.get("issues", [])[:2]:
        print(f" - [{iss.get('severity')}] {iss.get('title')}: {iss.get('description')}")
    print("Fixed code present:", bool(ai_res.get("fixed_code")))

    print("\nTesting AI Code Optimizer...")
    opt_res = await ide_service.optimize_code(AIOptimizeRequest(code=c_sample, language="c", target_mcu="STM32F103xE", goal="speed"))
    print("Optimizer source:", opt_res.get("source"))
    print("Estimated gain:", opt_res.get("estimated_gain"))
    print("Improvements:", opt_res.get("improvements"))

asyncio.run(test())

