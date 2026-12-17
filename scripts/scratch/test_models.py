import httpx
key = ''
headers = {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'}

models = ['qwen/qwen3.6-27b', 'openai/gpt-oss-20b', 'openai/gpt-oss-120b']
for model in models:
    payload = {
        'model': model,
        'messages': [{'role': 'user', 'content': 'Generate a simple JSON: {"status": "ok"}'}],
        'response_format': {'type': 'json_object'}
    }
    r = httpx.post('https://api.groq.com/openai/v1/chat/completions', headers=headers, json=payload, timeout=10)
    print(f"Model {model}: HTTP {r.status_code}")
    print(f"  Limit TPM: {r.headers.get('x-ratelimit-limit-tokens')}")
    print(f"  Remaining TPM: {r.headers.get('x-ratelimit-remaining-tokens')}")
    print(f"  Limit Requests: {r.headers.get('x-ratelimit-limit-requests')}")
