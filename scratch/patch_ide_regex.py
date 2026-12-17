with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the control chars
content = content.replace('static const \x02 \x03', r'static const \2 \3')
content = content.replace('static inline void \x01(', r'static inline void \1(')

with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated successfully!')
