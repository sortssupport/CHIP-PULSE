/**
 * spi_hal.c — STM32F103xE SPI1 HAL implementation
 *
 * SPI1 (APB2 = 64MHz)
 *   PA4 = NSS (Software Controlled Out PP)
 *   PA5 = SCK (AF PP 50MHz)
 *   PA6 = MISO (Input Floating / Pull-Up)
 *   PA7 = MOSI (AF PP 50MHz)
 */
#include "../../hal/hal_spi.h"
#include "../../hal/hal_system.h"
#include "board_config.h"

#ifndef SPI2_BASE
#define SPI2_BASE 0x40003800UL
#endif
#ifndef RCC_APB1ENR_SPI2EN
#define RCC_APB1ENR_SPI2EN (1U << 14)
#endif

static uint8_t _spi_inst = 1U; /* 1=SPI1 (PA4..7), 2=SPI2 (PB12..15) */

static uint32_t _spi_base(void) {
  return (_spi_inst == 2U) ? SPI2_BASE : SPI1_BASE;
}

#undef SPI1_CR1
#undef SPI1_CR2
#undef SPI1_SR
#undef SPI1_DR
#undef SPI1_CRCPR
#undef SPI1_RXCRCR
#undef SPI1_TXCRCR
#define SPI1_CR1 (*(volatile uint32_t *)(_spi_base() + 0x00))
#define SPI1_CR2 (*(volatile uint32_t *)(_spi_base() + 0x04))
#define SPI1_SR (*(volatile uint32_t *)(_spi_base() + 0x08))
#define SPI1_DR (*(volatile uint32_t *)(_spi_base() + 0x0C))
#define SPI1_CRCPR (*(volatile uint32_t *)(_spi_base() + 0x10))
#define SPI1_RXCRCR (*(volatile uint32_t *)(_spi_base() + 0x14))
#define SPI1_TXCRCR (*(volatile uint32_t *)(_spi_base() + 0x18))

static void _spi_release_pins(uint8_t inst) {
  if (inst == 2U) {
    GPIOB_CRH = (GPIOB_CRH & 0x0000FFFFUL) |
                ((GPIO_IN_FLOAT << 16) | (GPIO_IN_FLOAT << 20) |
                 (GPIO_IN_FLOAT << 24) | (GPIO_IN_FLOAT << 28));
  } else {
    GPIOA_CRL = (GPIOA_CRL & 0x0000FFFFUL) |
                ((GPIO_IN_FLOAT << 16) | (GPIO_IN_FLOAT << 20) |
                 (GPIO_IN_FLOAT << 24) | (GPIO_IN_FLOAT << 28));
  }
}

static void spi_gpio_init(void) {
  RCC_APB2ENR |= RCC_APB2ENR_AFIOEN;
  if (_spi_inst == 2U) {
    RCC_APB2ENR |= RCC_APB2ENR_IOPBEN;
    RCC_APB1ENR |= RCC_APB1ENR_SPI2EN;
    /* PB12=NSS, PB13=SCK, PB14=MISO, PB15=MOSI */
    GPIOB_CRH = (GPIOB_CRH & 0x0000FFFFUL) |
                ((GPIO_OUT_PP_50MHZ << 16) | (GPIO_AF_PP_50MHZ << 20) |
                 (GPIO_IN_FLOAT << 24) | (GPIO_AF_PP_50MHZ << 28));
    GPIOB_ODR |= (1U << 12);
  } else {
    RCC_APB2ENR |= RCC_APB2ENR_IOPAEN | RCC_APB2ENR_SPI1EN;
    GPIOA_CRL = (GPIOA_CRL & 0x0000FFFFUL) |
                ((GPIO_OUT_PP_50MHZ << 16) | (GPIO_AF_PP_50MHZ << 20) |
                 (GPIO_IN_FLOAT << 24) | (GPIO_AF_PP_50MHZ << 28));
    GPIOA_ODR |= (1U << 4);
  }
}

bool hal_spi_select_instance(uint8_t instance_id) {
  if (instance_id < 1U || instance_id > 2U) {
    return false;
  }
  if (_spi_inst != instance_id) {
    hal_spi_deinit();
    _spi_inst = instance_id;
  }
  return true;
}

uint8_t hal_spi_get_instance(void) { return _spi_inst; }

