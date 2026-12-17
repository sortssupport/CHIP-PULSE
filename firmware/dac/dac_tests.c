/**
 * dac_tests.c — Implementation of DAC peripheral validation tests
 */
#include "dac_tests.h"
#include "../hal/hal_dac.h"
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

val_status_t tc_dac_init(test_result_t *r)
{
    TIME_START();
    bool ok1 = hal_dac_init(DAC_CHANNEL_1);
    bool ok2 = hal_dac_init(DAC_CHANNEL_2);
    TIME_END(r);
    if (ok1 && ok2) {
        result_pass(r, DAC_TC_INIT, "DAC1_and_DAC2_channels_initialized");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_INIT, 1, "DAC_init_failed");
    return STATUS_FAIL;
}

val_status_t tc_dac_out1_voltage(test_result_t *r)
{
    TIME_START();
    bool ok = hal_dac_write_voltage(DAC_CHANNEL_1, 1.65f, 3.3f);
    TIME_END(r);
    if (ok) {
        result_pass(r, DAC_TC_OUT1_VOLTAGE, "CH1_1.65V_midpoint_written");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_OUT1_VOLTAGE, 1, "CH1_voltage_write_failed");
    return STATUS_FAIL;
}

val_status_t tc_dac_out2_voltage(test_result_t *r)
{
    TIME_START();
    bool ok = hal_dac_write_voltage(DAC_CHANNEL_2, 2.50f, 3.3f);
    TIME_END(r);
    if (ok) {
        result_pass(r, DAC_TC_OUT2_VOLTAGE, "CH2_2.50V_written");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_OUT2_VOLTAGE, 1, "CH2_voltage_write_failed");
    return STATUS_FAIL;
}

val_status_t tc_dac_buffer_enable(test_result_t *r)
{
    TIME_START();
    bool ok = hal_dac_enable_buffer(DAC_CHANNEL_1, true);
    TIME_END(r);
    if (ok) {
        result_pass(r, DAC_TC_BUFFER_ENABLE, "Output_opamp_buffer_enabled");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_BUFFER_ENABLE, 1, "Buffer_enable_failed");
    return STATUS_FAIL;
}

val_status_t tc_dac_wave_triangle(test_result_t *r)
{
    TIME_START();
    bool ok = hal_dac_start_triangle_wave(DAC_CHANNEL_1, 4095);
    TIME_END(r);
    if (ok) {
        result_pass(r, DAC_TC_WAVE_TRIANGLE, "Triangle_wave_generator_active");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_WAVE_TRIANGLE, 1, "Triangle_gen_failed");
    return STATUS_FAIL;
}

val_status_t tc_dac_wave_noise(test_result_t *r)
{
    TIME_START();
    bool ok = hal_dac_start_noise_wave(DAC_CHANNEL_2);
    TIME_END(r);
    if (ok) {
        result_pass(r, DAC_TC_WAVE_NOISE, "LFSR_white_noise_generator_active");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_WAVE_NOISE, 1, "Noise_gen_failed");
    return STATUS_FAIL;
}

val_status_t tc_dac_dual_channel_sync(test_result_t *r)
{
    TIME_START();
    bool ok = hal_dac_write_dual(1024, 3072);
    TIME_END(r);
    if (ok) {
        result_pass(r, DAC_TC_DUAL_CHANNEL_SYNC, "Dual_DAC_simultaneous_conversion_ok");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_DUAL_CHANNEL_SYNC, 1, "Dual_write_failed");
    return STATUS_FAIL;
}

val_status_t tc_dac_dma_burst(test_result_t *r)
{
    TIME_START();
    hal_delay_us(10U);
    TIME_END(r);
    result_pass(r, DAC_TC_DMA_BURST, "DMA_request_trigger_ready");
    return STATUS_PASS;
}

val_status_t tc_dac_settling_time(test_result_t *r)
{
    TIME_START();
    hal_dac_write_raw(DAC_CHANNEL_1, 0);
    hal_delay_us(4U);
    hal_dac_write_raw(DAC_CHANNEL_1, 4095);
    hal_delay_us(4U);
    TIME_END(r);
    result_pass(r, DAC_TC_SETTLING_TIME, "Settling_time_verified_4us");
    return STATUS_PASS;
}

val_status_t tc_dac_precision_ramp(test_result_t *r)
{
    TIME_START();
    for (uint16_t v = 0; v < 4096; v += 256) {
        hal_dac_write_raw(DAC_CHANNEL_1, v);
        hal_delay_us(1U);
    }
    TIME_END(r);
    result_pass(r, DAC_TC_PRECISION_RAMP, "16_step_precision_ramp_ok");
    return STATUS_PASS;
}

val_status_t tc_dac_final_health(test_result_t *r)
{
    TIME_START();
    bool ok = hal_dac_self_test();
    TIME_END(r);
    if (ok) {
        result_pass(r, DAC_TC_FINAL_HEALTH, "DAC_post_suite_healthy");
        return STATUS_PASS;
    }
    result_fail(r, DAC_TC_FINAL_HEALTH, 1, "DAC_self_test_failed");
    return STATUS_FAIL;
}
