import asyncio
import sys

sys.path.append(r'f:\office\main_project\backend\agents\uart-ai-agent\backend')
from llm_service import LLMService

async def main():
    svc = LLMService()
    print("Sending request...")
    res = await svc._call_ollama('{"test_cases": [{"id": "TC-1"}]}')
    print("Response:", res)

if __name__ == "__main__":
    asyncio.run(main())
