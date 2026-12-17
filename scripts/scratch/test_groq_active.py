import asyncio
import sys

sys.path.insert(0, r"f:\office\main_project\uart-ai-agent\backend")
from llm_service import LLMService

async def test():
    svc = LLMService()
    health = await svc.check_health()
    print("1. Health Check:", "ONLINE (Groq Cloud API)" if health else "OFFLINE")
    print("2. Active Model:", svc.model)
    print("3. Testing Inference...")
    res = await svc._call_ollama('Return only JSON: {"status": "ok", "message": "Groq online"}')
    print("4. Inference Result:", res)

if __name__ == "__main__":
    asyncio.run(test())
