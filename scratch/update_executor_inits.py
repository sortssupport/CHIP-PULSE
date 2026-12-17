import os

AGENTS_DIR = r"F:\office\main_project\backend\agents"

executor_files = [
    ("spi-ai-agent", "spi_executor.py", "SPI"),
    ("i2c-ai-agent", "i2c_executor.py", "I2C"),
    ("adc-ai-agent", "adc_executor.py", "ADC"),
    ("can-ai-agent", "can_executor.py", "CAN"),
    ("dac-ai-agent", "dac_executor.py", "DAC"),
    ("gpio-ai-agent", "gpio_executor.py", "GPIO"),
    ("pwm-ai-agent", "pwm_executor.py", "PWM"),
    ("uart-ai-agent", "uart_executor.py", "UART"),
]

for agent, filename, ip in executor_files:
    filepath = os.path.join(AGENTS_DIR, agent, "backend", filename)
    if not os.path.exists(filepath):
        continue
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read().replace('\r\n', '\n')
    
    # Replace __init__ definition to flexible *args, **kwargs
    old_init_header = f"    def __init__(self, mode: str = \"real\", port: str = \"COM3\", baud: int = 115200, timeout_s: float = 2.0, **kwargs):"
    new_init_header = f"    def __init__(self, *args, **kwargs):"
    
    old_init_body = f"""        self.mode = "real"  # Simulation mode strictly disabled
        # Accept port override or kwarg port
        resolved_port = kwargs.get("port", port)
        self.port = resolved_port or "COM3"
        self.baud = baud if baud and baud > 0 else 115200
        self.timeout_s = timeout_s if timeout_s and timeout_s > 0 else 2.0
        self.ser: Optional[serial.Serial] = None
        self.ip_name = "{ip}"
        self.connect_error: Optional[str] = None"""

    new_init_body = f"""        self.mode = "real"
        resolved_port = kwargs.get("port")
        if not resolved_port and len(args) > 1 and isinstance(args[1], str) and (args[1].startswith("COM") or args[1].startswith("loop://")):
            resolved_port = args[1]
        self.port = resolved_port or "COM3"
        self.baud = kwargs.get("baud") or (args[2] if len(args) > 2 and isinstance(args[2], int) else 115200)
        self.timeout_s = kwargs.get("timeout_s", 2.0)
        self.ser: Optional[serial.Serial] = None
        self.ip_name = "{ip}"
        self.connect_error: Optional[str] = None"""

    if old_init_header in content:
        content = content.replace(old_init_header, new_init_header, 1)
        content = content.replace(old_init_body, new_init_body, 1)
        with open(filepath, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(content.replace('\n', '\r\n'))
        print(f"Updated {agent}/{filename}")
    else:
        print(f"Header not found in {agent}/{filename}")

print("Done updating executor inits.")

