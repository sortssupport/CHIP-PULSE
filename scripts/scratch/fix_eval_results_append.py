import glob
import re

for f in glob.glob("*-ai-agent/backend/main.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    # Add eval_results.append(rr) right after rr.update(eval_res)
    if "rr.update(eval_res)" in content and "eval_results.append(rr)" not in content:
        content = content.replace("rr.update(eval_res)", "rr.update(eval_res)\n                eval_results.append(rr)")
    
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("Fixed eval_results in:", f)

print("Done fixing eval_results!")
