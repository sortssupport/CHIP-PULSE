import urllib.request, json

agents = [
    ('uart', 8000), ('spi', 8001), ('i2c', 8002), ('can', 8003),
    ('gpio', 8004), ('ethernet', 8005), ('usb', 8006), ('pcie', 8007),
    ('emmc', 8008), ('hdmi', 8009), ('edp', 8010), ('tft', 8011),
    ('flasher', 8012), ('adc', 8013), ('dac', 8014), ('pwm', 8015)
]

for name, port in agents:
    for path in [f'/api/{name}/status', f'/api/{name}/engine/status', f'/api/status']:
        try:
            url = f'http://127.0.0.1:{port}{path}'
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=0.5) as resp:
                data = json.loads(resp.read().decode())
                print(f'{name:<10} (port {port}): {path} -> hw_conn={data.get("hardware_connected")} port={data.get("port") or data.get("com_port") or data.get("configured_port")}')
                break
        except Exception:
            pass
