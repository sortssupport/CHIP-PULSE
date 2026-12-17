import asyncio, sys, os
sys.path.insert(0, r'F:\office\main_project\backend')
sys.path.insert(0, r'F:\office\main_project\backend\agents\spi-ai-agent\backend')

from spi_executor import SPIExecutor

async def test():
    executor = SPIExecutor(mode="real")
    executor.connect()
    print("Execution mode:", executor.execution_mode)
    tc = {
        "id": "SPI-TC-001",
        "name": "SPI Loopback 0x55",
        "stimulus": "CMD:SPI:SEND:0x55",
        "expected": "0x55",
        "timeout_ms": 1000
    }
    res = await executor.execute_test(tc)
    print("Result status:", res.get("status"))
    print("Raw log:", repr(res.get("raw_log")))
    print("Error:", res.get("error_msg"))
    executor.disconnect()

asyncio.run(test())
