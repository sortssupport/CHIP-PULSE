import urllib.request
import json
import time

# 1. Trigger UART run
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/uart/run',
    data=json.dumps({'mode': 'real'}).encode(),
    headers={'Content-Type': 'application/json'},
    method='POST'
)
res = json.loads(urllib.request.urlopen(req).read())
print("Trigger UART /run:", res)

# 2. Wait until complete
for i in range(30):
    time.sleep(1.5)
    s = json.loads(urllib.request.urlopen('http://127.0.0.1:8000/api/uart/status').read())
    print(f"  t={(i+1)*1.5:.1f}s state: {s.get('state')}")
    if s.get('state') == 'IDLE' and i > 1:
        break

# 3. Read Summary
summary = json.loads(urllib.request.urlopen('http://127.0.0.1:8000/api/uart/results/summary').read())
print("\n=== UART SUMMARY ===")
print(json.dumps(summary, indent=2))

# 4. Read Tests
tests_data = json.loads(urllib.request.urlopen('http://127.0.0.1:8000/api/uart/results/tests').read())
tests = tests_data.get('tests', [])
print(f"\n=== UART EXECUTED TESTS (Total: {len(tests)}) ===")
for t in tests:
    st = t.get('status')
    name = (t.get('name') or t.get('test_name', '')).encode('ascii', 'replace').decode()
    raw = (t.get('raw_log', '') or '').encode('ascii', 'replace').decode()
    reason = (t.get('reasoning', '') or '').encode('ascii', 'replace').decode()
    print(f"[{st:4}] {name:<45} | raw={repr(raw[:40])} | reason={reason[:50]}")
