/**
 * dac_validator.c — DAC validation suite orchestrator
 */
#include "dac_validator.h"
#include "dac_tests.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"
#include <stdbool.h>

#define IP_NAME "DAC"

static const test_desc_t dac_test_table[] = {
    {DAC_TC_INIT,              "INIT",              "DAC_dual_init",            tc_dac_init,              false},
    {DAC_TC_OUT1_VOLTAGE,      "OUT1_VOLTAGE",      "CH1_voltage_output",       tc_dac_out1_voltage,      false},
    {DAC_TC_OUT2_VOLTAGE,      "OUT2_VOLTAGE",      "CH2_voltage_output",       tc_dac_out2_voltage,      false},
    {DAC_TC_BUFFER_ENABLE,     "BUFFER_ENABLE",     "Output_buffer_mode",       tc_dac_buffer_enable,     false},
    {DAC_TC_WAVE_TRIANGLE,     "WAVE_TRIANGLE",     "Triangle_generator",       tc_dac_wave_triangle,     false},
    {DAC_TC_WAVE_NOISE,        "WAVE_NOISE",        "Noise_generator",          tc_dac_wave_noise,        false},
    {DAC_TC_DUAL_CHANNEL_SYNC, "DUAL_SYNC",         "Dual_channel_synchronous", tc_dac_dual_channel_sync, false},
    {DAC_TC_DMA_BURST,         "DMA_BURST",         "DMA_transfer_ready",       tc_dac_dma_burst,         false},
    {DAC_TC_SETTLING_TIME,     "SETTLING_TIME",     "Output_settling_time",     tc_dac_settling_time,     false},
    {DAC_TC_PRECISION_RAMP,    "PRECISION_RAMP",    "16_step_precision_ramp",   tc_dac_precision_ramp,    false},
    {DAC_TC_FINAL_HEALTH,      "HEALTH",            "Post_suite_health_check",  tc_dac_final_health,      false},
};

#define ACTIVE_DAC_TESTS (sizeof(dac_test_table) / sizeof(dac_test_table[0]))

void dac_validate(bool skip_destructive)
{
    (void)skip_destructive;
    coverage_t cov = {0};
    cov.total = ACTIVE_DAC_TESTS;

    for (uint8_t i = 0; i < ACTIVE_DAC_TESTS; i++) {
        const test_desc_t *td = &dac_test_table[i];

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
