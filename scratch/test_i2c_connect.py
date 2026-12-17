import sys, os
sys.path.insert(0, r'F:\office\main_project\backend')
sys.path.insert(0, r'F:\office\main_project\backend\agents\i2c-ai-agent\backend')

from i2c_executor import I2CExecutor

print("Instantiating I2CExecutor(mode='real')...")
executor = I2CExecutor(mode="real")
print("Calling executor.connect()...")
executor.connect()
print("Hardware connected?", executor.hardware_connected)
print("Execution mode:", executor.execution_mode)
print("Connect error:", executor.connect_error)
print("Port:", executor.port)
print("SWD probe detected:", executor.swd_probe_detected)
executor.disconnect()
