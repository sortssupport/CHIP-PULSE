import sys
import asyncio
sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
import ide_service

service = ide_service.EmbeddedIDEService()
code = """#include <stdint.h>
#define RCC_APB2ENR  (*(volatile uint32_t *)0x40021018)
#define GPIOC_CRH    (*(volatile uint32_t *)0x40011004)
#define GPIOC_ODR    (*(volatile uint32_t *)0x4001100C)

void delay_1sec(void) {
    for (volatile uint32_t i = 0; i < 800000; i++) {
        __asm volatile ("nop");
    }
}

int main(void) {
    RCC_APB2ENR |= (1U << 4);
    GPIOC_CRH &= ~(0xFU << 20);
    GPIOC_CRH |=  (0x2U << 20);
    while (1) {
        GPIOC_ODR &= ~(1U << 13);
        delay_1sec();
        GPIOC_ODR |= (1U << 13);
        delay_1sec();
    }
}
"""

req = ide_service.CompileRequest(
    code=code,
    target_mcu='STM32F103xE',
    optimization='-O2'
)

res = asyncio.run(service.compile_code(req))
print('COMPILE SUCCESS:', res['success'])
print('COMPILER:', res.get('compiler'))
print('HEX PATH:', res.get('hex_path'))
if res.get('hex_path'):
    with open(res['hex_path']) as f:
        print('HEX FIRST 3 LINES:\n', ''.join(f.readlines()[:3]))

