"""
SWD IDCODE read with proper DP power-up sequence.
"""
from pyocd.core.helpers import ConnectHelper
from pyocd.core.session import Session
import time

probes = ConnectHelper.get_all_connected_probes(blocking=False)
if not probes:
    print("No probes connected!")
    exit()

probe = probes[0]
print(f"Probe: {probe}  ID: {probe.unique_id}")

session = Session(probe, options={
    'target_override': 'cortex_m',
    'connect_mode': 'attach',
    'no_init': True
})
probe.session = session
probe.open()
print("open() OK")

probe.connect('swd')
print("connect(swd) OK")

probe.swj_sequence(51, 0x0FFFFFFFFFFFF)
probe.swj_sequence(8, 0x00)
print("SWD line reset OK")

# Read DPIDR
try:
    dpidr = probe.read_dp(0x00)
    print(f"DPIDR = 0x{dpidr:08X}")
except Exception as e:
    print(f"DPIDR error: {e}")

# Power up debug domain
try:
    probe.write_dp(0x04, 0x50000000)
    time.sleep(0.05)
    ctrl_stat = probe.read_dp(0x04)
    print(f"CTRL/STAT = 0x{ctrl_stat:08X}")
    ack = (ctrl_stat & 0xA0000000) == 0xA0000000
    print(f"Power ACK: {ack}")
except Exception as e:
    print(f"CTRL/STAT error: {e}")

# Select AP0 bank0
try:
    probe.write_dp(0x08, 0x00000000)
    print("SELECT = 0x00000000 OK")
except Exception as e:
    print(f"SELECT error: {e}")

# Write AHB-AP CSW
try:
    probe.write_ap(0x00, 0x23000052)
    print("CSW write OK")
except Exception as e:
    print(f"CSW error: {e}")

# Write TAR
DBGMCU_IDCODE = 0xE0042000
try:
    probe.write_ap(0x04, DBGMCU_IDCODE)
    print("TAR write OK")
except Exception as e:
    print(f"TAR error: {e}")

# Read DRW twice (pipeline flush)
try:
    _ = probe.read_ap(0x0C)
    idcode = probe.read_ap(0x0C)
    dev_id = idcode & 0xFFF
    rev_id = (idcode >> 16) & 0xFFFF
    print(f"IDCODE = 0x{idcode:08X}  DEV_ID=0x{dev_id:03X}  REV_ID=0x{rev_id:04X}")
except Exception as e:
    print(f"DRW read error: {type(e).__name__}: {e}")

# Also try read32
try:
    val32 = probe.read32(DBGMCU_IDCODE)
    print(f"read32(0xE0042000) = 0x{val32:08X}  DEV_ID=0x{val32&0xFFF:03X}")
except Exception as e:
    print(f"read32 error: {type(e).__name__}: {e}")

probe.disconnect()
probe.close()
print("Done.")
