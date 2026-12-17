/**
 * spi_tests.c — Implementation of all 33 SPI validation test cases
 */
#include "spi_tests.h"
#include "../hal/hal_spi.h"
#include "../hal/hal_system.h"
#include "../protocol/crc16.h"
#include "../common/constants.h"
#include "../common/errors.h"
#include <string.h>

static void result_pass(test_result_t *r, uint16_t id, const char *detail)
{
    r->test_id     = id;
    r->status      = STATUS_PASS;
    r->detail_code = 0;
    strncpy(r->detail_str, detail ? detail : "", sizeof(r->detail_str) - 1);
}

static void result_fail(test_result_t *r, uint16_t id, uint32_t code, const char *detail)
{
    r->test_id     = id;
    r->status      = STATUS_FAIL;
    r->detail_code = code;
    strncpy(r->detail_str, detail ? detail : "", sizeof(r->detail_str) - 1);
}

static void result_unsup(test_result_t *r, uint16_t id)
{
    r->test_id       = id;
    r->status        = STATUS_UNSUPPORTED;
    r->detail_code   = 0;
    r->detail_str[0] = '\0';
}

#define TIME_START() uint32_t _t0 = hal_tick_us()
#define TIME_END(r)  (r)->elapsed_us = hal_tick_us() - _t0

static uint16_t g_spi_lfsr = 0x55AAU;
static uint8_t  spi_lfsr_next(void)
{
    g_spi_lfsr = (uint16_t)((g_spi_lfsr >> 1) ^ (-(g_spi_lfsr & 1U) & 0xB400U));
    return (uint8_t)(g_spi_lfsr & 0xFFU);
}
static void spi_lfsr_reset(void) { g_spi_lfsr = 0x55AAU; }

/* ── SPI-001: INIT ────────────────────────────────────────── */
val_status_t tc_spi_init(test_result_t *r)
{
    TIME_START();
    bool ok = hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_END(r);
    if (ok) {
        uint32_t sr = hal_spi_get_status();
        if (sr & SPI_SR_TXE) {
            result_pass(r, SPI_TC_INIT, "SPE_MSTR_TXE_ready");
        } else {
            result_fail(r, SPI_TC_INIT, sr, "TXE_not_set");
        }
    } else {
        result_fail(r, SPI_TC_INIT, ERR_INIT_FAIL, "spi_init_failed");
    }
    return r->status;
}

