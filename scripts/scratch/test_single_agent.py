import urllib.request
import json
import time
import sys

def test_agent(slug, port):
    print(f"--- Testing {slug.upper()} on port {port} ---")
    
    # 1. Trigger
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/{slug}/run",
        data=json.dumps({"mode": "simulation"}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        print("Trigger response:", r.read().decode())

    # 2. Wait for completion
    for _ in range(15):
        time.sleep(1)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/status", timeout=2) as r:
            st = json.loads(r.read().decode())
            if st.get("state") == "IDLE":
                print(f"Agent finished. State: IDLE, Last Result: {st.get('last_result')}")
                break

    # 3. Summary
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/results/summary", timeout=2) as r:
        summary = json.loads(r.read().decode())
        print("Summary:", summary)

    # 4. Testcases
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/testcases", timeout=2) as r:
        tcs = json.loads(r.read().decode()).get("test_cases", [])
        print(f"Generated {len(tcs)} test cases:")
        for t in tcs[:4]:
            print(f"  * {t.get('id')}: {t.get('name')} | Pins: {t.get('pins')}")

if __name__ == "__main__":
    slug = sys.argv[1] if len(sys.argv) > 1 else "uart"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
    test_agent(slug, port)
