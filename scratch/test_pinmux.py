import sys, os
sys.path.insert(0, os.path.abspath("."))
from backend.shared.swd_debugger import SWDDebugger

dbg = SWDDebugger()
tests = [
    "CMD:MUX:USART1:REMAP",
    "CMD:MUX:USART1:NOREMAP",
    "CMD:MUX:SPI1:REMAP",
    "CMD:MUX:SPI1:NOREMAP",
    "CMD:MUX:I2C1:REMAP",
    "CMD:MUX:I2C1:NOREMAP",
    "CMD:MUX:TIM1:REMAP",
    "CMD:MUX:TIM2:REMAP",
    "CMD:MUX:TIM3:REMAP",
    "CMD:MUX:TIM4:REMAP",
]

print("=== Testing Upgrade 2: Multi-Instance & Pinmux Switching ===")
all_pass = True
for cmd in tests:
    res = dbg.rtt_exchange(cmd + "\r\n", timeout_s=0.3)
    passed = "STATUS=PASS" in res.get("data", "")
    print(f"[{'PASS' if passed else 'FAIL'}] {cmd} -> {res.get('data', '').strip()}")
    if not passed:
        all_pass = False

print(f"Upgrade 2 Pinmux Result: {'ALL PASSED (100%)' if all_pass else 'SOME FAILED'}")
