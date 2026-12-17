import subprocess
import json

def get_pci_devices():
    ps_cmd = 'Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like "PCI*" } | Select-Object -First 4 FriendlyName, InstanceId | ConvertTo-Json'
    res = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True)
    try:
        return json.loads(res.stdout)
    except Exception as e:
        return {"error": str(e), "raw": res.stdout}

def get_monitors():
    ps_cmd = 'Get-CimInstance Win32_VideoController | Select-Object Name, VideoProcessor, AdapterRAM, CurrentHorizontalResolution, CurrentVerticalResolution | ConvertTo-Json'
    res = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True)
    try:
        return json.loads(res.stdout)
    except Exception as e:
        return {"error": str(e), "raw": res.stdout}

print("PCI Devices:", json.dumps(get_pci_devices(), indent=2))
print("Monitors:", json.dumps(get_monitors(), indent=2))

