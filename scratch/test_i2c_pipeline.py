import urllib.request, json, time

req = urllib.request.Request(
    'http://127.0.0.1:8002/api/i2c/run',
    data=json.dumps({"mode": "real"}).encode('utf-8'),
    headers={"Content-Type": "application/json"}
)
res = urllib.request.urlopen(req)
print("Started I2C pipeline:", res.read().decode())

for i in range(20):
    time.sleep(1)
    s_res = urllib.request.urlopen('http://127.0.0.1:8002/api/i2c/status')
    s_data = json.loads(s_res.read().decode())
    sum_res = urllib.request.urlopen('http://127.0.0.1:8002/api/i2c/results/summary')
    sum_data = json.loads(sum_res.read().decode())
    print(f"t={i}s | State: {s_data.get('state')} | Summary: {sum_data}")
    if s_data.get('state') == 'IDLE':
        break
