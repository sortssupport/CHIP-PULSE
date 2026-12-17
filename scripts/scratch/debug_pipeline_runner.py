import urllib.request
import json
import time

AGENTS = [
    ("UART", 8000),
    ("SPI", 8001),
    ("I2C", 8002),
    ("CAN", 8003),
    ("GPIO", 8004)
]

def test_agent_pipeline(name, port):
    slug = name.lower()
    print(f"\n==================== Testing {name} Agent (Port {port}) ====================")
    
    # 1. Trigger pipeline run
    run_url = f"http://127.0.0.1:{port}/api/{slug}/run"
    req = urllib.request.Request(run_url, data=json.dumps({"mode": "simulation"}).encode("utf-8"), headers={"Content-Type": "application/json"})
    
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            print(f"[{name}] Triggered: {data.get('message', data)}")
    except Exception as e:
        print(f"[{name}] Trigger failed: {e}")
        return

    # 2. Poll status until complete
    status_url = f"http://127.0.0.1:{port}/api/{slug}/status"
    start_time = time.time()
    
    while time.time() - start_time < 12:
        time.sleep(1)
        try:
            with urllib.request.urlopen(status_url, timeout=2) as resp:
                st = json.loads(resp.read().decode())
                state = st.get("state")
                last_res = st.get("last_result")
                # print(f"[{name}] Polling... State: {state}, Last Result: {last_res}")
                if state == "IDLE" and time.time() - start_time > 2:
                    break
        except Exception as e:
            pass

    # 3. Check results summary
    summary_url = f"http://127.0.0.1:{port}/api/{slug}/results/summary"
    try:
        with urllib.request.urlopen(summary_url, timeout=2) as resp:
            summary = json.loads(resp.read().decode())
            print(f"[{name}] RESULTS SUMMARY: Total={summary.get('total')} Passed={summary.get('passed')} Failed={summary.get('failed')} Blocked={summary.get('blocked')}")
    except Exception as e:
        print(f"[{name}] Summary check failed: {e}")

    # 4. Check generated test cases
    tc_url = f"http://127.0.0.1:{port}/api/{slug}/testcases"
    try:
        with urllib.request.urlopen(tc_url, timeout=2) as resp:
            tc_data = json.loads(resp.read().decode())
            tcs = tc_data.get("test_cases", [])
            print(f"[{name}] Generated Test Cases count: {len(tcs)}")
            for t in tcs[:3]:
                print(f"    - [{t.get('id')}] {t.get('name')} (Pins: {t.get('pins', 'N/A')})")
    except Exception as e:
        print(f"[{name}] Test cases check failed: {e}")

if __name__ == "__main__":
    for name, port in AGENTS:
        test_agent_pipeline(name, port)
