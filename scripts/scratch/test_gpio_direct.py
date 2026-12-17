import asyncio
import sys
import os

sys.path.insert(0, r"f:\office\main_project\gpio-ai-agent\backend")
from main import PipelineManager

async def run_test():
    pm = PipelineManager(mode="simulation", port="loop://", baud=115200)
    print("1. Starting GPIO Pipeline Execution...")
    await pm.run_full_pipeline()
    
    from main import _result_counters, _executed_tests
    print("\n2. GPIO Summary Counters:")
    print("   Total:", _result_counters.get("total"))
    print("   Passed:", _result_counters.get("passed"))
    print("   Failed:", _result_counters.get("failed"))
    
    print("\n3. Executed GPIO Test Cases (" + str(len(_executed_tests)) + " tests):")
    for t in _executed_tests:
        print(f"   [{t.get('status')}] {t.get('id'):<14} {t.get('name'):<35} {t.get('duration')} (Pins: {t.get('pins')})")

if __name__ == "__main__":
    asyncio.run(run_test())
