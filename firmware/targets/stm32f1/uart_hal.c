/**
 * uart_hal.c — STM32F103xE UART HAL implementation
 *
 * TEST UART: USART2 (APB1 = 32MHz after PLL)
 *   PA2 = TX2  (loopback → PA3)
 *   PA3 = RX2  (loopback ← PA2)
 *
 * In hardware: physically connect PA2 to PA3 with a jumper wire.
 * All 34 UART tests run through USART2.
 */
#include "../../hal/hal_system.h"
#include "../../hal/hal_uart.h"
#include "board_config.h"

#ifndef USART3_BASE
#define USART3_BASE 0x40004800UL
#endif
#ifndef RCC_APB2ENR_USART1EN
#define RCC_APB2ENR_USART1EN (1U << 14)
#endif
#ifndef RCC_APB1ENR_USART3EN
#define RCC_APB1ENR_USART3EN (1U << 18)
#endif

static uint8_t _uart_inst = 2U; /* 1=USART1, 2=USART2 (default), 3=USART3 */

static uint32_t _uart_base(void) {
  if (_uart_inst == 1U)
    return USART1_BASE;
  if (_uart_inst == 3U)
    return USART3_BASE;
  return USART2_BASE;
}

#undef USART2_SR
#undef USART2_DR
#undef USART2_BRR
#undef USART2_CR1
#undef USART2_CR2
#undef USART2_CR3
#define USART2_SR (*(volatile uint32_t *)(_uart_base() + USART_SR_OFF))
#define USART2_DR (*(volatile uint32_t *)(_uart_base() + USART_DR_OFF))
#define USART2_BRR (*(volatile uint32_t *)(_uart_base() + USART_BRR_OFF))
#define USART2_CR1 (*(volatile uint32_t *)(_uart_base() + USART_CR1_OFF))
#define USART2_CR2 (*(volatile uint32_t *)(_uart_base() + USART_CR2_OFF))
#define USART2_CR3 (*(volatile uint32_t *)(_uart_base() + USART_CR3_OFF))

static uint32_t calc_brr(uint32_t baud) {
  uint32_t pclk =
      (_uart_inst == 1U) ? hal_get_apb2_clock_hz() : hal_get_apb1_clock_hz();
  return baud ? (pclk / baud) : 1U;
}

static void _uart_release_pins(uint8_t inst) {
  if (inst == 1U) {
    /* Release PA9/PA10 to Hi-Z input floating */
    GPIOA_CRH = (GPIOA_CRH & ~((0xFU << 4) | (0xFU << 8))) |
                ((GPIO_IN_FLOAT << 4) | (GPIO_IN_FLOAT << 8));
  } else if (inst == 3U) {
    /* Release PB10/PB11 to Hi-Z input floating */
    GPIOB_CRH = (GPIOB_CRH & ~((0xFU << 8) | (0xFU << 12))) |
                ((GPIO_IN_FLOAT << 8) | (GPIO_IN_FLOAT << 12));
  } else {
    /* Release PA2/PA3 to Hi-Z input floating */
    GPIOA_CRL = (GPIOA_CRL & ~((0xFU << 8) | (0xFU << 12))) |
                ((GPIO_IN_FLOAT << 8) | (GPIO_IN_FLOAT << 12));
  }
}

static void uart_gpio_init(void) {
  RCC_APB2ENR |= RCC_APB2ENR_AFIOEN;
  if (_uart_inst == 1U) {
    RCC_APB2ENR |= RCC_APB2ENR_IOPAEN | RCC_APB2ENR_USART1EN;
    GPIOA_CRH = (GPIOA_CRH & ~((0xFU << 4) | (0xFU << 8))) |
                ((GPIO_AF_PP_50MHZ << 4) | (GPIO_IN_FLOAT << 8));
  } else if (_uart_inst == 3U) {
    RCC_APB2ENR |= RCC_APB2ENR_IOPBEN;
    RCC_APB1ENR |= RCC_APB1ENR_USART3EN;
    GPIOB_CRH = (GPIOB_CRH & ~((0xFU << 8) | (0xFU << 12))) |
                ((GPIO_AF_PP_50MHZ << 8) | (GPIO_IN_FLOAT << 12));
  } else {
    RCC_APB2ENR |= RCC_APB2ENR_IOPAEN;
    RCC_APB1ENR |= RCC_APB1ENR_USART2EN;
    GPIOA_CRL = (GPIOA_CRL & ~((0xFU << 8) | (0xFU << 12))) |
                ((GPIO_AF_PP_50MHZ << 8) | (GPIO_IN_FLOAT << 12));
  }
}

