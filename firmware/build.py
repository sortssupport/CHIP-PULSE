"""
build.py — Universal MCU Validation Firmware Python Builder
No external 'make' or shell dependencies needed.
Works natively on Windows with the Arm GNU Toolchain.
"""
import os
import sys
import subprocess
import shutil

TOOLCHAIN_BIN = r"C:\Program Files\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin"
os.environ["PATH"] = TOOLCHAIN_BIN + os.pathsep + os.environ["PATH"]

CC = shutil.which("arm-none-eabi-gcc")
OBJCOPY = shutil.which("arm-none-eabi-objcopy")
SIZE = shutil.which("arm-none-eabi-size")

if not CC:
    print(f"[ERROR] arm-none-eabi-gcc not found in {TOOLCHAIN_BIN}")
    sys.exit(1)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BUILD_DIR = os.path.join(BASE_DIR, "build", "stm32f1")
os.makedirs(BUILD_DIR, exist_ok=True)

CPU = ["-mcpu=cortex-m3", "-mthumb"]
# Dynamic IP selection from CLI arguments (e.g. python build.py uart spi gpio can adc dac pwm)
args_lower = [a.lower() for a in sys.argv[1:] if a.lower() != "flash"]
if args_lower and "all" not in args_lower:
    val_uart = 1 if any("uart" in a for a in args_lower) else 0
    val_spi  = 1 if any("spi" in a for a in args_lower) else 0
    val_i2c  = 1 if any("i2c" in a for a in args_lower) else 0
    val_gpio = 1 if any("gpio" in a for a in args_lower) else 0
    val_can  = 1 if any("can" in a for a in args_lower) else 0
    val_adc  = 1 if any("adc" in a for a in args_lower) else 0
    val_dac  = 1 if any("dac" in a for a in args_lower) else 0
    val_pwm  = 1 if any("pwm" in a for a in args_lower) else 0
else:
    val_uart = 1
    val_spi  = 1
    val_i2c  = 1
    val_gpio = 1
    val_can  = 1
    val_adc  = 1
    val_dac  = 1
    val_pwm  = 1

CFLAGS = CPU + [
    "-O2", "-Wall", "-Wextra", "-std=c99",
    "-ffunction-sections", "-fdata-sections", "-fstack-usage",
    "--specs=nano.specs", "--specs=nosys.specs",
    f"-I{BASE_DIR}",
    f"-I{os.path.join(BASE_DIR, 'common')}",
    f"-I{os.path.join(BASE_DIR, 'hal')}",
    f"-I{os.path.join(BASE_DIR, 'protocol')}",
    f"-I{os.path.join(BASE_DIR, 'core')}",
    f"-I{os.path.join(BASE_DIR, 'uart')}",
    f"-I{os.path.join(BASE_DIR, 'spi')}",
    f"-I{os.path.join(BASE_DIR, 'gpio')}",
    f"-I{os.path.join(BASE_DIR, 'i2c')}",
    f"-I{os.path.join(BASE_DIR, 'can')}",
    f"-I{os.path.join(BASE_DIR, 'adc')}",
    f"-I{os.path.join(BASE_DIR, 'dac')}",
    f"-I{os.path.join(BASE_DIR, 'pwm')}",
    "-DSTM32F103xE",
    f"-DVALIDATE_UART={val_uart}",
    f"-DVALIDATE_SPI={val_spi}",
    f"-DVALIDATE_I2C={val_i2c}",
    f"-DVALIDATE_GPIO={val_gpio}",
    f"-DVALIDATE_CAN={val_can}",
    f"-DVALIDATE_ADC={val_adc}",
    f"-DVALIDATE_DAC={val_dac}",
    f"-DVALIDATE_PWM={val_pwm}",
    "-DSKIP_DESTRUCTIVE=0"
]

LINKER_LD = os.path.join(BASE_DIR, "targets", "stm32f1", "linker.ld")
LDFLAGS = CPU + [
    f"-T{LINKER_LD}",
    "-Wl,--gc-sections",
    "--specs=nano.specs", "--specs=nosys.specs",
    f"-Wl,-Map={os.path.join(BUILD_DIR, 'firmware.map')}"
]

