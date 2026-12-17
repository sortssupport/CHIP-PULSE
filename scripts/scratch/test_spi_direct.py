import asyncio
import sys
import os

sys.path.insert(0, r"f:\office\main_project\spi-ai-agent\backend")
from main import PipelineManager, RunRequest

async def run_test():
    req = RunRequest(mode="simulation", port="spi://0", clock_speed=1000000)
    pm = PipelineManager(req)
    print("1. Starting SPI Pipeline Execution...")
    await pm.run_full_pipeline()
    
    from main import _result_counters, _executed_tests, _last_analysis
    print("\n2. SPI Summary Counters:")
    print("   Total:", _result_counters.get("total"))
    print("   Passed:", _result_counters.get("passed"))
    print("   Failed:", _result_counters.get("failed"))
    
    print("\n3. Executed SPI Test Cases (" + str(len(_executed_tests)) + " tests):")
    for t in _executed_tests:
        print(f"   [{t.get('status')}] {t.get('id'):<12} {t.get('name'):<30} {t.get('duration')} (Pins: {t.get('pins')})")

if __name__ == "__main__":
    asyncio.run(run_test())
