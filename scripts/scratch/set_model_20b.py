import glob

files = glob.glob('f:/office/main_project/*-ai-agent/backend/llm_service.py')
for f in files:
    with open(f, 'r', encoding='utf-8') as src:
        content = src.read()
    content = content.replace('"openai/gpt-oss-120b"', '"openai/gpt-oss-20b"')
    content = content.replace("openai/gpt-oss-120b", "openai/gpt-oss-20b")
    with open(f, 'w', encoding='utf-8') as src:
        src.write(content)

print("Updated all 12 agents to openai/gpt-oss-20b!")
