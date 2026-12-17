import urllib.request
import json
import time

def test_api_server():
    print("=== 1. TRIGGERING UART PIPELINE VIA HTTP POST ===")
    req = urllib.request.Request(
        'http://localhost:8000/api/uart/run',
        data=json.dumps({'mode': 'simulation', 'port': 'loop://', 'baud': 115200}).encode('utf-8'),
        headers={'Content-Type': 'application/json'}
    )
    with urllib.request.urlopen(req) as resp:
        print("  -> /api/uart/run Response:", resp.read().decode('utf-8'))

    # Wait for execution to finish (about 8-10 seconds)
    print("\n=== 2. WAITING FOR PIPELINE COMPLETION ===")
    for i in range(12):
        time.sleep(1)
        with urllib.request.urlopen('http://localhost:8000/api/uart/results/summary') as resp:
            summ = json.loads(resp.read().decode('utf-8'))
            tot = summ.get('total', 0)
            p = summ.get('passed', 0)
            f = summ.get('failed', 0)
            print(f"  [T+{i+1}s] Status Summary: Total={tot}, Passed={p}, Failed={f}")
            if tot > 0 and (p + f) >= tot:
                break

    print("\n=== 3. FETCHING LIVE DASHBOARD CARDS DATA ===")
    with urllib.request.urlopen('http://localhost:8000/api/uart/results/tests') as resp:
        data = json.loads(resp.read().decode('utf-8'))
        print(f"  [Live Execution Card] Total Tests Recorded: {data.get('total')}")
        for tc in data.get('tests', []):
            print(f"    - [{tc.get('status')}] {tc.get('id'):<10} {tc.get('name'):<32} Duration: {tc.get('duration')} | Pins: {tc.get('pins')}")

    with urllib.request.urlopen('http://localhost:8000/api/uart/analysis') as resp:
        ana = json.loads(resp.read().decode('utf-8'))
        print("\n  [Live AI Root Cause Analysis Card]")
        print("    - Issue:       ", ana.get('detectedIssue'))
        print("    - Root Cause:  ", ana.get('rootCause'))
        print("    - Fix Suggest: ", ana.get('suggestedFix'))
        print("    - Confidence:  ", str(ana.get('confidence')) + "%")

if __name__ == "__main__":
    test_api_server()
