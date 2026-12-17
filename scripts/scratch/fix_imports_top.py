import glob
import re

for f in glob.glob("*-ai-agent/backend/main.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    # Check if time and datetime are imported at the top
    if "import time as _time" not in content[:300]:
        # Add to top after import sys, os
        content = content.replace("import sys\nimport os", "import sys\nimport os\nimport time\nimport time as _time\nimport datetime as _dt")
    
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("Fixed imports in:", f)

print("All main.py files fixed with top-level imports!")
