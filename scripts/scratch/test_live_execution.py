import urllib.request
import json
import time

print("1. Triggering UART Pipeline Run...")
req = urllib.request.Request(
    'http://localhost:8000/api/uart/run',
    data=json.dumps({'mode': 'simulation', 'port': 'loop://', 'baud': 115200}).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)
with urllib.request.urlopen(req) as resp:
    print("   Response:", resp.read().decode('utf-8'))

print("\n2. Tracking Real-Time Pipeline Progress...")
for i in range(15):
    time.sleep(1)
    with urllib.request.urlopen('http://localhost:8000/api/uart/results/summary') as resp:
        summ = json.loads(resp.read().decode('utf-8'))
        t = summ.get('total', 0)
        p = summ.get('passed', 0)
        f = summ.get('failed', 0)
        print(f"   [T+{i+1}s] Total={t} | Passed={p} | Failed={f}")
        if t > 0 and (p + f) >= t:
            break

print("\n3. Fetching Executed Tests Details...")
with urllib.request.urlopen('http://localhost:8000/api/uart/results/tests') as resp:
    res = json.loads(resp.read().decode('utf-8'))
    print(f"   Total Executed Tests: {res.get('total')}")
    for tc in res.get('tests', []):
        print(f"   [{tc.get('status')}] {tc.get('id'):<12} {tc.get('name'):<30} {tc.get('duration')} (Pins: {tc.get('pins')})")

print("\n4. Fetching Live AI Analysis...")
with urllib.request.urlopen('http://localhost:8000/api/uart/analysis') as resp:
    analysis = json.loads(resp.read().decode('utf-8'))
    print("   Issue:", analysis.get('detectedIssue'))
    print("   Fix:", analysis.get('suggestedFix'))
    print("   Confidence:", analysis.get('confidence'))
