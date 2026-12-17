import asyncio
import sys
import os

uart_backend = r'F:\office\main_project\backend\agents\uart-ai-agent\backend'
sys.path.insert(0, uart_backend)

from main import PipelineManager, kb_db

async def test():
    await kb_db.init_db()
    mgr = PipelineManager(mode="real", port="loop://", baud=115200)
    print("Running pipeline after init_db()...")
    try:
        await mgr.run_full_pipeline()
        print("Pipeline finished successfully!")
    except Exception as e:
        print("PIPELINE EXCEPTION:", e)

asyncio.run(test())
