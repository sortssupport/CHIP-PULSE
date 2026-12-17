import sys, os
sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("backend"))

from backend.shared.swd_debugger import swd_debugger
import time

res = swd_debugger.open_rtt_session()
print('Connected to RTT:', res.get('rtt_found'), res.get('cb_hex'))

commands = [
    'PING\r\n',
    'INIT:115200\r\n',
    'BURST:16\r\n',
    'UART_PATTERN:0x55\r\n',
    'SPI_PING:1\r\n',
    'SPI_CLK_DIV:4\r\n',
    'SPI_PAT:0xAA\r\n',
    'I2C_INIT:100000\r\n',
    'I2C_WRITE:0x48:0x00:0xA5\r\n',
    'CAN_BAUD:500\r\n',
    'GPIO_SET:PC13:1\r\n',
    'GPIO_SET:PC13:0\r\n',
    'ADC_CALIB:0\r\n',
    'PWM_FREQ:10000\r\n',
    'PWM_DUTY:50\r\n'
]

for cmd in commands:
    resp = swd_debugger.rtt_exchange(cmd, timeout_s=0.6, rtt_handle=res)
    data = resp.get("data", "")
    print(f"CMD: {cmd.strip():28} -> RESP: {repr(data.strip())}")

swd_debugger.close_rtt_session(res)
