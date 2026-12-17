/**
 * hal_system.h — Abstract system/clock/timing HAL
 *
 * Each target (stm32f1, stm32f4, esp32 ...) implements these.
 * Test code only calls these — never touches registers directly.
 */
#ifndef HAL_SYSTEM_H
#define HAL_SYSTEM_H

#include <stdint.h>
#include <stdbool.h>

/* ── System initialisation ───────────────────────────────── */
void hal_system_init(void);          /* PLL, flash wait states, SysTick */
uint32_t hal_get_core_clock_hz(void);
uint32_t hal_get_apb1_clock_hz(void);
uint32_t hal_get_apb2_clock_hz(void);

/* ── Timing ──────────────────────────────────────────────── */
void     hal_delay_ms(uint32_t ms);
void     hal_delay_us(uint32_t us);
uint32_t hal_tick_ms(void);          /* milliseconds since boot */
uint32_t hal_tick_us(void);          /* microseconds since boot */

/* ── Telemetry UART low-level (used only by telemetry.c) ─── */
void     hal_telemetry_init(uint32_t baud);
void     hal_telemetry_putc(uint8_t byte);
bool     hal_telemetry_has_rx(void);
uint8_t  hal_telemetry_getc(void);

/* ── MCU identity (returned as string to telemetry_boot()) ── */
const char *hal_get_mcu_name(void);
uint32_t    hal_get_flash_kb(void);
uint32_t    hal_get_ram_kb(void);

/* ── Soft reset ─────────────────────────────────────────── */
void hal_system_reset(void);

#endif /* HAL_SYSTEM_H */
