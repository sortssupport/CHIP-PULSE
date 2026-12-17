import subprocess
import json

ps_cmd = (
    "Get-PnpDevice -PresentOnly | "
    "Where-Object { ($_.InstanceId -like '*VID_*') -or ($_.InstanceId -like '*USB*') -or ($_.InstanceId -like '*HID*') } | "
    "Select-Object InstanceId,FriendlyName,Manufacturer,Status | "
    "ConvertTo-Json -Compress"
)
res = subprocess.run(
    ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-NonInteractive', '-Command', ps_cmd],
    capture_output=True,
    text=True
)
print('returncode:', res.returncode)
try:
    devs = json.loads(res.stdout)
    if isinstance(devs, dict):
        devs = [devs]
    print('count devices:', len(devs))
    for d in devs:
        if '0483' in str(d.get('InstanceId', '')):
            print('Found ST-Link:', d)
except Exception as e:
    print('JSON error:', e)
    print('STDOUT:', res.stdout[:200])
    print('STDERR:', res.stderr[:200])
