with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
matches = list(re.finditer(r'[ \t]*# 6\. Check for unclosed braces.*?(?=[ \t]*return \{)', text, re.DOTALL))
print(f'Total regex matches: {len(matches)}')

# We remove from bottom to top so indices remain valid, skipping match 21
for i in range(len(matches) - 1, -1, -1):
    if i == 21:
        print(f"Keeping match {i}")
        continue
    start, end = matches[i].span()
    text = text[:start] + text[end:]
    print(f"Removed match {i}")

with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'w', encoding='utf-8') as f:
    f.write(text)

print("Saved restored ide_service.py")
