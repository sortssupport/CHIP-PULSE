import httpx
import asyncio

key = ''
candidates = [
    'openai/gpt-oss-20b',
    'openai/gpt-oss-120b',
    'llama-3.2-1b-preview',
    'llama-3.2-3b-preview',
    'llama-3.2-11b-vision-preview',
    'llama-3.2-90b-vision-preview',
    'distil-whisper-large-v3-en'
]

async def check():
    client = httpx.AsyncClient(timeout=10, headers={'Authorization': f'Bearer {key}'})
    for m in candidates:
        try:
            r = await client.post('https://api.groq.com/openai/v1/chat/completions', json={
                'model': m,
                'messages': [{'role': 'user', 'content': 'hi'}],
                'max_tokens': 10
            })
            if r.status_code == 200:
                print(f"[SUCCESS] {m}")
            else:
                print(f"[FAIL {r.status_code}] {m}: {r.json().get('error', {}).get('message')}")
        except Exception as e:
            print(f"[ERROR] {m}: {e}")

asyncio.run(check())

