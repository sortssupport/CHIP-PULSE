import asyncio, sys, os
sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
from ide_service import EmbeddedIDEService, AIAnalyzeRequest, AIOptimizeRequest

broken_c = """#include <stdint.h>
void delay_cycles(uint32_t c) {
    while(c--) {}

int main(void) {
    uint32_t lut[] = {1, 2, 3, 4};
    int x = 8 / 2;
    int y = 9 % 2;
    loop();
"""

ide = EmbeddedIDEService()
# force offline
ide.groq_models = []

async def test_offline():
    res_a = await ide.analyze_and_fix(AIAnalyzeRequest(code=broken_c, language='c', target_mcu='STM32F103xE', active_file='main.c'))
    print("Offline Analyze Issues:", [i['title'] for i in res_a.get('issues', [])])
    print("Offline Fixed Code:\n", res_a.get('fixed_code'))

    res_o = await ide.optimize_code(AIOptimizeRequest(code=broken_c, language='c', target_mcu='STM32F103xE', active_file='main.c', goal='speed'))
    print("Offline Optimize Techniques:", [o['technique'] for o in res_o.get('optimizations', [])])
    print("Offline Optimized Code:\n", res_o.get('optimized_code'))

asyncio.run(test_offline())
