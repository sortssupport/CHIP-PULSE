import re

# 1. Update i2c main.py
i2c_path = 'backend/agents/i2c-ai-agent/backend/main.py'
with open(i2c_path, 'r', encoding='utf-8') as f:
    i2c_txt = f.read()

old_i2c_board = 'target_mcu = self.board_context.get("targetMcu", "STM32F103xE")'
new_i2c_board = '''target_mcu = self.board_context.get("targetMcu", "STM32F103xE")
            com_port = self.board_context.get("comPort", "COM3")
            import re
            m = re.search(r"(COM\\d+)", str(com_port), re.IGNORECASE)
            self.port = m.group(1).upper() if m else str(com_port)'''
if 'self.port = m.group' not in i2c_txt:
    i2c_txt = i2c_txt.replace(old_i2c_board, new_i2c_board, 1)

i2c_txt = i2c_txt.replace('executor = I2CExecutor(self.mode, port="loop://", baud=self.speed_hz)',
                          'executor = I2CExecutor(self.mode, port=getattr(self, "port", "COM3"), baud=self.speed_hz)')
i2c_txt = i2c_txt.replace('"port": "loop://",', '"port": getattr(self, "port", "COM3"),')

with open(i2c_path, 'w', encoding='utf-8') as f:
    f.write(i2c_txt)
print('[OK] Patched i2c main.py')

# 2. Update spi main.py
spi_path = 'backend/agents/spi-ai-agent/backend/main.py'
with open(spi_path, 'r', encoding='utf-8') as f:
    spi_txt = f.read()

old_spi_board = 'target_mcu = self.board_context.get("targetMcu", "STM32F103xE")'
new_spi_board = '''target_mcu = self.board_context.get("targetMcu", "STM32F103xE")
            com_port = self.board_context.get("comPort", "COM3")
            import re
            m = re.search(r"(COM\\d+)", str(com_port), re.IGNORECASE)
            self.port = m.group(1).upper() if m else str(com_port)'''
if 'self.port = m.group' not in spi_txt:
    spi_txt = spi_txt.replace(old_spi_board, new_spi_board, 1)

spi_txt = spi_txt.replace('executor = SPIExecutor(self.mode, self.req.bus, self.req.cs_line, self.req.speed, self.req.cpol, self.req.cpha, self.req.bit_order)',
                          'executor = SPIExecutor(self.mode, self.req.bus, self.req.cs_line, self.req.speed, self.req.cpol, self.req.cpha, self.req.bit_order, port=getattr(self, "port", "COM3"))')

with open(spi_path, 'w', encoding='utf-8') as f:
    f.write(spi_txt)
print('[OK] Patched spi main.py')