bool hal_uart_select_instance(uint8_t instance_id) {
  if (instance_id < 1U || instance_id > 3U) {
    return false;
  }
  if (_uart_inst != instance_id) {
    hal_uart_deinit();
    _uart_inst = instance_id;
  }
  return true;
}

uint8_t hal_uart_get_instance(void) { return _uart_inst; }

/* ══ HAL API implementation ══════════════════════════════════ */

bool hal_uart_init(uint32_t baud, uint8_t data_bits, uint8_t parity,
                   uint8_t stop_bits) {
  uart_gpio_init();

  /* Disable active USART before reconfiguring */
  USART2_CR1 = 0;
  USART2_CR2 = 0;
  USART2_CR3 = 0;

  /* BRR */
  USART2_BRR = calc_brr(baud);

  /* CR1: word length, parity, TX+RX enable */
  uint32_t cr1 = USART_CR1_TE | USART_CR1_RE;
  if (data_bits == 9 || (data_bits == 8 && parity != UART_PARITY_NONE)) {
    cr1 |= USART_CR1_M; /* 9-bit frame (8 data + parity) */
  }
  if (parity == UART_PARITY_EVEN) {
    cr1 |= USART_CR1_PCE;
  } else if (parity == UART_PARITY_ODD) {
    cr1 |= USART_CR1_PCE | USART_CR1_PS;
  }
  cr1 |= USART_CR1_UE;
  USART2_CR1 = cr1;

  /* CR2: stop bits */
  uint32_t cr2 = 0;
  if (stop_bits == 2)
    cr2 |= USART_CR2_STOP_2;
  USART2_CR2 = cr2;

  return true;
}

void hal_uart_deinit(void) {
  USART2_CR1 = 0;
  USART2_CR2 = 0;
  USART2_CR3 = 0;
  _uart_release_pins(_uart_inst);
}

uint32_t hal_uart_get_caps(void) {
  return UART_CAP_HARDWARE_PARITY | UART_CAP_9BIT_DATA | UART_CAP_2_STOP_BITS |
         UART_CAP_BREAK_DETECT;
  /* Note: No DMA or hardware flow control in basic config */
}

/* ── TX ───────────────────────────────────────────────────── */
bool hal_uart_tx_byte(uint8_t b, uint32_t timeout_us)
{
    uint32_t timeout = timeout_us ? (timeout_us * 10U) : 100000U;
    while (!(USART2_SR & USART_SR_TXE) && --timeout) {
        __asm__ volatile("nop");
    }
    if (timeout == 0) return false;
    USART2_DR = b;
    return true;
}

bool hal_uart_tx_buf(const uint8_t *buf, size_t len, uint32_t timeout_us)
{
    for (size_t i = 0; i < len; i++) {
        if (!hal_uart_tx_byte(buf[i], timeout_us)) return false;
    }
    /* Wait for TC (transmission complete) */
    uint32_t timeout = timeout_us ? (timeout_us * 10U) : 100000U;
    while (!(USART2_SR & USART_SR_TC) && --timeout) {
        __asm__ volatile("nop");
    }
    return (timeout > 0);
}

/* ── RX ───────────────────────────────────────────────────── */
bool hal_uart_rx_byte(uint8_t *out, uint32_t timeout_us) {
  uint32_t t_start = hal_tick_us();
  while (!(USART2_SR & USART_SR_RXNE)) {
    if ((hal_tick_us() - t_start) >= timeout_us)
      return false;
  }
  *out = (uint8_t)(USART2_DR & 0xFFU);
  return true;
}

