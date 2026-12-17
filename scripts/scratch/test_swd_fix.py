import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_swd")

def test_identify():
    try:
        from pyocd.core.helpers import ConnectHelper
        from pyocd.core.session import Session

        probes = ConnectHelper.get_all_connected_probes(blocking=False)
        print("Connected probes:", probes)
        if not probes:
            print("No probes connected.")
            return None

        probe = probes[0]
        # Attach session to probe so assert self.session is not None passes
        session = Session(probe, options={'target_override': 'cortex_m', 'connect_mode': 'attach', 'no_init': True})
        probe.session = session

        probe.open()
        try:
            probe.connect('swd')
            probe.swj_sequence(51, 0x0FFFFFFFFFFFF)
            probe.swd_sequence([(8, 0x00)])

            # Write CSW
            probe.write_ap(0x00, 0x23000052)

            # Read DBGMCU_IDCODE (0xE0042000)
            probe.write_ap(0x04, 0xE0042000)
            probe.read_ap(0x0C)  # pipeline flush
            idcode_val = probe.read_ap(0x0C)

            dev_id = idcode_val & 0xFFF
            rev_id = (idcode_val >> 16) & 0xFFFF
            print(f"SUCCESS: Raw IDCODE = 0x{idcode_val:08X} (DEV_ID = 0x{dev_id:03X}, REV_ID = 0x{rev_id:04X})")
            return dev_id, rev_id
        finally:
            try:
                probe.disconnect()
            except Exception:
                pass
            try:
                probe.close()
            except Exception:
                pass
    except Exception as e:
        print("Error during test:", type(e).__name__, e)
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    test_identify()
