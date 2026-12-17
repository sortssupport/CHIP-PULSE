import os
import re

POPUP_DIR = r"f:\office\main_project\frontend\src\components\AgentPopup"

for fname in os.listdir(POPUP_DIR):
    if not fname.endswith(".jsx"):
        continue
    fpath = os.path.join(POPUP_DIR, fname)
    with open(fpath, "r", encoding="utf-8") as f:
        code = f.read()

    # If <LearningBand /> is inside )} like:
    # <LearningBand />
    # )}
    if "<LearningBand />\n        )}" in code or "<LearningBand />\n          )}" in code or "<LearningBand />\n        )}}" in code:
        code = re.sub(
            r"(<KnowledgeBasePanel[^>]*/>\s*</div>)\s*<LearningBand\s*/>\s*\)\s*\}",
            r"\1\n        )}\n\n        <LearningBand />",
            code
        )
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(code)
        print(f"Fixed {fname}")

print("Syntax fix complete!")
