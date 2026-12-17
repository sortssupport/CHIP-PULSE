import httpx
import json

key = ''
headers = {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'}

payload = {
    'model': 'openai/gpt-oss-20b',
    'messages': [
        {'role': 'system', 'content': 'You are an embedded software testing expert. Always respond with valid JSON containing the requested schema.'},
        {'role': 'user', 'content': 'Analyze the following C driver and return a JSON object with key "features", where each feature has "id", "name", "category", "description", "testable".\n\nDriver:\nvoid uart_init(uint32_t baud);\nvoid uart_tx(char c);\nchar uart_rx(void);\nvoid uart_enable_dma(void);\nvoid uart_set_flow_control(bool rts, bool cts);'}
    ],
    'max_completion_tokens': 1500,
    'temperature': 0.2,
    'response_format': {'type': 'json_object'}
}

r = httpx.post('https://api.groq.com/openai/v1/chat/completions', headers=headers, json=payload, timeout=20)
print('Status code:', r.status_code)
if r.status_code == 200:
    res = r.json()['choices'][0]['message']['content']
    data = json.loads(res)
    features = data.get('features', [])
    print(f'SUCCESS! Extracted {len(features)} features:')
    for f in features:
        print(f"  - [{f.get('id')}] {f.get('name')}: {f.get('description')}")
else:
    print('Error:', r.text)
