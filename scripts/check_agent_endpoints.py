import os
import re

agents_dir = r'F:\office\main_project\backend\agents'
expected_endpoints = [
    'status',
    'results/summary',
    'results/tests',
    'run',
    'stop',
    'analysis',
    'engine/mode',
    'engine/status',
    'pipeline-state',
    'kb/stats',
    'ws'
]

results = {}

for agent in sorted(os.listdir(agents_dir)):
    main_py = os.path.join(agents_dir, agent, 'backend', 'main.py')
    if not os.path.isfile(main_py):
        continue
    with open(main_py, 'r', encoding='utf-8', errors='ignore') as f:
        code = f.read()
    
    missing = []
    found = []
    for ep in expected_endpoints:
        if ep == 'ws':
            if '/ws/' in code or 'websocket' in code.lower():
                found.append(ep)
            else:
                missing.append(ep)
        elif ep in code:
            found.append(ep)
        else:
            missing.append(ep)
    results[agent] = {'found': found, 'missing': missing}

print(f"{'AGENT':<20} | {'MISSING ENDPOINTS'}")
print("-" * 60)
for agent, data in results.items():
    missing_str = ", ".join(data['missing']) if data['missing'] else "ALL FOUND"
    print(f"{agent:<20} | {missing_str}")

