/**
 * i2c_hal.c — STM32F103xE I2C1 HAL implementation
 *
 * TEST I2C: I2C1
 *   PB6 = SCL1  (requires 4.7kΩ pull-up to 3.3V)
 *   PB7 = SDA1  (requires 4.7kΩ pull-up to 3.3V)
 *
 * Supports 100 kHz (Standard) and 400 kHz (Fast) modes.
 * All validation tests run through I2C1.
 */
#include "../../hal/hal_i2c.h"
#include "../../hal/hal_system.h"
#include "board_config.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* I2C1 / I2C2 event & error IRQ numbers on STM32F103 */
#define I2C1_EV_IRQn 31
#define I2C1_ER_IRQn 32
#define I2C2_EV_IRQn 33
#define I2C2_ER_IRQn 34

static void NVIC_EnableIRQ(int irqn) {
  volatile uint32_t *nvic_iser = (volatile uint32_t *)0xE000E100UL;
  if (irqn >= 0) {
    nvic_iser[irqn >> 5] = (1U << (uint32_t)(irqn & 0x1F));
  }
}

/* ── Register definitions (dynamic I2C1 / I2C2 base) ──────── */
#define I2C1_HW_BASE 0x40005400UL
#define I2C2_HW_BASE 0x40005800UL
static uint8_t _i2c_inst = 1U; /* 1=I2C1 (PB6/PB7), 2=I2C2 (PB10/PB11) */

static uint32_t _i2c_base(void) {
  return (_i2c_inst == 2U) ? I2C2_HW_BASE : I2C1_HW_BASE;
}

#define I2C1_CR1 (*(volatile uint32_t *)(_i2c_base() + 0x00))
#define I2C1_CR2 (*(volatile uint32_t *)(_i2c_base() + 0x04))
#define I2C1_OAR1 (*(volatile uint32_t *)(_i2c_base() + 0x08))
#define I2C1_OAR2 (*(volatile uint32_t *)(_i2c_base() + 0x0C))
#define I2C1_DR (*(volatile uint32_t *)(_i2c_base() + 0x10))
#define I2C1_SR1 (*(volatile uint32_t *)(_i2c_base() + 0x14))
#define I2C1_SR2 (*(volatile uint32_t *)(_i2c_base() + 0x18))
#define I2C1_CCR (*(volatile uint32_t *)(_i2c_base() + 0x1C))
#define I2C1_TRISE (*(volatile uint32_t *)(_i2c_base() + 0x20))

/* CR1 bits */
#define I2C_CR1_PE (1U << 0)      /* Peripheral enable */
#define I2C_CR1_START (1U << 8)   /* Start generation */
#define I2C_CR1_STOP (1U << 9)    /* Stop generation */
#define I2C_CR1_ACK (1U << 10)    /* ACK enable */
#define I2C_CR1_SWRST (1U << 15)  /* Software reset */
#define I2C_CR1_ITEVTEN (1U << 9) /* Event interrupt enable */
#define I2C_CR1_ITERREN (1U << 8) /* Error interrupt enable */
#define I2C_CR1_DMAEN (1U << 11)  /* DMA requests enable */

/* SR1 bits */
#define I2C_SR1_SB (1U << 0)   /* Start bit */
#define I2C_SR1_ADDR (1U << 1) /* Address sent/matched */
#define I2C_SR1_BTF (1U << 2)  /* Byte transfer finished */
#define I2C_SR1_RXNE (1U << 6) /* RX buffer not empty */
#define I2C_SR1_TXE (1U << 7)  /* TX buffer empty */
#define I2C_SR1_BERR (1U << 8) /* Bus error */
#define I2C_SR1_ARLO (1U << 9) /* Arbitration lost */
#define I2C_SR1_AF (1U << 10)  /* ACK failure */
#define I2C_SR1_OVR (1U << 11) /* Overrun */

/* CCR bits */
#define I2C_CCR_FS (1U << 15)   /* Fast mode select */
#define I2C_CCR_DUTY (1U << 14) /* Fast mode duty cycle */

/* RCC */
#define RCC_APB1ENR_I2C1EN (1U << 21)
#define RCC_APB1ENR_I2C2EN (1U << 22)
#define RCC_APB2ENR_IOPBEN (1U << 3)

/* GPIO PB6/PB7 or PB10/PB11 — open-drain AF */
#define GPIO_AF_OD_50MHZ 0xFU /* CRL/CRH mode+cnf for AF open-drain 50MHz */

#define TIMEOUT_US 10000U

static uint32_t _apb1_clk_hz = 36000000UL;

static void _i2c_release_pins(uint8_t inst) {
  if (inst == 2U) {
    GPIOB_CRH = (GPIOB_CRH & ~((0xFU << 8) | (0xFU << 12))) |
                ((GPIO_IN_FLOAT << 8) | (GPIO_IN_FLOAT << 12));
  } else {
    GPIOB_CRL = (GPIOB_CRL & ~((0xFU << 24) | (0xFU << 28))) |
                ((GPIO_IN_FLOAT << 24) | (GPIO_IN_FLOAT << 28));
  }
}

