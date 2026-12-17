"""
Test PyOCD direct DP/AP reads on ST-Link WITHOUT swj_sequence.
"""
from pyocd.core.helpers import ConnectHelper
from pyocd.core.session import Session

def test_stlink_direct():
    probes = ConnectHelper.get_all_connected_probes(blocking=False)
    if not probes:
        print("No probes connected!")
        return

    probe = probes[0]
    print(f"Probe: {probe}")

    session = Session(probe, options={
        'target_override': 'cortex_m',
        'connect_mode': 'attach',
        'no_init': True
    })
    probe.session = session
    probe.open()
    
    try:
        probe.connect('swd')
        print("SWD Connected (ST-Link does internal init).")
        
        # The ST-Link probe implementation already handles the SWD initialization.
        # We can just try reading the DP IDCODE directly.
        dpidr = probe.read_dp(0)
        print(f"DPIDR = 0x{dpidr:08X}")
        
        # STLinkProbe also handles DP AP selection automatically in write_ap/read_ap!
        # But we still need to set AP CSW to 32-bit (0x23000052)
        probe.write_ap(0x00, 0x23000052)
        print("Wrote AP CSW.")
        
        # Write TAR
        probe.write_ap(0x04, 0xE0042000)
        print("Wrote AP TAR.")
        
        # Read DRW (dummy)
        probe.read_ap(0x0C)
        
        # Read DRW (actual)
        idcode = probe.read_ap(0x0C)
        print(f"DBGMCU_IDCODE = 0x{idcode:08X}")
        print(f"DEV_ID = 0x{idcode & 0xFFF:03X}")
        
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")
    finally:
        probe.disconnect()
        probe.close()

if __name__ == "__main__":
    test_stlink_direct()
