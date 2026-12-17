import asyncio
import sys
import os

sys.path.append(r'f:\office\main_project\backend\agents\uart-ai-agent\backend')
from llm_service import LLMService

async def main():
    svc = LLMService()
    await svc.check_health()
    reqs = [
        {"id": "REQ-1", "name": "UART Init", "description": "Verify init", "category": "functional"},
        {"id": "REQ-2", "name": "UART TX", "description": "Verify TX", "category": "functional"}
    ]
    res = await svc.generate_test_cases(reqs, {"chip_family": "Mock"})
    cases = res.get("test_cases", [])
    print(f"Generated {len(cases)} test cases.")

if __name__ == "__main__":
    asyncio.run(main())