/* ── GPIO init ──────────────────────────────────────────────── */
static void i2c_gpio_init(void) {
  RCC_APB2ENR |= RCC_APB2ENR_AFIOEN | RCC_APB2ENR_IOPBEN;
  if (_i2c_inst == 2U) {
    RCC_APB1ENR |= RCC_APB1ENR_I2C2EN;
    /* PB10 = SCL2, PB11 = SDA2: AF open-drain 50MHz */
    GPIOB_CRH &= ~((0xFU << 8) | (0xFU << 12));
    GPIOB_CRH |= ((GPIO_AF_OD_50MHZ << 8) | (GPIO_AF_OD_50MHZ << 12));
  } else {
    RCC_APB1ENR |= RCC_APB1ENR_I2C1EN;
    /* PB6 = SCL1, PB7 = SDA1: AF open-drain 50MHz */
    GPIOB_CRL &= ~((0xFU << 24) | (0xFU << 28));
    GPIOB_CRL |= ((GPIO_AF_OD_50MHZ << 24) | (GPIO_AF_OD_50MHZ << 28));
  }
}

bool hal_i2c_select_instance(uint8_t instance_id) {
  if (instance_id < 1U || instance_id > 2U) {
    return false;
  }
  if (_i2c_inst != instance_id) {
    hal_i2c_deinit();
    _i2c_inst = instance_id;
  }
  return true;
}

uint8_t hal_i2c_get_instance(void) { return _i2c_inst; }

/* ── Busy wait helper ───────────────────────────────────────── */
static bool _wait_flag(volatile uint32_t *reg, uint32_t flag,
                       uint32_t timeout_us) {
  uint32_t t = hal_tick_us();
  while (!(*reg & flag)) {
    if ((hal_tick_us() - t) >= timeout_us)
      return false;
  }
  return true;
}

static bool _wait_flag_clear(volatile uint32_t *reg, uint32_t flag,
                             uint32_t timeout_us) {
  uint32_t t = hal_tick_us();
  while (*reg & flag) {
    if ((hal_tick_us() - t) >= timeout_us)
      return false;
  }
  return true;
}

/* ══ HAL API implementation ════════════════════════════════════ */

bool hal_i2c_init(uint32_t speed_hz) {
  i2c_gpio_init();

  /* Software reset then re-enable */
  I2C1_CR1 = I2C_CR1_SWRST;
  I2C1_CR1 = 0;

  /* CR2: APB1 clock frequency in MHz */
  uint32_t freq_mhz = _apb1_clk_hz / 1000000UL;
  I2C1_CR2 = freq_mhz & 0x3FU;

  if (speed_hz <= 100000UL) {
    /* Standard mode: CCR = Fclk / (2 * Fscl) */
    uint32_t ccr = _apb1_clk_hz / (2UL * speed_hz);
    I2C1_CCR = (ccr < 4) ? 4 : ccr;
    I2C1_TRISE = freq_mhz + 1U; /* Trise = 1000ns / Tclk + 1 */
  } else {
    /* Fast mode 400 kHz, duty=2:1 */
    uint32_t ccr = _apb1_clk_hz / (3UL * speed_hz);
    I2C1_CCR = I2C_CCR_FS | ((ccr < 1) ? 1 : ccr);
    I2C1_TRISE = (uint32_t)((300UL * freq_mhz) / 1000UL) + 1U; /* 300ns */
  }

  I2C1_CR1 = I2C_CR1_PE | I2C_CR1_ACK;
  return true;
}

void hal_i2c_deinit(void) {
  I2C1_CR1 = 0;
  I2C1_CR2 = 0;
  _i2c_release_pins(_i2c_inst);
}

/* ── Bus error recovery ─────────────────────────────────────── */
bool hal_i2c_recover_bus(void) {
  I2C1_CR1 |= I2C_CR1_SWRST;
  hal_delay_us(10);
  I2C1_CR1 = 0;
  return hal_i2c_init(100000UL);
}

uint32_t hal_i2c_get_status(void) {
  return (I2C1_SR1 | ((uint32_t)I2C1_SR2 << 16));
}

bool hal_i2c_probe(uint8_t slave_addr) {
  uint32_t t;

  I2C1_SR1 &= ~I2C_SR1_AF;
  I2C1_CR1 |= I2C_CR1_START;
  if (!_wait_flag(&I2C1_SR1, I2C_SR1_SB, TIMEOUT_US)) {
    I2C1_CR1 |= I2C_CR1_STOP;
    return false;
  }

  I2C1_DR = (uint8_t)((slave_addr << 1) & 0xFE);
  t = hal_tick_us();
  while ((hal_tick_us() - t) < 2000U) {
    if (I2C1_SR1 & I2C_SR1_ADDR) {
      (void)I2C1_SR1;
      (void)I2C1_SR2;
      I2C1_CR1 |= I2C_CR1_STOP;
      return true;
    }
    if (I2C1_SR1 & I2C_SR1_AF) {
      I2C1_SR1 &= ~I2C_SR1_AF;
      I2C1_CR1 |= I2C_CR1_STOP;
      return false;
    }
  }
  I2C1_CR1 |= I2C_CR1_STOP;
  return false;
}

