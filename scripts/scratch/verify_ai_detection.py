import sys
import time

sys.path.insert(0, r"f:\office\main_project\flasher-ai-agent\backend")

import ai_board_identifier
import board_detector

print("==================================================")
print("TEST 1: Dynamic SWD MCU Identification via Groq")
print("==================================================")
# Test unlisted DEV_ID 0x433 (STM32F401 series)
t0 = time.time()
res1 = ai_board_identifier.identify_swd_mcu(0x433, rev_id=0x1000, flash_kb=512, probe_desc="ST-Link V2")
t1 = time.time()
print(f"Lookup took: {t1 - t0:.2f}s")
assert res1 is not None, "AI resolution failed for 0x433"
print("MCU Name:     ", res1.get("mcuName"))
print("Core Info:    ", res1.get("coreInfo"))
print("Flash Size:   ", res1.get("flashSize"))
print("Detected IPs: ", res1.get("detectedIPs"))
print("Method:       ", res1.get("detectionMethod"))

print("\n==================================================")
print("TEST 2: Cache Performance Verification")
print("==================================================")
t0 = time.time()
res_cached = ai_board_identifier.identify_swd_mcu(0x433, rev_id=0x1000, flash_kb=512, probe_desc="ST-Link V2")
t1 = time.time()
print(f"Cached lookup took: {(t1 - t0)*1000:.3f}ms")
assert (t1 - t0) < 0.05, "Cache lookup too slow"
assert res_cached == res1, "Cached data mismatch"
print("Cache verification PASSED (< 50ms)!")

print("\n==================================================")
print("TEST 3: Dynamic USB/Serial Board Identification")
print("==================================================")
# Test unfamiliar USB board (e.g., custom ESP32-S3 or Raspberry Pi Pico clone)
t0 = time.time()
usb_res = ai_board_identifier.identify_usb_board(
    vid=0x303A, pid=0x1001, desc="ESP32-S3 USB JTAG/serial debug unit", mfg="Espressif", port="COM7"
)
t1 = time.time()
print(f"USB lookup took: {t1 - t0:.2f}s")
assert usb_res is not None, "AI USB resolution failed"
print("Board Name:   ", usb_res.get("boardName"))
print("Target MCU:   ", usb_res.get("targetMcu"))
print("Interface:    ", usb_res.get("interface"))
print("Detected IPs: ", usb_res.get("detectedIPs"))

print("\n==================================================")
print("TEST 4: Board Detector Simulation Profile Safe Check")
print("==================================================")
sim = board_detector.scan_connected_board(mode="simulation")
print("Simulation Board Name: ", sim.get("boardName"))
print("Simulation Status:     ", sim.get("status"))
assert sim.get("status") in ("SIMULATION", "HARDWARE_DETECTED"), "Simulation check failed"

print("\n==================================================")
print("ALL VERIFICATION TESTS PASSED SUCCESSFULLY!")
print("==================================================")
