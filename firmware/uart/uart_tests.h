/**
 * uart_tests.h — Public interface for all 34 UART test cases
 */
#ifndef UART_TESTS_H
#define UART_TESTS_H

#include "../common/types.h"

/* UART-001 to UART-034 — one function per test case */
val_status_t tc_uart_init(test_result_t *r);
val_status_t tc_uart_config(test_result_t *r);
val_status_t tc_uart_tx(test_result_t *r);
val_status_t tc_uart_rx(test_result_t *r);
val_status_t tc_uart_loopback(test_result_t *r);
val_status_t tc_uart_zero_pattern(test_result_t *r);
val_status_t tc_uart_ff_pattern(test_result_t *r);
val_status_t tc_uart_aa_pattern(test_result_t *r);
val_status_t tc_uart_55_pattern(test_result_t *r);
val_status_t tc_uart_walking_one(test_result_t *r);
val_status_t tc_uart_walking_zero(test_result_t *r);
val_status_t tc_uart_random_data(test_result_t *r);
val_status_t tc_uart_packet_integrity(test_result_t *r);
val_status_t tc_uart_crc(test_result_t *r);
val_status_t tc_uart_baudrate(test_result_t *r);
val_status_t tc_uart_data_bits(test_result_t *r);
val_status_t tc_uart_parity(test_result_t *r);
val_status_t tc_uart_stop_bits(test_result_t *r);
val_status_t tc_uart_timeout(test_result_t *r);
val_status_t tc_uart_buffer(test_result_t *r);
val_status_t tc_uart_overflow(test_result_t *r);
val_status_t tc_uart_overrun(test_result_t *r);
val_status_t tc_uart_framing_error(test_result_t *r);
val_status_t tc_uart_parity_error(test_result_t *r);
val_status_t tc_uart_break(test_result_t *r);
val_status_t tc_uart_throughput(test_result_t *r);
val_status_t tc_uart_latency(test_result_t *r);
val_status_t tc_uart_jitter(test_result_t *r);
val_status_t tc_uart_stress(test_result_t *r);
val_status_t tc_uart_fuzz(test_result_t *r);
val_status_t tc_uart_reset(test_result_t *r);
val_status_t tc_uart_recovery(test_result_t *r);
val_status_t tc_uart_long_run(test_result_t *r);
val_status_t tc_uart_final_health(test_result_t *r);

#endif /* UART_TESTS_H */
