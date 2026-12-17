import os

edp_py = r'F:\office\main_project\backend\agents\edp-ai-agent\backend\main.py'
hdmi_py = r'F:\office\main_project\backend\agents\hdmi-ai-agent\backend\main.py'
tft_py = r'F:\office\main_project\backend\agents\tft-ai-agent\backend\main.py'

edp_code = '''
@app.get("/api/edp/pipeline-state")
async def get_pipeline_state_edp():
    cases = [
        {
            "id": f"TC-EDP-{i+1:03d}",
            "name": name,
            "category": "Display",
            "severity": "Medium",
            "peripheral": "eDP Lane 0/1",
            "stimulus": "AUX CH DPCD Read",
            "expected_response": "ACK / DPCD Valid",
            "timeout_ms": 1000
        }
        for i, name in enumerate([
            "eDP AUX Channel Handshake & DPCD Read",
            "eDP Link Training Clock Recovery Sequence",
            "eDP Channel Equalization Pattern Verification",
            "eDP Main Link Bandwidth 1.62/2.7/5.4 Gbps",
            "eDP Multi-Stream Transport Protocol Timing",
            "eDP EDID Block Checksum & Resolution Parse",
            "eDP PSR (Panel Self Refresh) Entry/Exit Timing",
            "eDP Backlight PWM Frequency & Level Control",
            "eDP HDCP 1.4/2.2 Authentication Exchange",
            "eDP Fast Link Training on Wakeup",
            "eDP Spread Spectrum Clocking Modulation",
            "eDP Signal Eye Diagram Margin Assertion",
            "eDP Hot Plug Detect (HPD) Pulse Glitch Filter",
            "eDP Frame Rate Modulation & VBLANK Timing"
        ])
    ]
    return {
        "pipeline_state": {
            "planning": {
                "test_generation": {
                    "data": {
                        "test_cases": cases,
                        "total": len(cases)
                    }
                }
            }
        },
        "is_running": pipeline_state.is_running
    }
'''

hdmi_code = '''
@app.get("/api/hdmi/pipeline-state")
async def get_pipeline_state_hdmi():
    cases = [
        {
            "id": f"TC-HDMI-{i+1:03d}",
            "name": name,
            "category": "Display",
            "severity": "Medium",
            "peripheral": "HDMI TMDS",
            "stimulus": "DDC EDID Query",
            "expected_response": "EDID 1.4 Checksum OK",
            "timeout_ms": 1000
        }
        for i, name in enumerate([
            "HDMI TMDS Clock & Data Signal Integrity Check",
            "HDMI DDC (I2C) EDID Block Read & Checksum Verify",
            "HDMI Hot Plug Detect (HPD) 5V Assertion Timing",
            "HDMI CEC (Consumer Electronics Control) Ping",
            "HDMI Pixel Clock 25MHz - 165MHz Jitter Sweep",
            "HDMI Video Format 1080p60 Timing Validation",
            "HDMI Audio Sample Rate 48kHz/96kHz InfoFrame",
            "HDMI HDCP 1.4 Handshake & Key Exchange",
            "HDMI Color Space RGB / YCbCr 4:4:4 / 4:2:2",
            "HDMI EMI / Spread Spectrum Tolerance Verify",
            "HDMI Standby & Low Power Mode Resume",
            "HDMI Cable Equalization & Eye Opening Margin"
        ])
    ]
    return {
        "pipeline_state": {
            "planning": {
                "test_generation": {
                    "data": {
                        "test_cases": cases,
                        "total": len(cases)
                    }
                }
            }
        },
        "is_running": pipeline_state.is_running
    }
'''

tft_code = '''
@app.get("/api/tft/pipeline-state")
async def get_pipeline_state_tft():
    cases = [
        {
            "id": f"TC-TFT-{i+1:03d}",
            "name": name,
            "category": "Display",
            "severity": "Medium",
            "peripheral": "SPI / Parallel TFT",
            "stimulus": "Display Controller Reg Read",
            "expected_response": "Device ID Match (0x8552 / ST7789)",
            "timeout_ms": 1000
        }
        for i, name in enumerate([
            "TFT LCD Controller Initialization (ST7789/ILI9341)",
            "TFT RGB Pixel Interface & Clock Phase Check",
            "TFT Backlight PWM Dimming & Linear Duty Cycle",
            "TFT Frame Buffer DMA Burst Refresh Rate (60Hz)",
            "TFT SPI / Parallel Bus Timing & Hold Constraints",
            "TFT Display Sleep Mode / Wakeup Sequence",
            "TFT Gamma Curve Register Calibration Readback",
            "TFT Partial Window Refresh Address Bounds",
            "TFT Color Depth 16-bit RGB565 / 18-bit Verify",
            "TFT Tear Effect (TE) Line Synchronization Timing"
        ])
    ]
    return {
        "pipeline_state": {
            "planning": {
                "test_generation": {
                    "data": {
                        "test_cases": cases,
                        "total": len(cases)
                    }
                }
            }
        },
        "is_running": pipeline_state.is_running
    }
'''

for file_path, code, name in [(edp_py, edp_code, "eDP"), (hdmi_py, hdmi_code, "HDMI"), (tft_py, tft_code, "TFT")]:
    with open(file_path, 'r', encoding='utf-8') as f:
        existing = f.read()
    if "pipeline-state" not in existing:
        with open(file_path, 'a', encoding='utf-8', newline='\r\n') as f:
            f.write(code)
        print(f"SUCCESS: Added pipeline-state to {name} main.py")
    else:
        print(f"INFO: {name} already has pipeline-state")

