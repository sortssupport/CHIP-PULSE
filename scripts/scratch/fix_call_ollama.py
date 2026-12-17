import glob
import re

llm_files = glob.glob('f:/office/main_project/*-ai-agent/backend/llm_service.py')

fixed_method = r'''    async def _call_ollama(self, prompt: str, stream: bool = False) -> dict:
        """Make a generate call to the LLM with JSON output format."""
        
        if self.use_groq:
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "You are an expert embedded firmware validation AI. Always output valid raw JSON."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,
                "max_completion_tokens": 4096,
            }
            url = f"{self.host}/chat/completions"
        else:
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "format": "json",
                "options": {
                    "temperature": 0.3,
                    "num_predict": 16384, 
                }
            }
            url = f"{self.host}/api/chat"

        try:
            resp = await self._client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                if self.use_groq:
                    response_text = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")
                else:
                    response_text = data.get("message", {}).get("content", "{}")

                response_text = re.sub(r"<think>.*?</think>", "", response_text, flags=re.DOTALL).strip()
                response_text = re.sub(r"```(?:json)?\s*(.*?)\s*```", r"\1", response_text, flags=re.DOTALL).strip()
                    
                try:
                    return json.loads(response_text)
                except json.JSONDecodeError:
                    match = re.search(r'```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```', response_text, re.DOTALL | re.IGNORECASE)
                    if match:
                        try:
                            return json.loads(match.group(1))
                        except json.JSONDecodeError:
                            pass
                    
                    start = response_text.find('{')
                    end = response_text.rfind('}')
                    if start != -1 and end != -1 and end > start:
                        try:
                            return json.loads(response_text[start:end+1])
                        except json.JSONDecodeError:
                            pass
                            
                    logger.error(f"Failed to parse LLM JSON. Raw output: {response_text[:400]}")
                    return {"error": "Invalid JSON from LLM", "raw": response_text[:400]}
            else:
                logger.error(f"LLM API returned {resp.status_code}: {resp.text[:200]}")
                return {"error": f"LLM HTTP {resp.status_code}"}
        except Exception as e:
            logger.error(f"LLM API call failed: {e}")
            return {"error": str(e)}'''

for fpath in llm_files:
    if 'edp' in fpath or 'hdmi' in fpath or 'tft' in fpath:
        continue
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()

    pattern = r'    async def _call_ollama\(self.*?(?=    def _load_prompt)'
    content = re.sub(pattern, lambda m: fixed_method + "\n\n", content, flags=re.DOTALL)

    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"Fixed _call_ollama in {fpath}")

print("Done fixing _call_ollama!")
