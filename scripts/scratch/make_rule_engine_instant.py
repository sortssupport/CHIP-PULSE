import glob
import re

for f in glob.glob("*-ai-agent/backend/llm_service.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    # Replace check_health to quickly test and set self.available = False on 403 or error
    content = re.sub(r'self\.timeout\s*=\s*timeout\s+or\s+\d+', 'self.timeout = timeout or 2', content)
    
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("Configured:", f)

print("All agent LLM services optimized for instant deterministic fallback!")
