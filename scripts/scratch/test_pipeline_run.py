import sys
import asyncio
sys.path.insert(0, r'f:\office\main_project\uart-ai-agent\backend')
from llm_service import LLMService

async def test_full():
    svc = LLMService()
    ok = await svc.check_health()
    print("1. Health check:", ok, "Active model:", svc.model)

    # 2. BSP Analysis
    print("\n2. Extracting BSP features with LLM...")
    bsp = await svc.analyze_bsp(
        "void uart_init(uint32_t b) { UART1->BRR = b; } void uart_tx(char c); char uart_rx(void); void uart_enable_dma(void);",
        "baud: 115200\npins: PA9, PA10",
        "uart1: serial@40011000;"
    )
    features = bsp.get('features', [])
    print(f"   Extracted {len(features)} features!")
    for f in features[:4]:
        print(f"     * [{f.get('id')}] {f.get('name')}")

    # 3. Requirements
    print("\n3. Mapping requirements...")
    reqs_res = await svc.map_requirements(features[:4])
    reqs = reqs_res.get('requirements', [])
    print(f"   Generated {len(reqs)} requirements!")

    # 4. Test Generation
    print("\n4. Generating test cases with LLM...")
    tc_res = await svc.generate_test_cases(reqs, {'name': 'STM32F103', 'clock': '72MHz'})
    tcs = tc_res.get('test_cases', [])
    print(f"   Generated {len(tcs)} full test cases!")
    for tc in tcs[:5]:
        print(f"     * [{tc.get('id')}] {tc.get('name')}: {tc.get('stimulus', '')} -> {tc.get('expected_response', '')}")

if __name__ == '__main__':
    asyncio.run(test_full())
