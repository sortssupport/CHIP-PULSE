import httpx
import json

client = httpx.Client(headers={'Authorization': 'Bearer '})
r = client.post(
    'https://api.groq.com/openai/v1/chat/completions',
    json={
        'model': 'openai/gpt-oss-20b',
        'messages': [{'role': 'user', 'content': 'Identify ARM Cortex-M DEV_ID 0x433. Output JSON with fields mcuName, coreInfo, flashSize.'}]
    },
    timeout=5.0
)
print("Status:", r.status_code)
print("Response:", r.text)
