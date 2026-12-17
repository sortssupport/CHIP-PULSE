import os

for root, dirs, files in os.walk('backend'):
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8', errors='ignore') as fp:
                t = fp.read()
                if 'groq' in t.lower() or ('model' in t.lower() and 'llama' in t.lower()):
                    for line in t.splitlines():
                        if any(k in line.lower() for k in ['groq_model', 'llama', 'model =', 'model:']):
                            print(f"{p}: {line.strip()[:100]}")

