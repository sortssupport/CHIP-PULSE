import httpx
import asyncio

key = ''
models_to_test = [
    'llama-3.1-8b-instant',
    'llama-3.3-70b-versatile',
    'llama3-8b-8192',
    'llama3-70b-8192',
    'mixtral-8x7b-32768',
    'gemma2-9b-it',
    'deepseek-r1-distill-llama-70b',
    'qwen-2.5-32b',
    'openai/gpt-oss-20b'
]

async def check():
    client = httpx.AsyncClient(timeout=10, headers={'Authorization': f'Bearer {key}'})
    for m in models_to_test:
        try:
            r = await client.post('https://api.groq.com/openai/v1/chat/completions', json={
                'model': m,
                'messages': [{'role': 'user', 'content': 'hi'}],
                'max_tokens': 10
            })
            if r.status_code == 200:
                print(f"[SUCCESS] Model works: {m}")
            else:
                print(f"[FAIL {r.status_code}] {m}: {r.json().get('error', {}).get('message')}")
        except Exception as e:
            print(f"[ERROR] {m}: {e}")

asyncio.run(check())

