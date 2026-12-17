/**
 * adc_validator.c — ADC validation suite orchestrator
 */
#include "adc_validator.h"
#include "adc_tests.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"
#include <stdbool.h>

#define IP_NAME "ADC"

static const test_desc_t adc_test_table[] = {
    {ADC_TC_INIT,               "INIT",         "ADC1_PA0_init",            tc_adc_init,               false},
    {ADC_TC_CALIBRATION,        "CALIBRATION",  "Self_calibration_cycle",   tc_adc_calibration,        false},
    {ADC_TC_SINGLE_CONV,        "SINGLE_CONV",  "Single_channel_conversion", tc_adc_single_conv,       false},
    {ADC_TC_CONTINUOUS_CONV,    "CONT_CONV",    "Continuous_conversion",    tc_adc_continuous_conv,    false},
    {ADC_TC_SCAN_MODE,          "SCAN_MODE",    "Multi_channel_scan",       tc_adc_scan_mode,          false},
    {ADC_TC_SAMPLING_TIME,      "SAMPLE_TIME",  "Sampling_cycles_timing",   tc_adc_sampling_time,      false},
    {ADC_TC_WATCHDOG_HIGH,      "AWD_HIGH",     "Watchdog_high_threshold",  tc_adc_watchdog_high,      false},
    {ADC_TC_WATCHDOG_LOW,       "AWD_LOW",      "Watchdog_low_threshold",   tc_adc_watchdog_low,       false},
    {ADC_TC_INJECTED_CONV,      "INJECTED",     "Injected_conversion",      tc_adc_injected_conv,      false},
    {ADC_TC_RESOLUTION,         "RESOLUTION",   "12_bit_resolution_check",  tc_adc_resolution,         false},
    {ADC_TC_DMA_TRANSFER,       "DMA_TRANSFER", "DMA_routing_ready",        tc_adc_dma_transfer,       false},
    {ADC_TC_TEMPERATURE_SENSOR, "TEMP_SENSOR",  "Internal_temperature",     tc_adc_temperature_sensor, false},
    {ADC_TC_FINAL_HEALTH,       "HEALTH",       "Post_suite_health_check",  tc_adc_final_health,       false},
};

#define ACTIVE_ADC_TESTS (sizeof(adc_test_table) / sizeof(adc_test_table[0]))

void adc_validate(bool skip_destructive)
{
    (void)skip_destructive;
    coverage_t cov = {0};
    cov.total = ACTIVE_ADC_TESTS;

    for (uint8_t i = 0; i < ACTIVE_ADC_TESTS; i++) {
        const test_desc_t *td = &adc_test_table[i];

        telemetry_tc_start(IP_NAME, td->id, td->name);

        test_result_t result = {0};
        result.test_id = td->id;

        td->fn(&result);
        cov.executed++;

        switch (result.status) {
            case STATUS_PASS:        cov.passed++;      break;
            case STATUS_FAIL:        cov.failed++;      break;
            case STATUS_UNSUPPORTED: cov.unsupported++; break;
            default:                 cov.failed++;      break;
        }

        telemetry_tc_result(IP_NAME, &result);
    }

    telemetry_suite_done(IP_NAME, &cov);
}
