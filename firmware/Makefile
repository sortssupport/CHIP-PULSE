# =============================================================
# Makefile — Universal MCU Validation Firmware
# Usage:
#   make TARGET=stm32f1                  Build for STM32F103xE
#   make TARGET=stm32f4                  Build for STM32F407VG
#   make TARGET=stm32f1 flash            Build + flash via pyocd
#   make TARGET=stm32f1 SKIP_DEST=1     Smoke mode (skip stress/long-run)
#   make clean
# =============================================================

TARGET     ?= stm32f1
BUILD_DIR  ?= build/$(TARGET)
SKIP_DEST  ?= 0
VALIDATE_UART ?= 1
VALIDATE_SPI  ?= 0
VALIDATE_I2C  ?= 0
VALIDATE_GPIO ?= 0

# ── Toolchain ─────────────────────────────────────────────────
PREFIX   = arm-none-eabi-
CC       = $(PREFIX)gcc
AS       = $(PREFIX)gcc -x assembler-with-cpp
OBJCOPY  = $(PREFIX)objcopy
SIZE     = $(PREFIX)size

# ── Target-specific settings ──────────────────────────────────
ifeq ($(TARGET),stm32f1)
  CPU       = -mcpu=cortex-m3 -mthumb
  LINKER_LD = targets/stm32f1/linker.ld
  STARTUP   = targets/stm32f1/startup.s
  HAL_SRCS  = targets/stm32f1/system_hal.c \
              targets/stm32f1/uart_hal.c
  DEFS      = -DSTM32F103xE
  PYOCD_TARGET = stm32f103xe

else ifeq ($(TARGET),stm32f4)
  CPU       = -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
  LINKER_LD = targets/stm32f4/linker.ld
  STARTUP   = targets/stm32f4/startup.s
  HAL_SRCS  = targets/stm32f4/system_hal.c \
              targets/stm32f4/uart_hal.c
  DEFS      = -DSTM32F407VG
  PYOCD_TARGET = stm32f407vg

else
  $(error "Unknown TARGET=$(TARGET). Use: stm32f1, stm32f4")
endif

# ── Source files ──────────────────────────────────────────────
C_SRCS = \
    main.c \
    protocol/crc16.c \
    protocol/telemetry.c \
    uart/uart_tests.c \
    uart/uart_validator.c \
    $(HAL_SRCS)

ASM_SRCS = $(STARTUP)

OBJS = $(addprefix $(BUILD_DIR)/, \
       $(C_SRCS:.c=.o) \
       $(ASM_SRCS:.s=.o))

# ── Compiler flags ─────────────────────────────────────────────
CFLAGS  = $(CPU) -O2 -Wall -Wextra -std=c99 \
          -ffunction-sections -fdata-sections \
          -nostdlib \
          -I. -Icommon -Ihal -Iprotocol -Icore -Iuart \
          $(DEFS) \
          -DVALIDATE_UART=$(VALIDATE_UART) \
          -DVALIDATE_SPI=$(VALIDATE_SPI) \
          -DVALIDATE_I2C=$(VALIDATE_I2C) \
          -DVALIDATE_GPIO=$(VALIDATE_GPIO) \
          -DSKIP_DESTRUCTIVE=$(SKIP_DEST)

ASFLAGS = $(CPU)

LDFLAGS = $(CPU) \
          -T$(LINKER_LD) \
          -Wl,--gc-sections \
          -nostdlib \
          -Wl,-Map=$(BUILD_DIR)/firmware.map

# ── Targets ────────────────────────────────────────────────────
all: $(BUILD_DIR)/firmware.hex $(BUILD_DIR)/firmware.bin

# Link
$(BUILD_DIR)/firmware.elf: $(OBJS)
	$(CC) $(LDFLAGS) -o $@ $^
	$(SIZE) $@

# HEX + BIN
$(BUILD_DIR)/firmware.hex: $(BUILD_DIR)/firmware.elf
	$(OBJCOPY) -O ihex $< $@
	@echo "  [OK] $(BUILD_DIR)/firmware.hex ready"

$(BUILD_DIR)/firmware.bin: $(BUILD_DIR)/firmware.elf
	$(OBJCOPY) -O binary $< $@

# Compile C
$(BUILD_DIR)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

# Assemble
$(BUILD_DIR)/%.o: %.s
	@mkdir -p $(dir $@)
	$(AS) $(ASFLAGS) -c $< -o $@

# Flash via pyocd
flash: $(BUILD_DIR)/firmware.hex
	pyocd flash --target $(PYOCD_TARGET) $(BUILD_DIR)/firmware.hex

# Flash via OpenOCD (alternative)
flash-openocd: $(BUILD_DIR)/firmware.hex
	openocd -f interface/stlink.cfg -f target/stm32f1x.cfg \
	  -c "program $(BUILD_DIR)/firmware.hex verify reset exit"

clean:
	rm -rf build/

.PHONY: all flash flash-openocd clean