/* ── Master write ───────────────────────────────────────────── */
bool hal_i2c_master_write(uint8_t slave_addr, const uint8_t *buf, size_t len) {
  /* Generate START */
  I2C1_CR1 |= I2C_CR1_START;
  if (!_wait_flag(&I2C1_SR1, I2C_SR1_SB, TIMEOUT_US))
    return false;

  /* Send 7-bit address + WRITE bit */
  I2C1_DR = (uint8_t)((slave_addr << 1) & 0xFE);
  if (!_wait_flag(&I2C1_SR1, I2C_SR1_ADDR, TIMEOUT_US)) {
    I2C1_CR1 |= I2C_CR1_STOP;
    return false;
  }
  /* Clear ADDR by reading SR1 then SR2 */
  (void)I2C1_SR1;
  (void)I2C1_SR2;

  /* Send data bytes */
  for (size_t i = 0; i < len; i++) {
    if (!_wait_flag(&I2C1_SR1, I2C_SR1_TXE, TIMEOUT_US)) {
      I2C1_CR1 |= I2C_CR1_STOP;
      return false;
    }
    I2C1_DR = buf[i];
    /* Check for ACK failure */
    if (I2C1_SR1 & I2C_SR1_AF) {
      I2C1_SR1 &= ~I2C_SR1_AF;
      I2C1_CR1 |= I2C_CR1_STOP;
      return false;
    }
  }

  /* Wait BTF then STOP */
  if (!_wait_flag(&I2C1_SR1, I2C_SR1_BTF, TIMEOUT_US))
    return false;
  I2C1_CR1 |= I2C_CR1_STOP;
  return true;
}

/* ── Master read ────────────────────────────────────────────── */
bool hal_i2c_master_read(uint8_t slave_addr, uint8_t *buf, size_t len) {
  if (len == 0)
    return false;

  I2C1_CR1 |= I2C_CR1_ACK | I2C_CR1_START;
  if (!_wait_flag(&I2C1_SR1, I2C_SR1_SB, TIMEOUT_US))
    return false;

  /* Send address + READ bit */
  I2C1_DR = (uint8_t)((slave_addr << 1) | 0x01);
  if (!_wait_flag(&I2C1_SR1, I2C_SR1_ADDR, TIMEOUT_US)) {
    I2C1_CR1 |= I2C_CR1_STOP;
    return false;
  }

  if (len == 1) {
    /* Disable ACK before clearing ADDR for single byte */
    I2C1_CR1 &= ~I2C_CR1_ACK;
    (void)I2C1_SR1;
    (void)I2C1_SR2;
    I2C1_CR1 |= I2C_CR1_STOP;
    if (!_wait_flag(&I2C1_SR1, I2C_SR1_RXNE, TIMEOUT_US))
      return false;
    buf[0] = (uint8_t)I2C1_DR;
  } else {
    (void)I2C1_SR1;
    (void)I2C1_SR2;
    for (size_t i = 0; i < len; i++) {
      if (i == len - 1) {
        I2C1_CR1 &= ~I2C_CR1_ACK; /* NACK last byte */
        I2C1_CR1 |= I2C_CR1_STOP;
      }
      if (!_wait_flag(&I2C1_SR1, I2C_SR1_RXNE, TIMEOUT_US))
        return false;
      buf[i] = (uint8_t)I2C1_DR;
    }
  }
  return true;
}

/* ── Interrupt-driven transfer ──────────────────────────────── */
void hal_i2c_enable_interrupts(void) {
  /* ITEVTEN: event interrupt, ITERREN: error interrupt */
  I2C1_CR2 |= I2C_CR1_ITEVTEN | I2C_CR1_ITERREN;
  if (_i2c_inst == 2U) {
    NVIC_EnableIRQ(I2C2_EV_IRQn);
    NVIC_EnableIRQ(I2C2_ER_IRQn);
  } else {
    NVIC_EnableIRQ(I2C1_EV_IRQn);
    NVIC_EnableIRQ(I2C1_ER_IRQn);
  }
}

void hal_i2c_disable_interrupts(void) {
  I2C1_CR2 &= ~(I2C_CR1_ITEVTEN | I2C_CR1_ITERREN);
}

/* ── Error injection for robustness testing ─────────────────── */
void hal_i2c_inject_arlo(void) {
  /* Force arbitration-lost by pulling SCL low externally, then release */
  I2C1_SR1 |= I2C_SR1_ARLO; /* Set flag in test mode */
}

void hal_i2c_inject_berr(void) { I2C1_SR1 |= I2C_SR1_BERR; }

void hal_i2c_clear_errors(void) {
  I2C1_SR1 &= ~(I2C_SR1_BERR | I2C_SR1_ARLO | I2C_SR1_AF | I2C_SR1_OVR);
}

/* ── Clock stretching control ───────────────────────────────── */
void hal_i2c_set_clock_stretch(bool enable) {
  if (enable)
    I2C1_CR1 &= ~(1U << 7); /* NOSTRETCH = 0 → stretching ON */
  else
    I2C1_CR1 |= (1U << 7); /* NOSTRETCH = 1 → stretching OFF */
}
