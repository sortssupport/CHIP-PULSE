/**
 * dac_tests.h — Declarations for DAC peripheral validation suite
 */
#ifndef DAC_TESTS_H
#define DAC_TESTS_H

#include <stdint.h>
#include <stdbool.h>
#include "../core/test_runner.h"
#include "../common/constants.h"

val_status_t tc_dac_init(test_result_t *r);
val_status_t tc_dac_out1_voltage(test_result_t *r);
val_status_t tc_dac_out2_voltage(test_result_t *r);
val_status_t tc_dac_buffer_enable(test_result_t *r);
val_status_t tc_dac_wave_triangle(test_result_t *r);
val_status_t tc_dac_wave_noise(test_result_t *r);
val_status_t tc_dac_dual_channel_sync(test_result_t *r);
val_status_t tc_dac_dma_burst(test_result_t *r);
val_status_t tc_dac_settling_time(test_result_t *r);
val_status_t tc_dac_precision_ramp(test_result_t *r);
val_status_t tc_dac_final_health(test_result_t *r);

#endif /* DAC_TESTS_H */
