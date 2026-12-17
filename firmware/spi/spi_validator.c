/**
 * spi_validator.c — SPI validation suite orchestrator
 * Registers all 33 SPI tests, runs them in sequence, streams telemetry to UART1.
 */
#include "spi_validator.h"
#include "spi_tests.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"
#include <stdbool.h>

#define IP_NAME "SPI"

static const test_desc_t spi_test_table[SPI_TC_COUNT] = {
    {SPI_TC_INIT,            "INIT",            "SPI master init",                   tc_spi_init,            false},
    {SPI_TC_CONFIG,          "CONFIG",          "CPOL/CPHA 4-mode config",           tc_spi_config,          false},
    {SPI_TC_TX,              "TX",              "Single byte transmit",              tc_spi_tx,              false},
    {SPI_TC_RX,              "RX",              "Single byte receive",               tc_spi_rx,              false},
    {SPI_TC_LOOPBACK,        "LOOPBACK",        "64-byte MOSI-MISO loopback",        tc_spi_loopback,        false},
    {SPI_TC_ZERO_PATTERN,    "ZERO_PATTERN",    "32x 0x00 pattern",                  tc_spi_zero_pattern,    false},
    {SPI_TC_FF_PATTERN,      "FF_PATTERN",      "32x 0xFF pattern",                  tc_spi_ff_pattern,      false},
    {SPI_TC_AA_PATTERN,      "AA_PATTERN",      "32x 0xAA pattern",                  tc_spi_aa_pattern,      false},
    {SPI_TC_55_PATTERN,      "55_PATTERN",      "32x 0x55 pattern",                  tc_spi_55_pattern,      false},
    {SPI_TC_WALKING_ONE,     "WALKING_ONE",     "Walking '1' bit",                   tc_spi_walking_one,     false},
    {SPI_TC_WALKING_ZERO,    "WALKING_ZERO",    "Walking '0' bit",                   tc_spi_walking_zero,    false},
    {SPI_TC_RANDOM_DATA,     "RANDOM_DATA",     "256-byte PRNG transfer",            tc_spi_random_data,     false},
    {SPI_TC_PACKET,          "PACKET",          "Framed packet with CRC",            tc_spi_packet_integrity, false},
    {SPI_TC_CRC,             "CRC",             "256-byte CRC16 verify",             tc_spi_crc,             false},
    {SPI_TC_CLOCK_SPEED,     "CLOCK_SPEED",     "All 8 prescalers",                  tc_spi_clock_speed,     false},
    {SPI_TC_DATA_SIZE,       "DATA_SIZE",       "8-bit and 16-bit DFF",              tc_spi_data_size,       false},
    {SPI_TC_BIT_ORDER,       "BIT_ORDER",       "MSB vs LSB first",                  tc_spi_bit_order,       false},
    {SPI_TC_NSS_CS,          "NSS_CS",          "Chip Select toggle verify",         tc_spi_nss_cs,          false},
    {SPI_TC_TIMEOUT,         "TIMEOUT",         "Transfer timeout guards",           tc_spi_timeout,         false},
    {SPI_TC_BUFFER,          "BUFFER",          "128-byte buffer integrity",         tc_spi_buffer,          false},
    {SPI_TC_OVERRUN,         "OVERRUN",         "OVR error flag verification",       tc_spi_overrun,         false},
    {SPI_TC_MODE_FAULT,      "MODE_FAULT",      "MODF protection verification",      tc_spi_mode_fault,      false},
    {SPI_TC_CRC_ERROR,       "CRC_ERROR",       "Hardware CRC error detection",      tc_spi_crc_error,       false},
    {SPI_TC_DMA_TRANSFER,    "DMA_TRANSFER",    "DMA channel transfer",              tc_spi_dma_transfer,    false},
    {SPI_TC_THROUGHPUT,      "THROUGHPUT",      "Max speed throughput",              tc_spi_throughput,      false},
    {SPI_TC_LATENCY,         "LATENCY",         "Transfer latency in us",            tc_spi_latency,         false},
    {SPI_TC_JITTER,          "JITTER",          "Clock & timing jitter",             tc_spi_jitter,          false},
    {SPI_TC_STRESS,          "STRESS",          "5,000 bytes continuous",            tc_spi_stress,          true},
    {SPI_TC_FUZZ,            "FUZZ",            "100 random burst transfers",        tc_spi_fuzz,            true},
    {SPI_TC_RESET,           "RESET",           "Mid-operation reinitialization",    tc_spi_reset,           false},
    {SPI_TC_RECOVERY,        "RECOVERY",        "Post-fault bus recovery",           tc_spi_recovery,        false},
    {SPI_TC_LONG_RUN,        "LONG_RUN",        "20,000 bytes endurance",            tc_spi_long_run,        true},
    {SPI_TC_FINAL_HEALTH,    "FINAL_HEALTH",    "Register state verification",       tc_spi_final_health,    false},
};

void spi_validate(bool skip_destructive)
{
    coverage_t cov = {0};
    cov.total = SPI_TC_COUNT;

    for (uint8_t i = 0; i < SPI_TC_COUNT; i++) {
        const test_desc_t *td = &spi_test_table[i];

        if (skip_destructive && td->is_destructive) {
            cov.unsupported++;
            continue;
        }

        telemetry_tc_start(IP_NAME, td->id, td->name);

        test_result_t result = {0};
        result.test_id = td->id;

        td->fn(&result);

        telemetry_tc_result(IP_NAME, &result);

        cov.executed++;
        switch (result.status) {
            case STATUS_PASS:        cov.passed++;      break;
            case STATUS_FAIL:        cov.failed++;      break;
            case STATUS_UNSUPPORTED: cov.unsupported++; cov.executed--; break;
            default:                 cov.failed++;      break;
        }
    }

    telemetry_suite_done(IP_NAME, &cov);
}
