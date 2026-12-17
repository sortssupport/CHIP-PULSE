import asyncio
import sys
sys.path.append(r'f:\office\main_project\backend\agents\uart-ai-agent\backend')
from llm_service import LLMService

async def main():
    svc = LLMService()
    svc.model = "qwen2.5-coder:7b"
    h = await svc.check_health()
    print("Health:", h)
    print("Model:", svc.model)

if __name__ == "__main__":
    asyncio.run(main())
