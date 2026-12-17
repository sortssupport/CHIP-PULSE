import glob
import re
import os

new_key = ""

llm_files = glob.glob('f:/office/main_project/*-ai-agent/backend/llm_service.py')

for fpath in llm_files:
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Set active model to openai/gpt-oss-120b
    content = content.replace('"openai/gpt-oss-20b"', '"openai/gpt-oss-120b"')
    content = content.replace('"llama-3.3-70b-versatile"', '"openai/gpt-oss-120b"')
    
    # Replace key with user's new key
    content = re.sub(r'gsk_[A-Za-z0-9_]+', new_key, content)

    # In _call_ollama, remove response_format constraint which was causing Groq 400 validation error
    content = re.sub(r'"response_format":\s*\{"type":\s*"json_object"\},?', '', content)

    # Add thinking tag removal in json parsing
    if '<think>' not in content:
        content = content.replace(
            'response_text = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")',
            'response_text = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")\n                response_text = re.sub(r"<think>.*?</think>", "", response_text, flags=re.DOTALL).strip()\n                response_text = re.sub(r"```(?:json)?\\s*(.*?)\\s*```", r"\\1", response_text, flags=re.DOTALL).strip()'
        )

    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"Updated: {os.path.basename(os.path.dirname(os.path.dirname(fpath)))}/llm_service.py")

print("All 12 agents updated!")
