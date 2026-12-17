import urllib.request
import json
import time

for slug, port in [("i2c", 8002), ("can", 8003), ("gpio", 8004)]:
    print(f"\n==================== [DEBUGGING {slug.upper()}] ====================")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/{slug}/run",
        data=json.dumps({"mode": "simulation"}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    res = urllib.request.urlopen(req, timeout=5)
    print("Trigger:", res.read().decode())

    for i in range(8):
        time.sleep(1)
        res = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/{slug}/pipeline-state", timeout=2)
        ps = json.loads(res.read().decode())
        is_running = ps.get("is_running")
        state_dict = ps.get("pipeline_state", {})
        print(f" t={i+1}s: running={is_running}, stages={list(state_dict.keys())}")
        if "pipeline" in state_dict and "global" in state_dict["pipeline"]:
            print(" GLOBAL ERROR:", state_dict["pipeline"]["global"])
            break
        if not is_running and i > 2:
            print(" Stopped. State dict:", state_dict)
            break
