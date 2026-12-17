import asyncio
import sys
import os

sys.path.insert(0, r"f:\office\main_project\uart-ai-agent\backend")
from main import PipelineManager

async def run_test():
    pm = PipelineManager("simulation", "loop://", 115200)
    print("1. Starting UART Pipeline Execution...")
    await pm.run_full_pipeline()
    
    from main import _result_counters, _executed_tests, _last_analysis
    print("\n2. Summary Counters:")
    print("   Total:", _result_counters.get("total"))
    print("   Passed:", _result_counters.get("passed"))
    print("   Failed:", _result_counters.get("failed"))
    print("   Blocked:", _result_counters.get("blocked"))
    
    print("\n3. Executed Test Cases (" + str(len(_executed_tests)) + " tests):")
    for t in _executed_tests:
        status = t.get("status")
        tc_id = t.get("id")
        name = t.get("name")
        dur = t.get("duration")
        pins = t.get("pins")
        print(f"   [{status}] {tc_id:<12} {name:<30} {dur} ({pins})")
        
    print("\n4. Live Real-Time Analysis:")
    print("   Issue:", _last_analysis.get("detectedIssue"))
    print("   Root Cause:", _last_analysis.get("rootCause"))
    print("   Fix:", _last_analysis.get("suggestedFix"))
    print("   Confidence:", _last_analysis.get("confidence"), "%")

if __name__ == "__main__":
    asyncio.run(run_test())
