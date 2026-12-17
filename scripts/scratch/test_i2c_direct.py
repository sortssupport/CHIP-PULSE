import asyncio
import sys
import os

sys.path.insert(0, r"f:\office\main_project\i2c-ai-agent\backend")
from main import PipelineManager

async def run_test():
    pm = PipelineManager(mode="simulation", speed_hz=400000, slave_address=0x68)
    print("1. Starting I2C Pipeline Execution...")
    await pm.run_full_pipeline()
    
    from main import _result_counters, _executed_tests
    print("\n2. I2C Summary Counters:")
    print("   Total:", _result_counters.get("total"))
    print("   Passed:", _result_counters.get("passed"))
    print("   Failed:", _result_counters.get("failed"))
    
    print("\n3. Executed I2C Test Cases (" + str(len(_executed_tests)) + " tests):")
    for t in _executed_tests:
        print(f"   [{t.get('status')}] {t.get('id'):<14} {t.get('name'):<35} {t.get('duration')} (Pins: {t.get('pins')})")

if __name__ == "__main__":
    asyncio.run(run_test())
