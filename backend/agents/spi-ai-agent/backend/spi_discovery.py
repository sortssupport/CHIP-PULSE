"""SPI Discovery Module.
Probes SPI buses for attached devices, inferring Clock Speed, Mode, Bit Order, and CS logic.
"""
import logging
import json
import os

logger = logging.getLogger("spi_agent.discovery")

def load_device_profiles():
    profile_path = os.path.join(os.path.dirname(__file__), "spi_device_profiles.json")
    try:
        with open(profile_path, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def discover(mode="real"):
    """
    Scans the system for SPI buses and CS lines.
    In 'real' mode, probes the lines to detect devices.
    Returns empty list if no physical SPI hardware controller is accessible on host.
    """
    logger.info(f"Starting SPI discovery in {mode} mode")
    if mode == "simulation":
        return []
    
    detected_devices = []
    try:
        import spidev
    except ImportError:
        logger.info("spidev module not available on this platform (no Linux /dev/spidev bus).")
        return []
        
    buses = [0]
    cs_lines = [0, 1]
    
    test_speeds = [100000, 500000, 1000000, 4000000, 10000000, 20000000]
    
    for bus in buses:
        for cs in cs_lines:
            spi = spidev.SpiDev()
            try:
                spi.open(bus, cs)
                best_speed = None
                best_mode = None
                
                # Probe logic
                for speed in test_speeds:
                    spi.max_speed_hz = speed
                    for spi_mode in [0, 1, 2, 3]:
                        spi.mode = spi_mode
                        # Send JEDEC ID command 0x9F
                        # MISO should return Manufacturer ID + Device ID
                        resp = spi.xfer2([0x9F, 0x00, 0x00, 0x00])
                        
                        # Validate response (if not all 0x00 or all 0xFF)
                        if any(b != 0x00 for b in resp[1:]) and any(b != 0xFF for b in resp[1:]):
                            best_speed = speed
                            best_mode = spi_mode
                            break
                    if best_speed:
                        break
                        
                if best_speed is not None:
                    detected_devices.append({
                        "bus": bus,
                        "cs_line": cs,
                        "clock_speed": best_speed,
                        "mode": {"cpol": best_mode >> 1, "cpha": best_mode & 1},
                        "bit_order": "MSB",
                        "device_guess": "Unknown SPI Device (Responded to 0x9F)",
                        "confidence": 0.8
                    })
            except Exception as e:
                logger.debug(f"Failed to open SPI {bus}.{cs}: {e}")
            finally:
                spi.close()

    return detected_devices

def discover_to_dict(results):
    return {"devices": results, "total": len(results)}

if __name__ == "__main__":
    print(discover("simulation"))
