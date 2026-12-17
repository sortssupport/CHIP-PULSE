target = r'f:/office/main_project/backend/agents/flasher-ai-agent/backend/ide_service.py'

with open(target, 'r', encoding='utf-8') as f:
    text = f.read()

text = text.replace(
    "syntax errors like `int main(void); {` (rogue semicolon before function body)",
    "syntax errors like `int main(void);` followed by `{` (rogue semicolon before function body)"
)
text = text.replace(
    "`int main(void);` followed by `{`",
    "`int main(void);` followed by opening brace"
)
text = text.replace(
    "'int main(void); {')",
    "'int main(void);' followed by opening brace)"
)

with open(target, 'w', encoding='utf-8') as f:
    f.write(text)

print("Fixed f-string braces successfully!")

