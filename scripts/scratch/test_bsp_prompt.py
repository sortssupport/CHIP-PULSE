import httpx
import json

key = ''
headers = {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'}

with open('f:/office/main_project/uart-ai-agent/backend/prompts/analyze_bsp.txt', 'r', encoding='utf-8') as f:
    template = f.read()

prompt = template.format(
    driver_files="void uart_init(uint32_t b) { UART1->BRR = b; } void uart_tx(char c) { while (!(UART1->SR & 0x80)); UART1->DR = c; }",
    config_files="baud: 115200\npins: PA9, PA10",
    device_tree="uart1: serial@40011000 { compatible = \"st,stm32-uart\"; };"
)

payload = {
    'model': 'openai/gpt-oss-20b',
    'messages': [
        {'role': 'system', 'content': 'You are an embedded systems validation AI. Always output valid raw JSON without markdown formatting or commentary.'},
        {'role': 'user', 'content': prompt}
    ],
    'max_completion_tokens': 2048,
    'temperature': 0.2
}

r = httpx.post('https://api.groq.com/openai/v1/chat/completions', headers=headers, json=payload, timeout=25)
print('Status:', r.status_code)
if r.status_code == 200:
    res = r.json()['choices'][0]['message']['content']
    print('Raw response (first 300 chars):', res[:300])
    # parse json
    start = res.find('{')
    end = res.rfind('}')
    if start != -1 and end != -1:
        data = json.loads(res[start:end+1])
        features = data.get('features', [])
        print(f'\nSUCCESS! Extracted {len(features)} features:')
        for f in features:
            print(f"  - [{f.get('id')}] {f.get('name')}: {f.get('description', '')[:60]}")
else:
    print('Error:', r.text)
