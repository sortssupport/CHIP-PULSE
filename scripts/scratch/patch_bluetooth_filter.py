import glob

agents = glob.glob('*-ai-agent/backend/serial_discovery.py')
old_snippet = 'for p in serial.tools.list_ports.comports():\n        ports.append({'
new_snippet = """for p in serial.tools.list_ports.comports():
        text = f"{p.device} {p.description or ''} {p.manufacturer or ''} {p.hwid or ''}".lower()
        if any(k in text for k in ['bluetooth', 'bth', 'bthenum', 'rfcomm', 'standard serial over bluetooth']):
            continue
        ports.append({"""

updated = []
for path in agents:
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    if old_snippet in content:
        content = content.replace(old_snippet, new_snippet)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        updated.append(path)

print(f"Successfully patched {len(updated)} agents: {updated}")
