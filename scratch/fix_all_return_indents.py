with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
for i, line in enumerate(lines):
    if line.strip() == 'return {':
        # Look ahead at the next line (the first key inside the dictionary)
        # The dictionary entries are indented 4 spaces further than `return {`
        next_line = lines[i+1] if i + 1 < len(lines) else ''
        next_indent = len(next_line) - len(next_line.lstrip())
        correct_indent = max(0, next_indent - 4)
        new_lines.append((' ' * correct_indent) + 'return {\n')
    else:
        new_lines.append(line)

with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Updated return { indents based on dict content indents!")
