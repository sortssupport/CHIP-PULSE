import httpx
import json

c = httpx.Client(trust_env=False, timeout=180.0)

broken = """#include <stdint.h>
#include <stdbool.h>

void delay(volatile uint32_t count) {
    while (count--) {
        __asm__("nop");
    }
}

int main(void) {
    RCC_APB2ENR |= (1 << 4);
    GPIOC_CRH &= ~(0x0F << 20);
    GPIOC_CRH |=  (0x02 << 20);
    while (1) {
        GPIOC_ODR ^= (1 << 13);
        delay(800000);
    }
    return 0;
}
"""

r1 = c.post("http://127.0.0.1:8012/api/ide/compile", json={"code": broken, "language": "c", "target_mcu": "STM32F103xE"}).json()
r2 = c.post("http://127.0.0.1:8012/api/ide/analyze-and-fix", json={"code": broken, "language": "c", "target_mcu": "STM32F103xE", "error_log": json.dumps(r1), "active_file": "main.c"}).json()
print("=== ANALYZE SOURCE:", r2.get("source"))
print("=== FIXED CODE ===")
print(r2.get("fixed_code"))
r2_comp = c.post("http://127.0.0.1:8012/api/ide/compile", json={"code": r2.get("fixed_code", ""), "language": "c", "target_mcu": "STM32F103xE"}).json()
print("=== COMPILE FIXED CODE success=", r2_comp.get("success"), "errors=", r2_comp.get("errors"))

working = """#include <stdint.h>
#include <stdbool.h>

#define RCC_APB2ENR    (*(volatile uint32_t *)(0x40021018))
#define GPIOC_CRH      (*(volatile uint32_t *)(0x40011004))
#define GPIOC_ODR      (*(volatile uint32_t *)(0x4001100C))

void delay(volatile uint32_t count) {
    while (count--) {
        __asm__("nop");
    }
}

int main(void) {
    RCC_APB2ENR |= (1 << 4);
    GPIOC_CRH &= ~(0x0F << 20);
    GPIOC_CRH |=  (0x02 << 20);
    while (1) {
        GPIOC_ODR ^= (1 << 13);
        delay(800000);
    }
    return 0;
}
"""
r3 = c.post("http://127.0.0.1:8012/api/ide/optimize", json={"code": working, "language": "c", "target_mcu": "STM32F103xE", "goal": "speed", "active_file": "main.c"}).json()
print("\n=== OPTIMIZE SOURCE:", r3.get("source"))
print("=== OPTIMIZED CODE ===")
print(r3.get("optimized_code"))
r3_comp = c.post("http://127.0.0.1:8012/api/ide/compile", json={"code": r3.get("optimized_code", ""), "language": "c", "target_mcu": "STM32F103xE"}).json()
print("=== COMPILE OPTIMIZED CODE success=", r3_comp.get("success"), "errors=", r3_comp.get("errors"))
