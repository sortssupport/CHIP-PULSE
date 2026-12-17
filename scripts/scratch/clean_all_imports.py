import glob
import re

for f in glob.glob("*-ai-agent/backend/main.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    # 1. Remove inline imports of time / datetime inside functions
    content = re.sub(r'^\s*import\s+time\s+as\s+_time\s*$', '', content, flags=re.MULTILINE)
    content = re.sub(r'^\s*import\s+datetime\s+as\s+_dt\s*$', '', content, flags=re.MULTILINE)
    
    # 2. Make sure top of file has clean global imports
    if "import time as _time" not in content[:400]:
        content = "import time as _time\nimport datetime as _dt\nimport time\nimport datetime\n" + content
    
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("Cleaned imports in:", f)

print("All main.py files cleaned successfully!")
