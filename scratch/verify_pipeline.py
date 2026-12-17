import asyncio
import sys
import os

sys.path.insert(0, r'F:\office\main_project\backend\agents\uart-ai-agent\backend')
import main

async def check():
    await main.kb_db.init_db()
    mgr = main.PipelineManager(mode='real', port='loop://', baud=115200)
    await mgr.run_full_pipeline()
    for stage, substages in main._pipeline_state_store.items():
        print(f"=== STAGE: {stage} ===")
        for sub, data in substages.items():
            st = data.get("status")
            d = data.get("data", {})
            sample = ""
            if sub == "scheduler":
                sample = f"completed={d.get('completed')}/{d.get('total')}"
            elif sub == "monitor":
                sample = f"logs={d.get('logs_captured')} TX={d.get('total_bytes_sent')} RX={d.get('total_bytes_received')}"
            elif sub == "executor":
                sample = f"status={d.get('status')} executed={d.get('tests_executed')} test={d.get('current_test_name')}"
            elif sub == "status_calc":
                sample = f"pass={d.get('pass_count')} fail={d.get('fail_count')} rate={d.get('pass_rate')}%"
            elif sub == "report":
                sample = f"ready={d.get('ready')} run_id={d.get('run_id')}"
            print(f"  {sub:<22}: status={st:<8} {sample}")

asyncio.run(check())