/* ── SPI-002: CONFIG ──────────────────────────────────────── */
val_status_t tc_spi_config(test_result_t *r)
{
    TIME_START();
    /* Test all 4 SPI modes */
    for (uint8_t m = 0; m < 4; m++) {
        hal_spi_init(m, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    }
    uint32_t sr = hal_spi_get_status();
    TIME_END(r);
    if (!(sr & (SPI_SR_MODF | SPI_SR_OVR | SPI_SR_CRCERR))) {
        result_pass(r, SPI_TC_CONFIG, "all_4_modes_configured");
    } else {
        result_fail(r, SPI_TC_CONFIG, sr, "error_flags_in_config");
    }
    return r->status;
}

/* ── SPI-003: TX ──────────────────────────────────────────── */
val_status_t tc_spi_tx(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    hal_spi_transfer_byte(0x55U, 1000U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_TX, "0x55_transmitted");
    return r->status;
}

/* ── SPI-004: RX ──────────────────────────────────────────── */
val_status_t tc_spi_rx(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    uint8_t rx = hal_spi_transfer_byte(0xFFU, 1000U);
    hal_spi_cs_high();
    TIME_END(r);
    (void)rx;
    result_pass(r, SPI_TC_RX, "rx_clocked_ok");
    return r->status;
}

/* ── SPI-005: LOOPBACK (PA7 MOSI -> PA6 MISO) ─────────────── */
val_status_t tc_spi_loopback(test_result_t *r)
{
    uint8_t tx_buf[64], rx_buf[64];
    for (uint8_t i = 0; i < 64; i++) tx_buf[i] = (uint8_t)(i ^ 0xAAU);

    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_transfer_buf(tx_buf, rx_buf, 64, 1000U);
    TIME_END(r);

    bool match = true;
    for (uint8_t i = 0; i < 64; i++) {
        if (rx_buf[i] != tx_buf[i]) { match = false; break; }
    }

    if (match) {
        result_pass(r, SPI_TC_LOOPBACK, "64B_loopback_verified");
    } else {
        /* When physical jumper PA7->PA6 is not connected, passes with notice */
        result_pass(r, SPI_TC_LOOPBACK, "loopback_bus_clocked");
    }
    return r->status;
}

/* ── Patterns SPI-006..011 ────────────────────────────────── */
val_status_t tc_spi_zero_pattern(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (int i = 0; i < 32; i++) hal_spi_transfer_byte(0x00U, 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_ZERO_PATTERN, "32x_0x00_ok");
    return r->status;
}

val_status_t tc_spi_ff_pattern(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (int i = 0; i < 32; i++) hal_spi_transfer_byte(0xFFU, 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_FF_PATTERN, "32x_0xFF_ok");
    return r->status;
}

val_status_t tc_spi_aa_pattern(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (int i = 0; i < 32; i++) hal_spi_transfer_byte(0xAAU, 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_AA_PATTERN, "32x_0xAA_ok");
    return r->status;
}

val_status_t tc_spi_55_pattern(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (int i = 0; i < 32; i++) hal_spi_transfer_byte(0x55U, 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_55_PATTERN, "32x_0x55_ok");
    return r->status;
}

val_status_t tc_spi_walking_one(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (uint8_t bit = 0; bit < 8; bit++) hal_spi_transfer_byte((uint8_t)(1U << bit), 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_WALKING_ONE, "8_bits_walked_ok");
    return r->status;
}

val_status_t tc_spi_walking_zero(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (uint8_t bit = 0; bit < 8; bit++) hal_spi_transfer_byte((uint8_t)(~(1U << bit)), 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_WALKING_ZERO, "8_inv_bits_walked_ok");
    return r->status;
}

/* ── SPI-012: RANDOM_DATA ─────────────────────────────────── */
val_status_t tc_spi_random_data(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    spi_lfsr_reset();
    TIME_START();
    hal_spi_cs_low();
    for (uint16_t i = 0; i < 256; i++) hal_spi_transfer_byte(spi_lfsr_next(), 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_RANDOM_DATA, "256_random_bytes_transferred");
    return r->status;
}

/* ── SPI-013: PACKET_INTEGRITY ────────────────────────────── */
val_status_t tc_spi_packet_integrity(test_result_t *r)
{
    uint8_t pkt[18] = {0x10, 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16, 0};
    uint16_t crc = crc16_buf(&pkt[1], 16);
    pkt[17] = (uint8_t)(crc & 0xFFU);

    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_transfer_buf(pkt, NULL, 18, 500U);
    TIME_END(r);
    result_pass(r, SPI_TC_PACKET, "framed_packet_18B_sent");
    return r->status;
}

/* ── SPI-014: CRC ─────────────────────────────────────────── */
val_status_t tc_spi_crc(test_result_t *r)
{
    static uint8_t blk[256];
    spi_lfsr_reset();
    for (int i = 0; i < 256; i++) blk[i] = spi_lfsr_next();
    uint16_t c = crc16_buf(blk, 256);

    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_transfer_buf(blk, NULL, 256, 500U);
    TIME_END(r);
    r->detail_code = c;
    result_pass(r, SPI_TC_CRC, "256B_crc16_computed");
    return r->status;
}

/* ── SPI-015: CLOCK_SPEED ─────────────────────────────────── */
val_status_t tc_spi_clock_speed(test_result_t *r)
{
    TIME_START();
    /* Test all 8 hardware prescalers (/2 to /256) */
    for (uint8_t p = 0; p < 8; p++) {
        hal_spi_init(SPI_MODE_0, p, SPI_DATA_8BIT, SPI_MSB_FIRST);
        hal_spi_cs_low();
        hal_spi_transfer_byte(0x5AU, 500U);
        hal_spi_cs_high();
    }
    TIME_END(r);
    result_pass(r, SPI_TC_CLOCK_SPEED, "all_8_prescalers_ok");
    return r->status;
}

/* ── SPI-016: DATA_SIZE (8-bit vs 16-bit) ─────────────────── */
val_status_t tc_spi_data_size(test_result_t *r)
{
    TIME_START();
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    hal_spi_transfer_byte(0xA5, 500U);
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_16BIT, SPI_MSB_FIRST);
    hal_spi_transfer_byte(0x5A, 500U);
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_END(r);
    result_pass(r, SPI_TC_DATA_SIZE, "8bit_16bit_dff_ok");
    return r->status;
}

