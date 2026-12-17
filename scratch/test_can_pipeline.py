import urllib.request, json, time

req = urllib.request.Request(
    'http://127.0.0.1:8003/api/can/run',
    data=json.dumps({"mode": "real"}).encode('utf-8'),
    headers={"Content-Type": "application/json"}
)
res = urllib.request.urlopen(req)
print("Started CAN pipeline:", res.read().decode())

for i in range(25):
    time.sleep(1)
    s_res = urllib.request.urlopen('http://127.0.0.1:8003/api/can/status')
    s_data = json.loads(s_res.read().decode())
    sum_res = urllib.request.urlopen('http://127.0.0.1:8003/api/can/results/summary')
    sum_data = json.loads(sum_res.read().decode())
    ps_res = urllib.request.urlopen('http://127.0.0.1:8003/api/can/pipeline-state')
    ps_data = json.loads(ps_res.read().decode())
    print(f"t={i}s | State: {s_data.get('state')} | Summary: {sum_data} | PS: {list(ps_data.get('pipeline_state', {}).keys())}")
    if s_data.get('state') == 'IDLE':
        break
