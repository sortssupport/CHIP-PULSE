import glob
import re

for f in glob.glob("*-ai-agent/backend/llm_service.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    content = re.sub(r"self\.timeout\s*=\s*timeout\s+or\s+\d+", "self.timeout = timeout or 3", content)
    content = re.sub(r'logger\.warning\(f"Groq API returned \{resp\.status_code\}"\)', 'logger.warning(f"Groq API returned {resp.status_code}"); self.available = False', content)
    
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("Updated:", f)

print("Done fixing llm_service.py files")