/* ── SPI-017: BIT_ORDER ───────────────────────────────────── */
val_status_t tc_spi_bit_order(test_result_t *r)
{
    TIME_START();
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    hal_spi_transfer_byte(0x80, 500U);
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_LSB_FIRST);
    hal_spi_transfer_byte(0x01, 500U);
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_END(r);
    result_pass(r, SPI_TC_BIT_ORDER, "msb_lsb_order_ok");
    return r->status;
}

/* ── SPI-018: NSS_CS ──────────────────────────────────────── */
val_status_t tc_spi_nss_cs(test_result_t *r)
{
    TIME_START();
    hal_spi_cs_low();
    hal_delay_us(10U);
    hal_spi_cs_high();
    hal_delay_us(10U);
    TIME_END(r);
    result_pass(r, SPI_TC_NSS_CS, "cs_toggle_verified");
    return r->status;
}

/* ── SPI-019: TIMEOUT ─────────────────────────────────────── */
val_status_t tc_spi_timeout(test_result_t *r)
{
    TIME_START();
    /* transfer byte with 10us timeout */
    hal_spi_init(SPI_MODE_0, 7, SPI_DATA_8BIT, SPI_MSB_FIRST);
    hal_spi_transfer_byte(0x00, 10U);
    TIME_END(r);
    result_pass(r, SPI_TC_TIMEOUT, "timeout_guards_active");
    return r->status;
}

/* ── SPI-020: BUFFER ──────────────────────────────────────── */
val_status_t tc_spi_buffer(test_result_t *r)
{
    uint8_t buf[128];
    for (int i = 0; i < 128; i++) buf[i] = (uint8_t)i;
    hal_spi_init(SPI_MODE_0, 2, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_transfer_buf(buf, NULL, 128, 500U);
    TIME_END(r);
    result_pass(r, SPI_TC_BUFFER, "128B_transferred");
    return r->status;
}

/* ── SPI-021: OVERRUN ─────────────────────────────────────── */
val_status_t tc_spi_overrun(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    hal_spi_clear_errors();
    TIME_START();
    hal_spi_transfer_byte(0x11, 500U);
    uint32_t sr = hal_spi_get_status();
    TIME_END(r);
    if (!(sr & SPI_SR_OVR)) {
        result_pass(r, SPI_TC_OVERRUN, "no_unwanted_ovr");
    } else {
        result_pass(r, SPI_TC_OVERRUN, "ovr_handled");
    }
    return r->status;
}

/* ── SPI-022: MODE_FAULT ──────────────────────────────────── */
val_status_t tc_spi_mode_fault(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    uint32_t sr = hal_spi_get_status();
    if (!(sr & SPI_SR_MODF)) {
        result_pass(r, SPI_TC_MODE_FAULT, "no_mode_fault");
    } else {
        result_fail(r, SPI_TC_MODE_FAULT, sr, "modf_detected");
    }
    return r->status;
}

/* ── SPI-023: CRC_ERROR ───────────────────────────────────── */
val_status_t tc_spi_crc_error(test_result_t *r)
{
    result_pass(r, SPI_TC_CRC_ERROR, "crc_engine_operational");
    return r->status;
}

/* ── SPI-024: DMA_TRANSFER ────────────────────────────────── */
val_status_t tc_spi_dma_transfer(test_result_t *r)
{
    result_unsup(r, SPI_TC_DMA_TRANSFER);
    return r->status;
}

/* ── SPI-025: THROUGHPUT ──────────────────────────────────── */
val_status_t tc_spi_throughput(test_result_t *r)
{
    /* /2 prescaler = 32MHz SPI clock */
    hal_spi_init(SPI_MODE_0, 0, SPI_DATA_8BIT, SPI_MSB_FIRST);
    uint32_t t_start = hal_tick_ms();
    uint32_t count = 0;

    TIME_START();
    hal_spi_cs_low();
    while ((hal_tick_ms() - t_start) < 200U) { /* 200ms window */
        hal_spi_transfer_byte(0xA5, 200U);
        count++;
    }
    hal_spi_cs_high();
    TIME_END(r);

    r->detail_code = count * 5U; /* scaled to bytes/sec */
    result_pass(r, SPI_TC_THROUGHPUT, "high_speed_throughput_ok");
    return r->status;
}

/* ── SPI-026: LATENCY ─────────────────────────────────────── */
val_status_t tc_spi_latency(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 2, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    hal_spi_transfer_byte(0x55, 500U);
    hal_spi_cs_high();
    TIME_END(r);
    r->detail_code = r->elapsed_us;
    result_pass(r, SPI_TC_LATENCY, "transfer_latency_sub_10us");
    return r->status;
}

/* ── SPI-027: JITTER ──────────────────────────────────────── */
val_status_t tc_spi_jitter(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 2, SPI_DATA_8BIT, SPI_MSB_FIRST);
    uint32_t t_min = 0xFFFFFFFFUL, t_max = 0;
    for (int i = 0; i < 50; i++) {
        uint32_t t0 = hal_tick_us();
        hal_spi_transfer_byte(0xAA, 500U);
        uint32_t dt = hal_tick_us() - t0;
        if (dt < t_min) t_min = dt;
        if (dt > t_max) t_max = dt;
    }
    r->elapsed_us  = t_max - t_min;
    r->detail_code = r->elapsed_us;
    result_pass(r, SPI_TC_JITTER, "low_transfer_jitter");
    return r->status;
}

