"""
Test PyOCD high-level session.open() with under-reset.
"""
from pyocd.core.helpers import ConnectHelper
from pyocd.core.session import Session

def test_high_level():
    probes = ConnectHelper.get_all_connected_probes(blocking=False)
    if not probes:
        print("No probes connected!")
        return

    probe = probes[0]
    print(f"Probe: {probe}  ID: {probe.unique_id}")

    # Try standard initialization but under-reset
    session = Session(probe, options={
        'target_override': 'cortex_m',
        'connect_mode': 'under-reset',
        'frequency': 1000000 # 1MHz
    })
    
    try:
        session.open()
        print("Session open() OK!")
        
        target = session.board.target
        idcode = target.read32(0xE0042000)
        
        dev_id = idcode & 0xFFF
        rev_id = (idcode >> 16) & 0xFFFF
        print(f"IDCODE = 0x{idcode:08X}  DEV_ID=0x{dev_id:03X}  REV_ID=0x{rev_id:04X}")
        
    except Exception as e:
        print(f"Session error: {type(e).__name__}: {e}")
    finally:
        try:
            session.close()
        except:
            pass

test_high_level()
