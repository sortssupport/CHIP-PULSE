import urllib.request
import json
import time

agents = [
    ("uart", 8000),
    ("spi", 8001),
    ("i2c", 8002),
    ("can", 8003),
    ("gpio", 8004)
]

for slug, port in agents:
    print(f"\n==================== [AGENT: {slug.upper()} on port {port}] ====================")
    # 1. Trigger
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/{slug}/run",
        data=b'{"mode":"simulation"}',
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        print(f"Triggered: {r.read().decode()}")

    # 2. Wait for completion
    for _ in range(12):
        time.sleep(1)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/status", timeout=2) as r:
            st = json.loads(r.read().decode())
            if st.get("state") == "IDLE":
                break

    # 3. Summary & Tests
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/results/summary", timeout=2) as r:
        summary = json.loads(r.read().decode())
        print(f"Summary: {summary}")

    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/results/tests", timeout=2) as r:
        tests = json.loads(r.read().decode())
        print(f"Executed Tests ({tests.get('total', 0)} total):")
        for t in tests.get("tests", [])[:3]:
            print(f"   [{t.get('status')}] {t.get('id'):<12} {t.get('name'):<36} {t.get('duration')} (Pins: {t.get('pins')})")
