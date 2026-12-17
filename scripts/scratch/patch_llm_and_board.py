import os
import glob
import re

# 1. Patch all 12 llm_service.py files
llm_files = glob.glob('f:/office/main_project/*-ai-agent/backend/llm_service.py')

for fpath in llm_files:
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Update default model
    content = content.replace('llama-3.3-70b-versatile', 'openai/gpt-oss-120b')
    content = content.replace('llama3-70b-8192', 'openai/gpt-oss-120b')
    content = content.replace('llama-3.1-70b-versatile', 'openai/gpt-oss-120b')

    # Ensure check_health has auto-switch logic for Groq
    auto_switch_code = """                    model_names = [m.get("id", "") for m in data.get("data", [])]
                    self.available = any(self.model in n for n in model_names)
                    if not self.available and model_names:
                        # Auto-select best available chat model
                        preferred = ["openai/gpt-oss-120b", "qwen/qwen3.6-27b", "openai/gpt-oss-20b", "groq/compound"]
                        matched = [p for p in preferred if p in model_names]
                        if matched:
                            self.model = matched[0]
                            self.available = True
                            logger.info(f"Auto-selected Groq model: {self.model}")
                        else:
                            chat_models = [m for m in model_names if not m.startswith("whisper") and not "guard" in m]
                            if chat_models:
                                self.model = chat_models[0]
                                self.available = True
                                logger.info(f"Auto-selected Groq model: {self.model}")
                    return self.available"""

    # Replace old check_health groq block if present
    pattern = r'model_names = \[m\.get\("id", ""\) for m in data\.get\("data", \[\]\)\]\s+self\.available = any\(self\.model in n for n in model_names\)\s+if not self\.available:\s+logger\.warning\(f"Model \'{self\.model}\' not found\. Available: {model_names}"\)\s+return self\.available'
    content = re.sub(pattern, auto_switch_code, content)

    # Ensure API key can also be read from GROQ_API_KEY environment variable
    key_pattern = r'self\.api_key = os\.getenv\("GROQ_API_KEY", "[^"]+"\)'
    new_key_code = 'self.api_key = os.getenv("GROQ_API_KEY", "")'
    if re.search(key_pattern, content):
        content = re.sub(key_pattern, new_key_code, content)
    else:
        content = content.replace('self.api_key = ""', new_key_code)

    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"Patched {os.path.basename(os.path.dirname(os.path.dirname(fpath)))}/llm_service.py")

print("All 12 LLM service files patched successfully!")
