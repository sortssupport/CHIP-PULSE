"""Discovery helper for HDMI physical and virtual ports."""
def discover():
    return [{"port": "HDMI_TX_0", "description": "Onboard HDMI 2.0 Transmitter PHY"}]

def discover_to_dict(results):
    return {"ports": results}
