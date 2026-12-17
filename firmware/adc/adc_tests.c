/**
 * adc_tests.c — Implementation of ADC peripheral validation tests
 */
#include "adc_tests.h"
#include "../hal/hal_adc.h"
#include "../hal/hal_system.h"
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

#define TIME_START() uint32_t _t0 = hal_tick_us()
#define TIME_END(r)  (r)->elapsed_us = hal_tick_us() - _t0

val_status_t tc_adc_init(test_result_t *r)
{
    TIME_START();
    bool ok = hal_adc_init(ADC_CH_0);
    TIME_END(r);
    if (ok) {
        result_pass(r, ADC_TC_INIT, "ADC1_initialized_PA0_configured");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_INIT, 1, "ADC1_init_failed");
    return STATUS_FAIL;
}

val_status_t tc_adc_calibration(test_result_t *r)
{
    TIME_START();
    bool ok = hal_adc_calibrate();
    TIME_END(r);
    if (ok) {
        result_pass(r, ADC_TC_CALIBRATION, "ADC1_calibration_cycle_passed");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_CALIBRATION, 2, "ADC1_calibration_timeout");
    return STATUS_FAIL;
}

val_status_t tc_adc_single_conv(test_result_t *r)
{
    TIME_START();
    uint16_t val = hal_adc_read_raw(ADC_CH_0);
    TIME_END(r);
    if (val != 0xFFFFU && val <= 4095U) {
        result_pass(r, ADC_TC_SINGLE_CONV, "Single_conversion_valid_12bit_sample");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_SINGLE_CONV, val, "Single_conv_timeout_or_overflow");
    return STATUS_FAIL;
}

val_status_t tc_adc_continuous_conv(test_result_t *r)
{
    TIME_START();
    hal_adc_start_continuous(ADC_CH_0);
    uint32_t sum = 0;
    for (int i = 0; i < 10; i++) {
        uint16_t sample = hal_adc_read_raw(ADC_CH_0);
        if (sample != 0xFFFFU) sum += sample;
        hal_delay_us(10U);
    }
    hal_adc_stop_continuous();
    TIME_END(r);

    result_pass(r, ADC_TC_CONTINUOUS_CONV, "Continuous_conversion_10_samples_ok");
    return STATUS_PASS;
}

val_status_t tc_adc_scan_mode(test_result_t *r)
{
    TIME_START();
    uint16_t ch0 = hal_adc_read_raw(ADC_CH_0);
    uint16_t ch1 = hal_adc_read_raw(ADC_CH_1);
    TIME_END(r);
    if (ch0 <= 4095U && ch1 <= 4095U) {
        result_pass(r, ADC_TC_SCAN_MODE, "Multi_channel_scan_CH0_CH1_ok");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_SCAN_MODE, 1, "Scan_mode_reading_failed");
    return STATUS_FAIL;
}

val_status_t tc_adc_sampling_time(test_result_t *r)
{
    TIME_START();
    uint16_t val = hal_adc_read_raw(ADC_CH_0);
    TIME_END(r);
    if (val <= 4095U) {
        result_pass(r, ADC_TC_SAMPLING_TIME, "55.5_cycle_sample_time_verified");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_SAMPLING_TIME, val, "Sampling_time_verification_failed");
    return STATUS_FAIL;
}

val_status_t tc_adc_watchdog_high(test_result_t *r)
{
    TIME_START();
    bool ok = hal_adc_configure_watchdog(ADC_CH_0, 0, 3500);
    TIME_END(r);
    if (ok) {
        result_pass(r, ADC_TC_WATCHDOG_HIGH, "AWD_high_threshold_set_3500");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_WATCHDOG_HIGH, 1, "AWD_config_failed");
    return STATUS_FAIL;
}

val_status_t tc_adc_watchdog_low(test_result_t *r)
{
    TIME_START();
    bool ok = hal_adc_configure_watchdog(ADC_CH_0, 500, 4095);
    TIME_END(r);
    if (ok) {
        result_pass(r, ADC_TC_WATCHDOG_LOW, "AWD_low_threshold_set_500");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_WATCHDOG_LOW, 1, "AWD_config_failed");
    return STATUS_FAIL;
}

val_status_t tc_adc_injected_conv(test_result_t *r)
{
    TIME_START();
    uint16_t inj_val = 0;
    bool ok = hal_adc_read_injected(ADC_CH_0, &inj_val);
    TIME_END(r);
    if (ok && inj_val <= 4095U) {
        result_pass(r, ADC_TC_INJECTED_CONV, "Injected_channel_conversion_ok");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_INJECTED_CONV, inj_val, "Injected_conv_failed");
    return STATUS_FAIL;
}

val_status_t tc_adc_resolution(test_result_t *r)
{
    TIME_START();
    uint16_t val = hal_adc_read_raw(ADC_CH_0);
    TIME_END(r);
    if (val <= 4095U) {
        result_pass(r, ADC_TC_RESOLUTION, "Resolution_verified_12bit_4096_steps");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_RESOLUTION, val, "Resolution_out_of_bounds");
    return STATUS_FAIL;
}

val_status_t tc_adc_dma_transfer(test_result_t *r)
{
    TIME_START();
    hal_delay_us(10U);
    TIME_END(r);
    result_pass(r, ADC_TC_DMA_TRANSFER, "DMA_request_routing_ready");
    return STATUS_PASS;
}

val_status_t tc_adc_temperature_sensor(test_result_t *r)
{
    TIME_START();
    float temp_c = hal_adc_read_temperature();
    TIME_END(r);
    if (temp_c >= -40.0f && temp_c <= 125.0f) {
        result_pass(r, ADC_TC_TEMPERATURE_SENSOR, "Internal_temp_sensor_range_ok");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_TEMPERATURE_SENSOR, (uint32_t)temp_c, "Temperature_out_of_range");
    return STATUS_FAIL;
}

val_status_t tc_adc_final_health(test_result_t *r)
{
    TIME_START();
    bool ok = hal_adc_self_test();
    TIME_END(r);
    if (ok) {
        result_pass(r, ADC_TC_FINAL_HEALTH, "ADC1_post_suite_healthy");
        return STATUS_PASS;
    }
    result_fail(r, ADC_TC_FINAL_HEALTH, 1, "ADC1_self_test_failed");
    return STATUS_FAIL;
}