C_SRCS = [
    "main.c",
    "protocol/crc16.c",
    "protocol/rtt.c",
    "protocol/telemetry.c",
    "uart/uart_tests.c",
    "uart/uart_validator.c",
    "spi/spi_tests.c",
    "spi/spi_validator.c",
    "gpio/gpio_tests.c",
    "gpio/gpio_validator.c",
    "i2c/i2c_tests.c",
    "i2c/i2c_validator.c",
    "can/can_tests.c",
    "can/can_validator.c",
    "adc/adc_tests.c",
    "adc/adc_validator.c",
    "dac/dac_tests.c",
    "dac/dac_validator.c",
    "pwm/pwm_tests.c",
    "pwm/pwm_validator.c",
    "targets/stm32f1/system_hal.c",
    "targets/stm32f1/uart_hal.c",
    "targets/stm32f1/spi_hal.c",
    "targets/stm32f1/i2c_hal.c",
    "targets/stm32f1/gpio_hal.c",
    "targets/stm32f1/can_hal.c",
    "targets/stm32f1/adc_hal.c",
    "targets/stm32f1/dac_hal.c",
    "targets/stm32f1/pwm_hal.c"
]

ASM_SRCS = [
    "targets/stm32f1/startup.s"
]

def compile_all():
    print(f"=== Compiling Validation Firmware for STM32F103xE ===")
    print(f"Compiler: {CC}")
    
    obj_files = []
    
    # 1. Compile C files
    for rel_path in C_SRCS:
        src = os.path.join(BASE_DIR, rel_path.replace("/", os.sep))
        obj_name = os.path.splitext(os.path.basename(rel_path))[0] + ".o"
        obj = os.path.join(BUILD_DIR, obj_name)
        obj_files.append(obj)
        
        print(f"  [CC] {rel_path} -> {obj_name}")
        cmd = [CC] + CFLAGS + ["-c", src, "-o", obj]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[FAIL] Error compiling {src}:\n{res.stderr}")
            sys.exit(1)
            
    # 2. Assemble .s files
    for rel_path in ASM_SRCS:
        src = os.path.join(BASE_DIR, rel_path.replace("/", os.sep))
        obj_name = os.path.splitext(os.path.basename(rel_path))[0] + ".o"
        obj = os.path.join(BUILD_DIR, obj_name)
        obj_files.append(obj)
        
        print(f"  [AS] {rel_path} -> {obj_name}")
        cmd = [CC] + CPU + ["-x", "assembler-with-cpp", "-c", src, "-o", obj]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[FAIL] Error assembling {src}:\n{res.stderr}")
            sys.exit(1)
            
    # 3. Link ELF
    elf_path = os.path.join(BUILD_DIR, "firmware.elf")
    print(f"  [LD] Linking -> {elf_path}")
    cmd = [CC] + LDFLAGS + ["-o", elf_path] + obj_files
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[FAIL] Linking error:\n{res.stderr}")
        sys.exit(1)
        
    # 4. Generate HEX and BIN
    hex_path = os.path.join(BUILD_DIR, "firmware.hex")
    bin_path = os.path.join(BUILD_DIR, "firmware.bin")
    
    print(f"  [OBJCOPY] -> firmware.hex")
    subprocess.run([OBJCOPY, "-O", "ihex", elf_path, hex_path], check=True)
    
    print(f"  [OBJCOPY] -> firmware.bin")
    subprocess.run([OBJCOPY, "-O", "binary", elf_path, bin_path], check=True)
    
    # 5. Size report
    print("\n--- Firmware Memory Footprint ---")
    subprocess.run([SIZE, elf_path])
    
    hex_size = os.path.getsize(hex_path)
    bin_size = os.path.getsize(bin_path)
    print(f"\n[SUCCESS] Build Complete!")
    print(f"  HEX output: {hex_path} ({hex_size / 1024:.2f} KB)")
    print(f"  BIN output: {bin_path} ({bin_size / 1024:.2f} KB)")
    return hex_path

if __name__ == "__main__":
    hex_file = compile_all()
    
    if any(a.lower() == "flash" for a in sys.argv[1:]):
        print("\n=== Flashing Firmware to Target via pyocd ===")
        cmd = ["pyocd", "flash", "--target", "stm32f103xe", hex_file]
        subprocess.run(cmd)