bool hal_spi_init(uint8_t mode, uint8_t prescaler, uint8_t data_size,
                  uint8_t bit_order) {
  spi_gpio_init();

  /* Disable SPI1 */
  SPI1_CR1 = 0;
  SPI1_CR2 = 0;

  uint32_t cr1 =
      SPI_CR1_MSTR | SPI_CR1_SSM | SPI_CR1_SSI; /* Master, Software NSS */

  /* Mode (CPOL / CPHA) */
  if (mode == SPI_MODE_1) {
    cr1 |= SPI_CR1_CPHA;
  } else if (mode == SPI_MODE_2) {
    cr1 |= SPI_CR1_CPOL;
  } else if (mode == SPI_MODE_3) {
    cr1 |= (SPI_CR1_CPOL | SPI_CR1_CPHA);
  }

  /* Prescaler: bits [5:3] */
  cr1 |= ((prescaler & 0x07U) << 3);

  /* Data size */
  if (data_size == SPI_DATA_16BIT) {
    cr1 |= SPI_CR1_DFF;
  }

  /* Bit order */
  if (bit_order == SPI_LSB_FIRST) {
    cr1 |= SPI_CR1_LSBFIRST;
  }

  /* Enable SPI1 */
  cr1 |= SPI_CR1_SPE;
  SPI1_CR1 = cr1;

    /* Clear residual OVR / RXNE by reading DR and SR */
    volatile uint32_t dummy = SPI1_DR;
    dummy = SPI1_SR;
    (void)dummy;

  return true;
}

void hal_spi_deinit(void) {
  SPI1_CR1 = 0;
  SPI1_CR2 = 0;
  _spi_release_pins(_spi_inst);
}

void hal_spi_cs_low(void) {
  if (_spi_inst == 2U)
    GPIOB_ODR &= ~(1U << 12);
  else
    GPIOA_ODR &= ~(1U << 4);
}

void hal_spi_cs_high(void) {
  if (_spi_inst == 2U)
    GPIOB_ODR |= (1U << 12);
  else
    GPIOA_ODR |= (1U << 4);
}

uint8_t hal_spi_transfer_byte(uint8_t tx_byte, uint32_t timeout_us)
{
    (void)timeout_us;
    uint32_t timeout = 100000U;

    /* Wait for TXE */
    while (!(SPI1_SR & SPI_SR_TXE) && --timeout);
    if (!timeout) return 0xFFU;

  SPI1_DR = tx_byte;

    /* Wait for RXNE */
    timeout = 100000U;
    while (!(SPI1_SR & SPI_SR_RXNE) && --timeout);
    if (!timeout) return 0xFFU;

  return (uint8_t)(SPI1_DR & 0xFFU);
}

bool hal_spi_transfer_buf(const uint8_t *tx_buf, uint8_t *rx_buf, size_t len,
                          uint32_t timeout_us) {
  hal_spi_cs_low();
  for (size_t i = 0; i < len; i++) {
    uint8_t tx = tx_buf ? tx_buf[i] : 0xFFU;
    uint8_t rx = hal_spi_transfer_byte(tx, timeout_us);
    if (rx_buf)
      rx_buf[i] = rx;
  }
  hal_spi_cs_high();
  return true;
}

uint32_t hal_spi_get_status(void) { return SPI1_SR; }

void hal_spi_clear_errors(void) {
  volatile uint32_t sr = SPI1_SR;
  volatile uint32_t dr = SPI1_DR;
  (void)sr;
  (void)dr;
}

void hal_spi_reg_snapshot(spi_reg_snapshot_t *out) {
  out->cr1 = SPI1_CR1;
  out->cr2 = SPI1_CR2;
  out->sr = SPI1_SR;
  out->crcpr = SPI1_CRCPR;
  out->rxcrcr = SPI1_RXCRCR;
  out->txcrcr = SPI1_TXCRCR;
}

void hal_spi_reset_values(spi_reg_snapshot_t *expected) {
  expected->cr1 = 0x00000000U;
  expected->cr2 = 0x00000000U;
  expected->sr = 0x00000002U; /* TXE is 1 on reset */
  expected->crcpr = 0x00000007U;
  expected->rxcrcr = 0x00000000U;
  expected->txcrcr = 0x00000000U;
}