size_t hal_uart_rx_buf(uint8_t *out, size_t len, uint32_t timeout_us) {
  size_t count = 0;
  for (size_t i = 0; i < len; i++) {
    if (!hal_uart_rx_byte(&out[i], timeout_us))
      break;
    count++;
  }
  return count;
}

/* ── Status ───────────────────────────────────────────────── */
uint32_t hal_uart_get_status(void) { return USART2_SR; }

void hal_uart_clear_errors(void) {
  /* Read SR then DR to clear ORE/FE/NE/PE */
  volatile uint32_t tmp = USART2_SR;
  tmp = USART2_DR;
  (void)tmp;
}

/* ── Error injection ──────────────────────────────────────── */
void hal_uart_inject_framing_error(void) {
  /* Send BREAK: hold TX low for > 1 frame period → FE on remote RX
   * On loopback: our own RX will see framing error */
  USART2_CR1 |= USART_CR1_SBK; /* sets SBK, HW clears it after break sent */
}

void hal_uart_inject_parity_error(void) {
  /* Temporarily flip parity sense, send one byte, then restore */
  uint32_t cr1_save = USART2_CR1;
  /* If current parity is EVEN, switch to ODD for one byte */
  if (USART2_CR1 & USART_CR1_PCE) {
    USART2_CR1 ^= USART_CR1_PS; /* flip parity sense */
    hal_uart_tx_byte(0xAA, 1000U);
    USART2_CR1 = cr1_save; /* restore */
  }
}

void hal_uart_send_break(void) {
  USART2_CR1 |= USART_CR1_SBK;
  /* SBK auto-clears after break transmission */
}

/* ── Runtime reconfiguration ─────────────────────────────── */
bool hal_uart_set_baud(uint32_t baud) {
  /* Disable, change BRR, re-enable */
  USART2_CR1 &= ~USART_CR1_UE;
  USART2_BRR = calc_brr(baud);
  USART2_CR1 |= USART_CR1_UE;
  return true;
}

bool hal_uart_set_data_bits(uint8_t bits) {
  USART2_CR1 &= ~(USART_CR1_UE | USART_CR1_M);
  if (bits == 9)
    USART2_CR1 |= USART_CR1_M;
  USART2_CR1 |= USART_CR1_UE;
  return (bits == 7 || bits == 8 || bits == 9);
}

bool hal_uart_set_parity(uint8_t parity) {
  USART2_CR1 &= ~(USART_CR1_UE | USART_CR1_PCE | USART_CR1_PS);
  if (parity == UART_PARITY_EVEN)
    USART2_CR1 |= USART_CR1_PCE;
  if (parity == UART_PARITY_ODD)
    USART2_CR1 |= USART_CR1_PCE | USART_CR1_PS;
  USART2_CR1 |= USART_CR1_UE;
  return true;
}

bool hal_uart_set_stop_bits(uint8_t stop) {
  USART2_CR1 &= ~USART_CR1_UE;
  USART2_CR2 &= ~USART_CR2_STOP_MASK;
  if (stop == 2)
    USART2_CR2 |= USART_CR2_STOP_2;
  USART2_CR1 |= USART_CR1_UE;
  return (stop == 1 || stop == 2);
}

/* ── Register snapshot for FINAL_HEALTH test ─────────────── */
void hal_uart_reg_snapshot(uart_reg_snapshot_t *out) {
  out->sr = USART2_SR;
  out->brr = USART2_BRR;
  out->cr1 = USART2_CR1;
  out->cr2 = USART2_CR2;
  out->cr3 = USART2_CR3;
}

void hal_uart_reset_values(uart_reg_snapshot_t *expected) {
  /* STM32F103 USART2 reset values from Reference Manual */
  expected->sr = 0x000000C0U; /* TXE=1, TC=1 */
  expected->brr = 0x00000000U;
  expected->cr1 = 0x00000000U;
  expected->cr2 = 0x00000000U;
  expected->cr3 = 0x00000000U;
}
