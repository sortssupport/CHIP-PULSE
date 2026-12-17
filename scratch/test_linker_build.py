import subprocess
import tempfile
import os

temp_dir = tempfile.mkdtemp()
c_code = """#include <stdint.h>

#define RCC_APB2ENR  (*(volatile uint32_t *)0x40021018)
#define GPIOC_CRH    (*(volatile uint32_t *)0x40011004)
#define GPIOC_ODR    (*(volatile uint32_t *)0x4001100C)

void delay_1sec(void)
{
    volatile uint32_t i;
    for (i = 0; i < 800000; i++)
    {
        __asm volatile ("nop");
    }
}

int main(void)
{
    RCC_APB2ENR |= (1U << 4);

    GPIOC_CRH &= ~(0xFU << 20);
    GPIOC_CRH |=  (0x2U << 20);

    while (1)
    {
        GPIOC_ODR &= ~(1U << 13);  // LED ON
        delay_1sec();

        GPIOC_ODR |= (1U << 13);   // LED OFF
        delay_1sec();
    }
}
"""

startup_code = """#include <stdint.h>

extern uint32_t _estack;
extern uint32_t _sidata;
extern uint32_t _sdata;
extern uint32_t _edata;
extern uint32_t _sbss;
extern uint32_t _ebss;

extern int main(void);

void Reset_Handler(void) {
    uint32_t *src = &_sidata;
    uint32_t *dst = &_sdata;
    while (dst < &_edata) *dst++ = *src++;
    dst = &_sbss;
    while (dst < &_ebss) *dst++ = 0;
    main();
    while (1);
}

void Default_Handler(void) { while (1); }

__attribute__((section(".isr_vector"), used))
void (* const g_pfnVectors[])(void) = {
    (void (*)(void))((uint32_t)&_estack),
    Reset_Handler,
    Default_Handler,
    Default_Handler,
    Default_Handler,
    Default_Handler,
    Default_Handler,
    0, 0, 0, 0,
    Default_Handler,
    Default_Handler,
    0,
    Default_Handler,
    Default_Handler
};
"""

linker_script = """
MEMORY
{
  FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 512K
  RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 64K
}

_estack = ORIGIN(RAM) + LENGTH(RAM);

SECTIONS
{
  .isr_vector :
  {
    . = ALIGN(4);
    KEEP(*(.isr_vector))
    . = ALIGN(4);
  } >FLASH

  .text :
  {
    . = ALIGN(4);
    *(.text)
    *(.text*)
    *(.rodata)
    *(.rodata*)
    . = ALIGN(4);
    _etext = .;
  } >FLASH

  _sidata = LOADADDR(.data);

  .data :
  {
    . = ALIGN(4);
    _sdata = .;
    *(.data)
    *(.data*)
    . = ALIGN(4);
    _edata = .;
  } >RAM AT> FLASH

  .bss :
  {
    . = ALIGN(4);
    _sbss = .;
    *(.bss)
    *(.bss*)
    *(COMMON)
    . = ALIGN(4);
    _ebss = .;
  } >RAM
}
"""

with open(os.path.join(temp_dir, 'main.c'), 'w') as f: f.write(c_code)
with open(os.path.join(temp_dir, 'startup.c'), 'w') as f: f.write(startup_code)
with open(os.path.join(temp_dir, 'linker.ld'), 'w') as f: f.write(linker_script)

gcc_bin = r'C:\Program Files\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin\arm-none-eabi-gcc.exe'
objcopy_bin = r'C:\Program Files\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin\arm-none-eabi-objcopy.exe'
readelf_bin = r'C:\Program Files\Arm\GNU Toolchain mingw-w64-x86_64-arm-none-eabi\bin\arm-none-eabi-readelf.exe'

# Compile
c1 = subprocess.run([gcc_bin, '-mcpu=cortex-m3', '-mthumb', '-O2', '-c', 'main.c', '-o', 'main.o'], cwd=temp_dir, capture_output=True, text=True)
c2 = subprocess.run([gcc_bin, '-mcpu=cortex-m3', '-mthumb', '-O2', '-c', 'startup.c', '-o', 'startup.o'], cwd=temp_dir, capture_output=True, text=True)
print('compile c1:', c1.returncode, c1.stderr)
print('compile c2:', c2.returncode, c2.stderr)

# Link
link = subprocess.run([gcc_bin, '-mcpu=cortex-m3', '-mthumb', '-nostartfiles', '-T', 'linker.ld', 'main.o', 'startup.o', '-o', 'firmware.elf', '-Wl,--gc-sections'], cwd=temp_dir, capture_output=True, text=True)
print('link:', link.returncode, link.stderr)

# Inspect sections
r = subprocess.run([readelf_bin, '-l', os.path.join(temp_dir, 'firmware.elf')], capture_output=True, text=True)
print('Program headers:\n', r.stdout)

# Make hex and bin
subprocess.run([objcopy_bin, '-O', 'ihex', os.path.join(temp_dir, 'firmware.elf'), os.path.join(temp_dir, 'firmware.hex')])
subprocess.run([objcopy_bin, '-O', 'binary', os.path.join(temp_dir, 'firmware.elf'), os.path.join(temp_dir, 'firmware.bin')])

with open(os.path.join(temp_dir, 'firmware.hex')) as f:
    hex_lines = f.readlines()
print('First 5 HEX lines:\n', ''.join(hex_lines[:5]))

# Now test flashing with PyOCD directly to the connected MCU!
from pyocd.core.helpers import ConnectHelper
from pyocd.flash.file_programmer import FileProgrammer

hex_path = os.path.join(temp_dir, 'firmware.hex')
print(f'Attempting PyOCD flash of {hex_path} onto real hardware...')
session = ConnectHelper.session_with_chosen_probe(blocking=False, return_first=True, options={'target_override': 'stm32f103rc'})
with session:
    print('Connected to target MCU. Board:', session.board)
    programmer = FileProgrammer(session)
    programmer.program(hex_path)
    print('Flashing complete! Resetting target MCU...')
    session.board.target.reset()
    print('MCU RESET COMPLETE!')