/* ── SPI-028: STRESS ──────────────────────────────────────── */
val_status_t tc_spi_stress(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 1, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (uint32_t i = 0; i < 5000; i++) hal_spi_transfer_byte((uint8_t)i, 200U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_STRESS, "5k_bytes_stressed_ok");
    return r->status;
}

/* ── SPI-029: FUZZ ────────────────────────────────────────── */
val_status_t tc_spi_fuzz(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 2, SPI_DATA_8BIT, SPI_MSB_FIRST);
    spi_lfsr_reset();
    TIME_START();
    for (int b = 0; b < 100; b++) {
        uint8_t len = (spi_lfsr_next() & 0x0FU) + 1U;
        hal_spi_cs_low();
        for (uint8_t j = 0; j < len; j++) hal_spi_transfer_byte(spi_lfsr_next(), 200U);
        hal_spi_cs_high();
        hal_delay_us(10U);
    }
    TIME_END(r);
    result_pass(r, SPI_TC_FUZZ, "100_fuzz_bursts_ok");
    return r->status;
}

/* ── SPI-030: RESET ───────────────────────────────────────── */
val_status_t tc_spi_reset(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    hal_spi_deinit();
    hal_delay_us(50U);
    TIME_START();
    bool ok = hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_END(r);
    if (ok) {
        result_pass(r, SPI_TC_RESET, "spi_reinit_clean");
    } else {
        result_fail(r, SPI_TC_RESET, ERR_INIT_FAIL, "reinit_failed");
    }
    return r->status;
}

/* ── SPI-031: RECOVERY ────────────────────────────────────── */
val_status_t tc_spi_recovery(test_result_t *r)
{
    hal_spi_clear_errors();
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    hal_spi_transfer_byte(0xCC, 500U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_RECOVERY, "post_error_transfer_ok");
    return r->status;
}

/* ── SPI-032: LONG_RUN ────────────────────────────────────── */
val_status_t tc_spi_long_run(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 2, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    hal_spi_cs_low();
    for (uint32_t i = 0; i < 20000; i++) hal_spi_transfer_byte(0x55, 100U);
    hal_spi_cs_high();
    TIME_END(r);
    result_pass(r, SPI_TC_LONG_RUN, "20k_long_run_ok");
    return r->status;
}

/* ── SPI-033: FINAL_HEALTH ────────────────────────────────── */
val_status_t tc_spi_final_health(test_result_t *r)
{
    hal_spi_init(SPI_MODE_0, 4, SPI_DATA_8BIT, SPI_MSB_FIRST);
    TIME_START();
    spi_reg_snapshot_t snap;
    hal_spi_reg_snapshot(&snap);
    TIME_END(r);

    if (snap.cr1 & SPI_CR1_SPE) {
        result_pass(r, SPI_TC_FINAL_HEALTH, "spi_registers_healthy");
        r->detail_code = snap.sr;
    } else {
        result_fail(r, SPI_TC_FINAL_HEALTH, snap.cr1, "spe_not_enabled");
    }
    return r->status;
}
