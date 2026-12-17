/**
 * hal_uart.h — Abstract UART HAL
 *
 * Implemented by: targets/stm32f1/uart_hal.c, targets/stm32f4/uart_hal.c etc.
 * Used by: uart/uart_tests.c (all 34 test cases)
 *
 * TWO UART INSTANCES:
 *   TELEMETRY_UART — fixed, always UART1, sends test results to PC
 *   TEST_UART      — the peripheral under validation (loopback TX→RX)
 */
#ifndef HAL_UART_H
#define HAL_UART_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* ── Parity codes ────────────────────────────────────────── */
#define UART_PARITY_NONE  0
#define UART_PARITY_EVEN  1
#define UART_PARITY_ODD   2

/* ── UART instance selectors ─────────────────────────────── */
#define UART_INSTANCE_TEST  0   /* the UART being tested (loopback) */
#define UART_INSTANCE_TEL   1   /* telemetry output - used internally */

/* ── Capability flags returned by hal_uart_get_caps() ───── */
#define UART_CAP_HARDWARE_PARITY  (1U << 0)
#define UART_CAP_9BIT_DATA        (1U << 1)
#define UART_CAP_2_STOP_BITS      (1U << 2)
#define UART_CAP_HARDWARE_FLOW    (1U << 3)
#define UART_CAP_DMA              (1U << 4)
#define UART_CAP_BREAK_DETECT     (1U << 5)
#define UART_CAP_LIN              (1U << 6)

/* ── Raw SR/status bits returned by hal_uart_get_status() ── */
#define UART_SR_TXE   (1U << 7)
#define UART_SR_TC    (1U << 6)
#define UART_SR_RXNE  (1U << 5)
#define UART_SR_ORE   (1U << 3)
#define UART_SR_NE    (1U << 2)
#define UART_SR_FE    (1U << 1)
#define UART_SR_PE    (1U << 0)
#define UART_CR2_STOP_MASK (3U << 12)

/* ── Init / Deinit / Multi-Instance Selection ────────────── */
bool    hal_uart_select_instance(uint8_t instance_id); /* 1=USART1, 2=USART2, 3=USART3 */
uint8_t hal_uart_get_instance(void);
bool    hal_uart_init(uint32_t baud, uint8_t data_bits,
                      uint8_t parity, uint8_t stop_bits);
void    hal_uart_deinit(void);

/* ── Capability query ────────────────────────────────────── */
uint32_t hal_uart_get_caps(void);      /* bitmask of UART_CAP_* */

/* ── TX (single byte + buffer) ───────────────────────────── */
bool hal_uart_tx_byte(uint8_t b, uint32_t timeout_us);
bool hal_uart_tx_buf(const uint8_t *buf, size_t len, uint32_t timeout_us);

/* ── RX (single byte + buffer) ───────────────────────────── */
bool hal_uart_rx_byte(uint8_t *out, uint32_t timeout_us);
size_t hal_uart_rx_buf(uint8_t *out, size_t len, uint32_t timeout_us);

/* ── Status register snapshot ────────────────────────────── */
uint32_t hal_uart_get_status(void);    /* raw SR bits (UART_SR_* flags) */
void     hal_uart_clear_errors(void);  /* clear ORE/FE/PE/NE flags */

/* ── Error injection (for error tests) ──────────────────── */
void hal_uart_inject_framing_error(void);  /* send break or bad stop bit */
void hal_uart_inject_parity_error(void);   /* send byte with wrong parity */
void hal_uart_send_break(void);            /* hold TX low > 1 frame duration */

/* ── Runtime reconfiguration ─────────────────────────────── */
bool hal_uart_set_baud(uint32_t baud);
bool hal_uart_set_data_bits(uint8_t bits);
bool hal_uart_set_parity(uint8_t parity);
bool hal_uart_set_stop_bits(uint8_t stop);

/* ── Register-level health dump (for FINAL_HEALTH test) ──── */
typedef struct {
    uint32_t sr;     /* Status Register */
    uint32_t brr;    /* Baud Rate Register */
    uint32_t cr1;    /* Control 1 */
    uint32_t cr2;    /* Control 2 */
    uint32_t cr3;    /* Control 3 */
} uart_reg_snapshot_t;

void hal_uart_reg_snapshot(uart_reg_snapshot_t *out);

/* ── Expected reset values (for FINAL_HEALTH comparison) ─── */
void hal_uart_reset_values(uart_reg_snapshot_t *expected);

#endif /* HAL_UART_H */
