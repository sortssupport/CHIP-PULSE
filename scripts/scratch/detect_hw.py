import serial.tools.list_ports
import winreg
import json
import sys

def scan():
    print("=== 1. WINREG USB SERIAL / STLINK DISCOVERY ===")
    devices = []
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\USB")
        subkeys_count, _, _ = winreg.QueryInfoKey(key)
        for i in range(subkeys_count):
            vid_pid = winreg.EnumKey(key, i)
            try:
                sub_key = winreg.OpenKey(key, vid_pid)
                inst_count, _, _ = winreg.QueryInfoKey(sub_key)
                for j in range(inst_count):
                    inst_id = winreg.EnumKey(sub_key, j)
                    try:
                        device_key = winreg.OpenKey(sub_key, inst_id)
                        try:
                            fn, _ = winreg.QueryValueEx(device_key, "FriendlyName")
                        except Exception:
                            fn, _ = winreg.QueryValueEx(device_key, "DeviceDesc")
                        devices.append({"vid_pid": vid_pid, "inst": inst_id, "name": fn})
                    except Exception:
                        pass
            except Exception:
                pass
    except Exception as e:
        print(f"Error: {e}")

    for d in devices:
        print(f"  {d['vid_pid']} -> {d['name']}")

    print("\n=== 2. CORRECTED PYOCD PROBE SCAN ===")
    try:
        from pyocd.core.helpers import ConnectHelper
        probes = ConnectHelper.get_all_connected_probes()
        print(f"Found {len(probes)} connected probe(s):")
        for p in probes:
            print(f"  Probe Name: {p.product_name}")
            print(f"  Vendor: {p.vendor_name}")
            print(f"  Unique ID: {p.unique_id}")
    except Exception as e:
        print(f"PyOCD probe scan error: {e}")

if __name__ == "__main__":
    scan()
