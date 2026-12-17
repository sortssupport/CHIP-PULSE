import serial.tools.list_ports

def is_bluetooth(p):
    text = f"{p.device} {p.description or ''} {p.manufacturer or ''} {p.hwid or ''}".lower()
    return any(k in text for k in ['bluetooth', 'bth', 'rfcomm', 'standard serial over bluetooth'])

raw = list(serial.tools.list_ports.comports())
clean = [p for p in raw if not is_bluetooth(p)]
print(f"Raw ports: {len(raw)}, Clean non-Bluetooth ports: {len(clean)}")
for p in raw:
    print(f"  [{'BT' if is_bluetooth(p) else 'REAL'}] {p.device}: {p.description} (hwid={p.hwid})")
