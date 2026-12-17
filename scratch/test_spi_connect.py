import sys, os
sys.path.insert(0, r'F:\office\main_project\backend')
sys.path.insert(0, r'F:\office\main_project\backend\agents\spi-ai-agent\backend')

from spi_executor import SPIExecutor

print("Instantiating SPIExecutor(mode='real')...")
executor = SPIExecutor(mode="real")
print("Calling executor.connect()...")
executor.connect()
print("Hardware connected?", executor.hardware_connected)
print("Execution mode:", executor.execution_mode)
print("Connect error:", executor.connect_error)
print("Port:", executor.port)
print("SWD probe detected:", executor.swd_probe_detected)
executor.disconnect()
print("Disconnected cleanly.")
