import os, glob

files = glob.glob('backend/agents/**/main.py', recursive=True)
print(f"Checking {len(files)} main.py files...")

changed = 0
for fpath in files:
    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()
    if 'reload=True' in content:
        new_content = content.replace('reload=True', 'reload=False')
        with open(fpath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Updated {fpath}")
        changed += 1

print(f"Replaced reload=True with reload=False in {changed} files.")
