import asyncio, sys, os
sys.path.append(r'f:\office\main_project\ethernet-ai-agent\backend')
from llm_service import LLMService

async def test():
    svc = LLMService()
    print('Health:', await svc.check_health())
    print('Models:', await svc.list_models())

asyncio.run(test())
