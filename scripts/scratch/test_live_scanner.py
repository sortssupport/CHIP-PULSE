import subprocess
import json
import serial.tools.list_ports

def get_live_hardware():
    print("=== 1. Checking Live COM Ports ===")
    com_ports = list(serial.tools.list_ports.comports())
    print(f"Active COM Ports Found: {len(com_ports)}")
    for p in com_ports:
        print(f"  Port: {p.device} | Desc: {p.description} | VID={p.vid} | PID={p.pid} | Mfg={p.manufacturer}")

    print("\n=== 2. Checking Live Present-Only USB PnP Devices ===")
    ps_cmd = 'Get-PnpDevice -PresentOnly | Where-Object { $_.Status -eq "OK" -and ($_.Class -in @("Ports","USB","USBDevice") -or $_.FriendlyName -match "ST-Link|J-Link|FTDI|CH340|CP210|ESP|Silicon Labs|Pico|CMSIS") } | Select-Object FriendlyName, InstanceId, Class, Status | ConvertTo-Json'
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
    
    present_devices = []
    try:
        if res.stdout.strip():
            data = json.loads(res.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data:
                fname = d.get("FriendlyName", "")
                inst = d.get("InstanceId", "")
                cls = d.get("Class", "")
                # Ignore internal laptop root hubs and bluetooth
                if not any(skip in fname.lower() for skip in ["root hub", "host controller", "composite device", "bluetooth", "webcam"]):
                    present_devices.append(d)
                    print(f"  [Present Device] {fname} (Class: {cls}, ID: {inst})")
    except Exception as e:
        print("JSON parse error:", e)

    print(f"Total relevant present hardware: {len(present_devices)}")
    return com_ports, present_devices

if __name__ == "__main__":
    get_live_hardware()
