/**
 * hal_spi.h — Abstract SPI HAL
 *
 * Implemented by: targets/stm32f1/spi_hal.c, targets/stm32f4/spi_hal.c etc.
 * Used by: spi/spi_tests.c (all 33 test cases)
 *
 * Target pin mapping on STM32F1:
 *   SPI1:
 *     PA4 = NSS / CS (Software controlled GPIO or HW NSS)
 *     PA5 = SCK
 *     PA6 = MISO (Loopback ← PA7)
 *     PA7 = MOSI (Loopback → PA6)
 */
#ifndef HAL_SPI_H
#define HAL_SPI_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* ── SPI Modes (CPOL / CPHA) ─────────────────────────────── */
#define SPI_MODE_0   0   /* CPOL=0, CPHA=0 */
#define SPI_MODE_1   1   /* CPOL=0, CPHA=1 */
#define SPI_MODE_2   2   /* CPOL=1, CPHA=0 */
#define SPI_MODE_3   3   /* CPOL=1, CPHA=1 */

/* ── Bit Order ───────────────────────────────────────────── */
#define SPI_MSB_FIRST 0
#define SPI_LSB_FIRST 1

/* ── Data Size ───────────────────────────────────────────── */
#define SPI_DATA_8BIT  8
#define SPI_DATA_16BIT 16

/* ── Status register flags ───────────────────────────────── */
#define SPI_SR_RXNE   (1U << 0)
#define SPI_SR_TXE    (1U << 1)
#define SPI_SR_CHSIDE (1U << 2)
#define SPI_SR_UDR    (1U << 3)
#define SPI_SR_CRCERR (1U << 4)
#define SPI_SR_MODF   (1U << 5)
#define SPI_SR_OVR    (1U << 6)
#define SPI_SR_BSY    (1U << 7)
#define SPI_CR1_SPE   (1U << 6)

/* ── Init / Deinit / Multi-Instance Selection ────────────── */
bool    hal_spi_select_instance(uint8_t instance_id); /* 1=SPI1, 2=SPI2 */
uint8_t hal_spi_get_instance(void);
bool    hal_spi_init(uint8_t mode, uint8_t prescaler, uint8_t data_size, uint8_t bit_order);
void    hal_spi_deinit(void);

/* ── CS Control ──────────────────────────────────────────── */
void hal_spi_cs_low(void);
void hal_spi_cs_high(void);

/* ── Transfer (Full Duplex) ──────────────────────────────── */
uint8_t hal_spi_transfer_byte(uint8_t tx_byte, uint32_t timeout_us);
bool    hal_spi_transfer_buf(const uint8_t *tx_buf, uint8_t *rx_buf, size_t len, uint32_t timeout_us);

/* ── Status & Register Snapshot ──────────────────────────── */
uint32_t hal_spi_get_status(void);
void     hal_spi_clear_errors(void);

typedef struct {
    uint32_t cr1;
    uint32_t cr2;
    uint32_t sr;
    uint32_t crcpr;
    uint32_t rxcrcr;
    uint32_t txcrcr;
} spi_reg_snapshot_t;

void hal_spi_reg_snapshot(spi_reg_snapshot_t *out);
void hal_spi_reset_values(spi_reg_snapshot_t *expected);

#endif /* HAL_SPI_H */
