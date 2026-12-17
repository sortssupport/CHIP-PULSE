import sys
sys.path.insert(0, r'f:\office\main_project\flasher-ai-agent\backend')
import board_detector

dev_id = 0x414
result = board_detector.STM32_DEV_ID_MAP.get(dev_id)
print("DEV_ID 0x414 in map:", result)

# Also check 0x410, 0x412 etc
for did in [0x410, 0x412, 0x414, 0x418, 0x420, 0x428, 0x430]:
    r = board_detector.STM32_DEV_ID_MAP.get(did)
    print(f"  0x{did:03X} -> {r[0] if r else 'MISSING'}")
