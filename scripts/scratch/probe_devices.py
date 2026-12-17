import subprocess
import json
import re

ps_script = """
Get-PnpDevice -PresentOnly | Where-Object { $_.Status -eq 'OK' } | Select-Object FriendlyName, InstanceId, Class, Status | ConvertTo-Json
"""

res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
try:
    data = json.loads(res.stdout)
    if isinstance(data, dict):
        data = [data]
    print(f"Total present devices: {len(data)}")
    for d in data:
        fname = str(d.get("FriendlyName", ""))
        inst = str(d.get("InstanceId", ""))
        cls = str(d.get("Class", ""))
        if any(keyword in (fname + inst + cls).lower() for keyword in ["usb", "port", "com", "stlink", "st-link", "ch340", "cp210", "ftdi", "esp", "mcu", "serial", "jlink", "pico"]):
            print(f"[{cls}] {fname} | ID: {inst}")
except Exception as e:
    print("Error parsing JSON:", e)
    print("Raw output:", res.stdout[:500])
