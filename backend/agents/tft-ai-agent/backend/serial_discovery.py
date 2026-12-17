def discover():
    return [{"port": "TFT_RGB_0", "description": "Parallel RGB / MIPI-DSI TFT Display Core"}]

def discover_to_dict(results):
    return {"ports": results}
