import glob
import re

llm_files = glob.glob('f:/office/main_project/*-ai-agent/backend/llm_service.py')

correct_block = """                    data = resp.json()
                    model_names = [m.get("id", "") for m in data.get("data", [])]
                    self.available = any(self.model in n for n in model_names)
                    if not self.available and model_names:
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

for fpath in llm_files:
    with open(fpath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    new_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if 'if self.use_groq:' in line:
            new_lines.append(line)
            i += 1
            # Add up to data = resp.json()
            while i < len(lines) and 'else:' not in lines[i]:
                l = lines[i]
                if 'resp = await self._client.get' in l:
                    new_lines.append("                resp = await self._client.get(f\"{self.host}/models\")\n")
                    new_lines.append("                if resp.status_code == 200:\n")
                    new_lines.append(correct_block + "\n")
                    new_lines.append("                else:\n")
                    new_lines.append("                    logger.warning(f\"Groq API returned {resp.status_code}\")\n")
                    # skip until else:
                    while i < len(lines) and 'else:' not in lines[i]:
                        i += 1
                    break
                else:
                    new_lines.append(l)
                    i += 1
        else:
            new_lines.append(line)
            i += 1

    with open(fpath, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    print(f"Fixed {fpath}")
