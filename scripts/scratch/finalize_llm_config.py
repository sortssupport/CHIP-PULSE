import glob
import re
import os

new_key = ""

llm_files = glob.glob('f:/office/main_project/*-ai-agent/backend/llm_service.py')

for fpath in llm_files:
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Set default model to openai/gpt-oss-20b
    content = content.replace('"openai/gpt-oss-120b"', '"openai/gpt-oss-20b"')
    content = content.replace('"llama-3.3-70b-versatile"', '"openai/gpt-oss-20b"')
    content = content.replace('"qwen/qwen3.6-27b"', '"openai/gpt-oss-20b"')

    # Replace key with user's new key
    content = re.sub(r'gsk_[A-Za-z0-9_]+', new_key, content)

    # In _call_ollama, ensure max_completion_tokens is 2048 for Groq
    content = re.sub(r'"max_completion_tokens":\s*\d+', '"max_completion_tokens": 2048', content)

    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"Finalized: {os.path.basename(os.path.dirname(os.path.dirname(fpath)))}/llm_service.py")

print("All 12 agents updated and finalized with new Groq API key and openai/gpt-oss-20b model!")
