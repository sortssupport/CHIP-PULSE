import os
import time

now = time.time()
cutoff = now - 7 * 86400

modified = []
ignore_dirs = {'.git', 'node_modules', 'dist', 'build', '__pycache__', 'dist_electron', '.system_generated', 'installer_output'}

for root, dirs, files in os.walk('.'):
    dirs[:] = [d for d in dirs if d not in ignore_dirs]
    for f in files:
        p = os.path.join(root, f)
        try:
            mtime = os.path.getmtime(p)
            if mtime > cutoff:
                modified.append((mtime, os.path.getsize(p), p))
        except Exception:
            pass

modified.sort(reverse=True)
print(f'Total recent files modified in last 7 days: {len(modified)}')
for mtime, sz, p in modified[:40]:
    tstr = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime))
    print(f'{tstr} | {sz:>10} bytes | {p}')
