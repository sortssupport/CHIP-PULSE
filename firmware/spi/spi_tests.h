/**
 * spi_tests.h — Declarations for all 33 SPI test cases
 */
#ifndef SPI_TESTS_H
#define SPI_TESTS_H

#include "../common/types.h"

val_status_t tc_spi_init(test_result_t *r);
val_status_t tc_spi_config(test_result_t *r);
val_status_t tc_spi_tx(test_result_t *r);
val_status_t tc_spi_rx(test_result_t *r);
val_status_t tc_spi_loopback(test_result_t *r);
val_status_t tc_spi_zero_pattern(test_result_t *r);
val_status_t tc_spi_ff_pattern(test_result_t *r);
val_status_t tc_spi_aa_pattern(test_result_t *r);
val_status_t tc_spi_55_pattern(test_result_t *r);
val_status_t tc_spi_walking_one(test_result_t *r);
val_status_t tc_spi_walking_zero(test_result_t *r);
val_status_t tc_spi_random_data(test_result_t *r);
val_status_t tc_spi_packet_integrity(test_result_t *r);
val_status_t tc_spi_crc(test_result_t *r);
val_status_t tc_spi_clock_speed(test_result_t *r);
val_status_t tc_spi_data_size(test_result_t *r);
val_status_t tc_spi_bit_order(test_result_t *r);
val_status_t tc_spi_nss_cs(test_result_t *r);
val_status_t tc_spi_timeout(test_result_t *r);
val_status_t tc_spi_buffer(test_result_t *r);
val_status_t tc_spi_overrun(test_result_t *r);
val_status_t tc_spi_mode_fault(test_result_t *r);
val_status_t tc_spi_crc_error(test_result_t *r);
val_status_t tc_spi_dma_transfer(test_result_t *r);
val_status_t tc_spi_throughput(test_result_t *r);
val_status_t tc_spi_latency(test_result_t *r);
val_status_t tc_spi_jitter(test_result_t *r);
val_status_t tc_spi_stress(test_result_t *r);
val_status_t tc_spi_fuzz(test_result_t *r);
val_status_t tc_spi_reset(test_result_t *r);
val_status_t tc_spi_recovery(test_result_t *r);
val_status_t tc_spi_long_run(test_result_t *r);
val_status_t tc_spi_final_health(test_result_t *r);

#endif /* SPI_TESTS_H */
