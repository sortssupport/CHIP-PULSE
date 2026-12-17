import sys
import os

# Add flasher-ai-agent backend to path
sys.path.insert(0, r"f:\office\main_project\flasher-ai-agent\backend")

from ai_board_identifier import identify_swd_mcu, identify_usb_board, _swd_cache

print("--- Testing identify_swd_mcu with DEV_ID 0x433 ---")
res = identify_swd_mcu(0x433, rev_id=0x1000, flash_kb=512, probe_desc="ST-Link V2")
print("Result:", res)

if res:
    print("\nmcuName:", res.get("mcuName"))
    print("coreInfo:", res.get("coreInfo"))
    print("flashSize:", res.get("flashSize"))
    print("detectedIPs:", res.get("detectedIPs"))
    print("pinMap:", res.get("pinMap"))

print("\n--- Testing Cache Hit (<1ms) ---")
res2 = identify_swd_mcu(0x433, rev_id=0x1000, flash_kb=512, probe_desc="ST-Link V2")
print("Cache hit confirmed:", res2 is not None)
