import urllib.request
import json
import time

agents = [
    (8005, 'ethernet', 'Ethernet'),
    (8006, 'usb',      'USB'),
    (8007, 'pcie',     'PCIe'),
    (8008, 'emmc',     'eMMC'),
]

for port, slug, name in agents:
    print(f"\n--- Testing {name} Agent (port {port}) ---")
    req = urllib.request.Request(
        f'http://127.0.0.1:{port}/api/{slug}/run',
        data=json.dumps({'mode': 'real'}).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    try:
        res = json.loads(urllib.request.urlopen(req).read())
        print(f"Trigger {name}:", res)
    except Exception as e:
        print(f"Trigger {name} failed:", e)
        continue

    # Poll status
    for i in range(25):
        time.sleep(1.5)
        try:
            s = json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/api/{slug}/status').read())
            if s.get('state') == 'IDLE' and i > 1:
                break
        except Exception:
            pass

    # Read summary
    try:
        sum_data = json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/api/{slug}/results/summary').read())
        print(f"{name} Summary:", sum_data)
    except Exception as e:
        print(f"{name} Summary failed:", e)

    # Read tests
    try:
        t_data = json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/api/{slug}/results/tests').read())
        print(f"{name} Executed Tests Count:", len(t_data.get('tests', [])))
        for t in t_data.get('tests', [])[:3]:
            print("  ", t.get('status'), t.get('name'))
    except Exception as e:
        print(f"{name} Tests failed:", e)
