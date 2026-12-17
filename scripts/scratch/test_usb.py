import subprocess
import json
import serial.tools.list_ports

print("=== COM PORTS ===")
for p in serial.tools.list_ports.comports():
    print(f"Device: {p.device}, Description: {p.description}, VID: {hex(p.vid) if p.vid else None}, PID: {hex(p.pid) if p.pid else None}")

print("\n=== USB PNP DEVICES ===")
try:
    ps_cmd = 'Get-PnpDevice -PresentOnly | Select-Object FriendlyName, InstanceId | ConvertTo-Json'
    res = subprocess.run(['powershell', '-Command', ps_cmd], capture_output=True, text=True)
    items = json.loads(res.stdout)
    if isinstance(items, dict):
        items = [items]
    for item in items:
        inst = item.get('InstanceId', '')
        if 'VID_' in inst:
            print(f"{item.get('FriendlyName')} -> {inst}")
except Exception as e:
    print("Error querying PnP:", e)
