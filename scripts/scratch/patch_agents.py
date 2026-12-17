import os

AGENTS = [
    ('uart', r'f:\office\main_project\uart-ai-agent\backend\main.py', 8000),
    ('spi',  r'f:\office\main_project\spi-ai-agent\backend\main.py',  8001),
    ('i2c',  r'f:\office\main_project\i2c-ai-agent\backend\main.py',  8002),
    ('can',  r'f:\office\main_project\can-ai-agent\backend\main.py',  8003),
    ('gpio', r'f:\office\main_project\gpio-ai-agent\backend\main.py', 8004),
    ('ethernet', r'f:\office\main_project\ethernet-ai-agent\backend\main.py', 8005),
    ('usb',  r'f:\office\main_project\usb-ai-agent\backend\main.py',  8006),
    ('pcie', r'f:\office\main_project\pcie-ai-agent\backend\main.py', 8007),
    ('emmc', r'f:\office\main_project\emmc-ai-agent\backend\main.py', 8008),
    ('hdmi', r'f:\office\main_project\hdmi-ai-agent\backend\main.py', 8009),
    ('edp',  r'f:\office\main_project\edp-ai-agent\backend\main.py',  8010),
    ('tft',  r'f:\office\main_project\tft-ai-agent\backend\main.py',  8011),
]

INJECT_GLOBALS = '''
# ─── Live Result Counters (dynamic data binding) ─────────────────────────────
import time as _time
_result_counters = {"passed": 0, "failed": 0, "blocked": 0, "not_run": 0, "total": 0}
_executed_tests = []
_last_analysis = {}
_run_start_time = None
'''

def make_endpoints(slug):
    slug_upper = slug.upper()
    return f'''
# ─── Live Data API Endpoints ──────────────────────────────────────────────────
@app.get("/api/{slug}/results/summary")
async def get_results_summary_{slug}():
    return dict(_result_counters)

@app.get("/api/{slug}/results/tests")
async def get_results_tests_{slug}():
    return {{"tests": list(_executed_tests), "total": len(_executed_tests)}}

@app.get("/api/{slug}/analysis")
async def get_analysis_{slug}():
    return dict(_last_analysis) if _last_analysis else {{
        "detectedIssue": "No test run yet. Click Run Suite to generate live analysis.",
        "rootCause": "",
        "suggestedFix": "",
        "confidence": 0,
        "affectedIP": "{slug_upper}",
        "severity": "None"
    }}
'''

results = []
for slug, path, port in AGENTS:
    if not os.path.exists(path):
        results.append(f'SKIP {slug}: not found at {path}')
        continue

    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    marker = '# ─── Live Result Counters'
    if marker in content:
        results.append(f'ALREADY_PATCHED {slug}')
        continue

    lines = content.split('\n')

    # Find last import line
    insert_after_import = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('import ') or stripped.startswith('from '):
            insert_after_import = i + 1

    # Find if __name__ line
    main_guard_idx = len(lines)
    for i, line in enumerate(lines):
        if line.strip().startswith('if __name__'):
            main_guard_idx = i
            break

    globals_lines = INJECT_GLOBALS.strip().split('\n')
    endpoints_lines = make_endpoints(slug).strip().split('\n')

    # Build new file
    new_lines = (
        lines[:insert_after_import]
        + ['']
        + globals_lines
        + ['']
        + lines[insert_after_import:main_guard_idx]
        + ['']
        + endpoints_lines
        + ['']
        + lines[main_guard_idx:]
    )

    new_content = '\n'.join(new_lines)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new_content)
    results.append(f'PATCHED {slug}: {path}')

for r in results:
    print(r)
