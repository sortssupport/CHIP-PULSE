/**
 * adc_tests.h — Declarations for ADC peripheral validation suite
 */
#ifndef ADC_TESTS_H
#define ADC_TESTS_H

#include <stdint.h>
#include <stdbool.h>
#include "../core/test_runner.h"
#include "../common/constants.h"

val_status_t tc_adc_init(test_result_t *r);
val_status_t tc_adc_calibration(test_result_t *r);
val_status_t tc_adc_single_conv(test_result_t *r);
val_status_t tc_adc_continuous_conv(test_result_t *r);
val_status_t tc_adc_scan_mode(test_result_t *r);
val_status_t tc_adc_sampling_time(test_result_t *r);
val_status_t tc_adc_watchdog_high(test_result_t *r);
val_status_t tc_adc_watchdog_low(test_result_t *r);
val_status_t tc_adc_injected_conv(test_result_t *r);
val_status_t tc_adc_resolution(test_result_t *r);
val_status_t tc_adc_dma_transfer(test_result_t *r);
val_status_t tc_adc_temperature_sensor(test_result_t *r);
val_status_t tc_adc_final_health(test_result_t *r);

#endif /* ADC_TESTS_H */
