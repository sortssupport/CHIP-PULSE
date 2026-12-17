import subprocess
import json
import serial.tools.list_ports

print("=== 1. PYSERIAL COM PORTS ===")
ports = list(serial.tools.list_ports.comports())
print(f"Count: {len(ports)}")
for p in ports:
    print(f"Port: {p.device} | Description: {p.description} | VID: {p.vid} | PID: {p.pid} | HWID: {p.hwid} | Mfg: {p.manufacturer}")

print("\n=== 2. POWERSHELL PNP DEVICES (ALL PRESENT) ===")
ps_cmd = """
Get-PnpDevice -PresentOnly | Select-Object FriendlyName, InstanceId, Class, Status, Problem, Description | ConvertTo-Json -Depth 2
"""
res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
try:
    data = json.loads(res.stdout)
    if isinstance(data, dict):
        data = [data]
    print(f"Total present devices: {len(data)}")
    for d in data:
        fname = str(d.get("FriendlyName", ""))
        inst = str(d.get("InstanceId", ""))
        cls = str(d.get("Class", ""))
        status = str(d.get("Status", ""))
        # Print USB / Port / Other interesting devices
        if "USB" in inst or cls in ["Ports", "USB", "USBDevice", "HIDClass", "UNKNOWN"] or any(k in fname.lower() for k in ["serial", "com", "st-link", "stlink", "ch340", "cp21", "ftdi", "esp", "mcu", "jlink", "pico", "cypress", "stm"]):
            print(f"  [{cls}] {fname} | Status={status} | ID={inst}")
except Exception as e:
    print("Error parsing:", e)
    print("Raw output:", res.stdout[:500])

print("\n=== 3. POWERSHELL ALL DEVICES (EVEN WITH DRIVER ISSUES) ===")
ps_cmd2 = """
Get-PnpDevice | Where-Object { $_.Status -ne 'OK' } | Select-Object FriendlyName, InstanceId, Class, Status, Problem | ConvertTo-Json -Depth 2
"""
res2 = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd2], capture_output=True, text=True)
try:
    data2 = json.loads(res2.stdout)
    if isinstance(data2, dict):
        data2 = [data2]
    print(f"Non-OK devices: {len(data2)}")
    for d in data2:
        inst = str(d.get("InstanceId", ""))
        fname = str(d.get("FriendlyName", ""))
        if "USB" in inst or "PORT" in inst.upper() or any(k in fname.lower() for k in ["usb", "serial", "st-link", "ch340"]):
            print(f"  [PROBLEM/ERROR] {fname} | Status={d.get('Status')} | Problem={d.get('Problem')} | ID={inst}")
except Exception as e:
    pass
