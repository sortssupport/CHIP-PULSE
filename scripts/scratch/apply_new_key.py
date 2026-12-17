import glob
import re
import os

new_key = ""

# 1. Update all llm_service.py files
llm_files = glob.glob("f:/office/main_project/*-ai-agent/backend/llm_service.py")
for fpath in llm_files:
    with open(fpath, "r", encoding="utf-8") as f:
        content = f.read()

    # Replace any previous gsk_ keys
    content = re.sub(r'gsk_[A-Za-z0-9_]+', new_key, content)

    with open(fpath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Updated API key in: {os.path.basename(os.path.dirname(os.path.dirname(fpath)))}/llm_service.py")

# 2. Update all config.yaml files if they have groq api_key
yaml_files = glob.glob("f:/office/main_project/*-ai-agent/backend/config.yaml")
for ypath in yaml_files:
    with open(ypath, "r", encoding="utf-8") as f:
        content = f.read()
    if "api_key" in content or "groq" in content:
        content = re.sub(r'gsk_[A-Za-z0-9_]+', new_key, content)
        with open(ypath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Updated API key in: {ypath}")

# 3. Create or update root .env file
root_env = "f:/office/main_project/.env"
with open(root_env, "w", encoding="utf-8") as f:
    f.write(f"GROQ_API_KEY={new_key}\n")
print(f"Updated {root_env}")

print("All agents updated with new Groq API key successfully!")
