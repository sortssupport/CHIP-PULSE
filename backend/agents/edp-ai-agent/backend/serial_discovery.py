def discover():
    return [{"port": "eDP_DPCD_0", "description": "Embedded DisplayPort PHY Core 0"}]

def discover_to_dict(results):
    return {"ports": results}
