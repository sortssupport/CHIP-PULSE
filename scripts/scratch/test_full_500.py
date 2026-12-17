import asyncio
import time
import sys
import os

backend_dir = r"f:\office\main_project\i2c-ai-agent\backend"
sys.path.insert(0, r"f:\office\main_project")
sys.path.insert(0, backend_dir)
os.chdir(backend_dir)

import main as i2c_main

async def run_test():
    print("Testing I2C PipelineManager with 510+ test cases in simulation mode...")
    pm = i2c_main.PipelineManager(mode="simulation", speed_hz=100000, slave_address=0x68)
    
    start = time.perf_counter()
    await pm.run_full_pipeline()
    elapsed = time.perf_counter() - start
    
    print(f"\n==========================================")
    print(f"PIPELINE COMPLETED SUCCESSFULLY!")
    print(f"Elapsed Time: {elapsed:.2f} seconds")
    print(f"Live Counters: {i2c_main._result_counters}")
    print(f"Executed Tests: {len(i2c_main._executed_tests)}")
    print(f"==========================================\n")

if __name__ == "__main__":
    asyncio.run(run_test())
