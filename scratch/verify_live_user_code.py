import urllib.request
import json

user_code = """#include <stdint.h>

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

data = json.dumps({
    'code': user_code,
    'filename': 'main.c',
    'target_mcu': 'STM32F103xE',
    'optimization': '-O2'
}).encode('utf-8')

req = urllib.request.Request('http://127.0.0.1:8012/api/ide/compile', data=data, headers={'Content-Type': 'application/json'})
with urllib.request.urlopen(req) as resp:
    res = json.loads(resp.read().decode())
    print('COMPILE SUCCESS:', res.get('success'))
    print('COMPILER:', res.get('compiler'))
    print('HEX PATH:', res.get('hex_path'))

# Test dump
dump_req = urllib.request.Request('http://127.0.0.1:8012/api/ide/dump', data=json.dumps({'hex_path': res.get('hex_path'), 'target_mcu': 'STM32F103xE'}).encode('utf-8'), headers={'Content-Type': 'application/json'})
with urllib.request.urlopen(dump_req) as resp:
    d_res = json.loads(resp.read().decode())
    print('DUMP SUCCESS:', d_res.get('success'))
    print('DUMP MESSAGE:', d_res.get('message'))
    for log in d_res.get('logs', []):
        print('  ', log)

