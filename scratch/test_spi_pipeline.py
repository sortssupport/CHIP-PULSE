import urllib.request, json, time

req = urllib.request.Request(
    'http://127.0.0.1:8001/api/spi/run',
    data=json.dumps({"mode": "real"}).encode('utf-8'),
    headers={"Content-Type": "application/json"}
)
res = urllib.request.urlopen(req)
print("Started SPI pipeline:", res.read().decode())

# Poll status and results summary
for _ in range(15):
    time.sleep(1)
    s_res = urllib.request.urlopen('http://127.0.0.1:8001/api/spi/status')
    s_data = json.loads(s_res.read().decode())
    sum_res = urllib.request.urlopen('http://127.0.0.1:8001/api/spi/results/summary')
    sum_data = json.loads(sum_res.read().decode())
    print(f"State: {s_data.get('state')} | Step: {s_data.get('current_step')} | Summary: {sum_data}")
    if s_data.get('state') == 'IDLE':
        break
