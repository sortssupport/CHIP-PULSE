import os, glob, re

agents = [d for d in os.listdir('.') if os.path.isdir(d) and d.endswith('-ai-agent')]
for agent in sorted(agents):
    path = os.path.join(agent, 'backend', 'rule_engine.py')
    if os.path.exists(path):
        content = open(path, encoding='utf-8', errors='ignore').read()
        appends = re.findall(r'cases\.append\(', content)
        print(f"{agent:20}: {len(appends)} test cases in RuleEngine")
    else:
        print(f"{agent:20}: No rule_engine.py")
