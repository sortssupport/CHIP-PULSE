import httpx
import json

key = ''
headers = {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'}

with open('f:/office/main_project/uart-ai-agent/backend/prompts/analyze_bsp.txt', 'r', encoding='utf-8') as f:
    template = f.read()

prompt = template.format(
    driver_files='void uart_init(uint32_t b); void uart_tx(char c); char uart_rx(void);',
    config_files='baud: 115200\npins: PA9, PA10',
    device_tree='uart1: serial@40011000;'
)

for model in ['groq/compound', 'openai/gpt-oss-120b', 'qwen/qwen3.6-27b']:
    payload = {
        'model': model,
        'messages': [
            {'role': 'system', 'content': 'You are an embedded systems validation AI. Always output valid JSON.'},
            {'role': 'user', 'content': prompt}
        ],
        'max_completion_tokens': 2048,
        'temperature': 0.2
    }
    r = httpx.post('https://api.groq.com/openai/v1/chat/completions', headers=headers, json=payload, timeout=30)
    print(f"Model {model}: status {r.status_code}")
    if r.status_code == 200:
        c = r.json()['choices'][0]['message'].get('content', '')
        print(f"  Length: {len(c)}")
        if c:
            print(f"  Preview: {c[:150]}")
    else:
        print(f"  Error: {r.text[:150]}")
