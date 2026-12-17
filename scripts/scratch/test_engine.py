import asyncio
import sys
import os

# Add uart backend to sys.path
sys.path.insert(0, r"f:\office\main_project\uart-ai-agent\backend")
from llm_service import LLMService

async def test_llm_service():
    print("Initializing LLMService...")
    svc = LLMService()
    
    status = await svc.get_engine_status()
    print("Initial Status:", status)

    print("\nSetting mode to 'online'...")
    await svc.set_engine_mode("online")
    print("Online mode status:", await svc.get_engine_status())

    print("\nSetting mode to 'offline'...")
    await svc.set_engine_mode("offline")
    print("Offline mode status:", await svc.get_engine_status())

    print("\nSetting mode to 'auto'...")
    await svc.set_engine_mode("auto")
    print("Auto mode status:", await svc.get_engine_status())

    print("\nLLMService verification successful!")

if __name__ == "__main__":
    asyncio.run(test_llm_service())
