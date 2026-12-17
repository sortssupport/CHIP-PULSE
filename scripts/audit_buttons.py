import os
import re

frontend_src = r'F:\office\main_project\frontend\src'
findings = []

for root, dirs, files in os.walk(frontend_src):
    for f in files:
        if f.endswith('.jsx'):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8') as fh:
                content = fh.read()
            rel = os.path.relpath(p, frontend_src)
            
            # Find all <button ... > tags
            matches = re.finditer(r'<button\b([^>]*)>(.*?)</button>', content, re.DOTALL)
            for m in matches:
                attrs = m.group(1)
                inner = re.sub(r'\s+', ' ', m.group(2).strip())
                has_onclick = 'onClick' in attrs
                line_no = content[:m.start()].count('\n') + 1
                if not has_onclick:
                    findings.append((rel, line_no, inner[:60], 'NO onClick handler', attrs))
                else:
                    m_click = re.search(r'onClick=\{([^}]+)\}', attrs)
                    handler = m_click.group(1).strip() if m_click else 'complex'
                    findings.append((rel, line_no, inner[:40], handler, attrs))

print(f"Total buttons found: {len(findings)}")
no_clicks = [f for f in findings if f[3] == 'NO onClick handler']
print(f"\n--- BUTTONS WITHOUT ONCLICK ({len(no_clicks)}) ---")
for f in no_clicks:
    print(f"[{f[0]}:{f[1]}] -> {f[2]}")

print("\n--- BUTTONS WITH ONCLICK CALLING STUBS OR SUSPICIOUS HANDLERS ---")
for f in findings:
    handler = f[3]
    if handler in ['generateReport', 'downloadLogs', 'exportCSV', '() => {}']:
        print(f"[{f[0]}:{f[1]}] -> {f[2]} (Calls stub: {handler})")

