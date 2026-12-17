import urllib.request
import json
import time

def run_and_check(slug, port):
    print(f"\n==================== [TESTING {slug.upper()} on port {port}] ====================")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/{slug}/run",
        data=json.dumps({"mode": "simulation"}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    res = urllib.request.urlopen(req, timeout=5)
    print(f"[{slug.upper()}] Triggered:", res.read().decode())

    # Wait at least 2 seconds before checking status so is_running has taken effect
    time.sleep(2)
    for i in range(15):
        time.sleep(1)
        res = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/status", timeout=2)
        st = json.loads(res.read().decode())
        if st.get("state") == "IDLE":
            print(f"[{slug.upper()}] Pipeline completed! (took ~{i+3}s)")
            break

    # Check Summary
    res = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/results/summary", timeout=2)
    summary = json.loads(res.read().decode())
    print(f"[{slug.upper()}] Counters Summary:", summary)

    # Check Executed Tests
    res = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/results/tests", timeout=2)
    tests = json.loads(res.read().decode())
    total = tests.get("total", 0)
    print(f"[{slug.upper()}] Total Executed Tests: {total}")
    for t in tests.get("tests", [])[:3]:
        print(f"   [{t.get('status')}] {t.get('id'):<12} {t.get('name'):<38} {t.get('duration')} (Pins: {t.get('pins')})")

if __name__ == "__main__":
    for slug, port in [("uart", 8000), ("spi", 8001), ("i2c", 8002), ("can", 8003), ("gpio", 8004)]:
        run_and_check(slug, port)
