import asyncio
import sys
import os

sys.path.append(r'f:\office\main_project\backend\agents\uart-ai-agent\backend')
from llm_service import LLMService

async def test_llm():
    svc = LLMService()
    print("Health check:")
    is_healthy = await svc.check_health()
    print(f"Healthy? {is_healthy}")
    
    if not is_healthy:
        print("Models available:")
        models = await svc.list_models()
        print(models)
    
    print("\nTest Generation:")
    try:
        res = await svc._call_ollama("Respond with a simple JSON object: {\"test_cases\": []}")
        print("Response:", res)
    except Exception as e:
        print("Exception:", e)

if __name__ == "__main__":
    asyncio.run(test_llm())
