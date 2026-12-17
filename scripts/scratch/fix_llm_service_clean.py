import glob
import re

llm_files = glob.glob('f:/office/main_project/*-ai-agent/backend/llm_service.py')

clean_check_health = '''    async def check_health(self) -> bool:
        """Check if API is reachable and the model is available."""
        try:
            if self.use_groq:
                resp = await self._client.get(f"{self.host}/models")
                if resp.status_code == 200:
                    data = resp.json()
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
                            chat_models = [m for m in model_names if not m.startswith("whisper") and "guard" not in m]
                            if chat_models:
                                self.model = chat_models[0]
                                self.available = True
                                logger.info(f"Auto-selected Groq model: {self.model}")
                    return self.available
                else:
                    logger.warning(f"Groq API returned {resp.status_code}")
            else:
                resp = await self._client.get(f"{self.host}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    model_names = [m.get("name", "") for m in data.get("models", [])]
                    self.available = any(self.model in n for n in model_names)
                    if not self.available and model_names:
                        logger.warning(f"Model '{self.model}' not found. Auto-switching to '{model_names[0]}'")
                        self.model = model_names[0]
                        self.available = True
                    return self.available
        except Exception as e:
            logger.warning(f"LLM API unreachable at {self.host}: {e}")
            self.available = False
        return False'''

for fpath in llm_files:
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Replace from '    async def check_health' to '    async def list_models'
    pattern = r'    async def check_health\(self\).*?(?=    async def list_models)'
    content = re.sub(pattern, clean_check_health + "\n\n", content, flags=re.DOTALL)

    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"Cleaned {fpath}")
