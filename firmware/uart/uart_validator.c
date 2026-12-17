/**
 * uart_validator.c — UART validation suite orchestrator
 * Registers all 34 tests in order, runs them, collects coverage.
 */
#include "uart_validator.h"
#include "uart_tests.h"
#include "../core/test_runner.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"

#define IP_NAME "UART"

/* ── Test registry — ordered UART-001..034 ──────────────────  */
static const test_desc_t uart_test_table[UART_TC_COUNT] = {
    {UART_TC_INIT,          "INIT",          "Peripheral initialisation",             tc_uart_init,          false},
    {UART_TC_CONFIG,        "CONFIG",        "115200/8N1 configuration verify",       tc_uart_config,        false},
    {UART_TC_TX,            "TX",            "Single byte transmit",                  tc_uart_tx,            false},
    {UART_TC_RX,            "RX",            "Single byte receive via loopback",      tc_uart_rx,            false},
    {UART_TC_LOOPBACK,      "LOOPBACK",      "128-byte full loopback",                tc_uart_loopback,      false},
    {UART_TC_ZERO_PATTERN,  "ZERO_PATTERN",  "64x 0x00 pattern",                      tc_uart_zero_pattern,  false},
    {UART_TC_FF_PATTERN,    "FF_PATTERN",    "64x 0xFF pattern",                      tc_uart_ff_pattern,    false},
    {UART_TC_AA_PATTERN,    "AA_PATTERN",    "64x 0xAA alternating bits",             tc_uart_aa_pattern,    false},
    {UART_TC_55_PATTERN,    "55_PATTERN",    "64x 0x55 alternating bits",             tc_uart_55_pattern,    false},
    {UART_TC_WALKING_ONE,   "WALKING_ONE",   "Walking '1' bit 0x01..0x80",           tc_uart_walking_one,   false},
    {UART_TC_WALKING_ZERO,  "WALKING_ZERO",  "Walking '0' bit 0xFE..0x7F",           tc_uart_walking_zero,  false},
    {UART_TC_RANDOM_DATA,   "RANDOM_DATA",   "256-byte PRNG loopback",                tc_uart_random_data,   false},
    {UART_TC_PACKET,        "PACKET",        "Framed packet with CRC16",              tc_uart_packet_integrity, false},
    {UART_TC_CRC,           "CRC",           "512-byte CRC16 integrity block",        tc_uart_crc,           false},
    {UART_TC_BAUDRATE,      "BAUDRATE",      "All standard baudrates",                tc_uart_baudrate,      false},
    {UART_TC_DATA_BITS,     "DATA_BITS",     "7-bit and 8-bit word length",           tc_uart_data_bits,     false},
    {UART_TC_PARITY,        "PARITY",        "Even and odd parity",                   tc_uart_parity,        false},
    {UART_TC_STOP_BITS,     "STOP_BITS",     "1 and 2 stop bits",                     tc_uart_stop_bits,     false},
    {UART_TC_TIMEOUT,       "TIMEOUT",       "RX timeout with no sender",             tc_uart_timeout,       false},
    {UART_TC_BUFFER,        "BUFFER",        "64-byte buffer integrity",              tc_uart_buffer,        false},
    {UART_TC_OVERFLOW,      "OVERFLOW",      "Buffer no-overflow in loopback",        tc_uart_overflow,      false},
    {UART_TC_OVERRUN,       "OVERRUN",       "ORE flag on burst without read",        tc_uart_overrun,       false},
    {UART_TC_FRAMING_ERROR, "FRAMING_ERROR", "FE flag via BREAK injection",           tc_uart_framing_error, false},
    {UART_TC_PARITY_ERROR,  "PARITY_ERROR",  "PE flag via bad parity injection",      tc_uart_parity_error,  false},
    {UART_TC_BREAK,         "BREAK",         "BREAK send and line recovery",          tc_uart_break,         false},
    {UART_TC_THROUGHPUT,    "THROUGHPUT",    "Bytes/sec at 921600 baud",              tc_uart_throughput,    false},
    {UART_TC_LATENCY,       "LATENCY",       "Round-trip latency in microseconds",    tc_uart_latency,       false},
    {UART_TC_JITTER,        "JITTER",        "100-iteration timing variance",         tc_uart_jitter,        false},
    {UART_TC_STRESS,        "STRESS",        "10,000 bytes continuous loopback",      tc_uart_stress,        true},
    {UART_TC_FUZZ,          "FUZZ",          "500 random-length fuzz bursts",         tc_uart_fuzz,          true},
    {UART_TC_RESET,         "RESET",         "Deinit/reinit mid-operation",           tc_uart_reset,         false},
    {UART_TC_RECOVERY,      "RECOVERY",      "Recovery after injected FE error",      tc_uart_recovery,      false},
    {UART_TC_LONG_RUN,      "LONG_RUN",      "100,000 bytes for drift/accumulation",  tc_uart_long_run,      true},
    {UART_TC_FINAL_HEALTH,  "FINAL_HEALTH",  "Register dump vs expected values",      tc_uart_final_health,  false},
};

/* ── Public entry point ──────────────────────────────────────  */
void uart_validate(bool skip_destructive)
{
    coverage_t cov = {0};
    cov.total = UART_TC_COUNT;

    for (uint8_t i = 0; i < UART_TC_COUNT; i++) {
        const test_desc_t *td = &uart_test_table[i];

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
