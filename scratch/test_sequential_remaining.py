import urllib.request, json, time

for name, port, slug in [
    ('GPIO', 8004, 'gpio'),
    ('USB', 8006, 'usb'),
    ('ADC', 8013, 'adc'),
    ('PWM', 8015, 'pwm'),
]:
    print(f"\n=================== RUNNING {name} ===================")
    req = urllib.request.Request(
        f'http://127.0.0.1:{port}/api/{slug}/run',
        data=json.dumps({"mode": "real"}).encode('utf-8'),
        headers={"Content-Type": "application/json"}
    )
    urllib.request.urlopen(req)
    
    # Wait for completion
    for _ in range(35):
        time.sleep(1)
        s_res = urllib.request.urlopen(f'http://127.0.0.1:{port}/api/{slug}/status')
        s_data = json.loads(s_res.read().decode())
        if s_data.get('state') == 'IDLE':
            break

    sum_res = urllib.request.urlopen(f'http://127.0.0.1:{port}/api/{slug}/results/summary')
    print(f"{name} Final Summary:", sum_res.read().decode())
    time.sleep(1.5)
