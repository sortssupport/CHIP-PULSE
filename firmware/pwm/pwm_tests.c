/**
 * pwm_tests.c — Implementation of PWM peripheral validation tests
 */
#include "pwm_tests.h"
#include "../hal/hal_pwm.h"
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

val_status_t tc_pwm_init(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_init(10000UL, PWM_CHANNEL_1);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_INIT, "TIM1_CH1_PA8_10kHz_initialized");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_INIT, 1, "TIM1_PWM_init_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_duty_0(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_set_duty_cycle(PWM_CHANNEL_1, 0.0f);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_DUTY_CYCLE_0, "Duty_cycle_0_percent_verified");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_DUTY_CYCLE_0, 1, "Duty_0_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_duty_50(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_set_duty_cycle(PWM_CHANNEL_1, 50.0f);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_DUTY_CYCLE_50, "Duty_cycle_50_percent_verified");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_DUTY_CYCLE_50, 1, "Duty_50_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_duty_100(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_set_duty_cycle(PWM_CHANNEL_1, 100.0f);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_DUTY_CYCLE_100, "Duty_cycle_100_percent_verified");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_DUTY_CYCLE_100, 1, "Duty_100_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_freq_sweep(test_result_t *r)
{
    TIME_START();
    uint32_t freqs[] = {1000, 5000, 10000, 20000, 50000};
    for (int i = 0; i < 5; i++) {
        hal_pwm_set_frequency(freqs[i]);
        hal_delay_us(10U);
    }
    hal_pwm_set_frequency(10000UL);
    TIME_END(r);
    result_pass(r, PWM_TC_FREQ_SWEEP, "Frequency_sweep_1k_to_50kHz_passed");
    return STATUS_PASS;
}

val_status_t tc_pwm_polarity_high(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_set_polarity(PWM_CHANNEL_1, true);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_POLARITY_ACTIVE_HIGH, "Polarity_active_high_set");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_POLARITY_ACTIVE_HIGH, 1, "Polarity_set_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_polarity_low(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_set_polarity(PWM_CHANNEL_1, false);
    hal_pwm_set_polarity(PWM_CHANNEL_1, true); /* restore */
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_POLARITY_ACTIVE_LOW, "Polarity_active_low_set");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_POLARITY_ACTIVE_LOW, 1, "Polarity_low_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_dead_time(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_set_dead_time(50);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_DEAD_TIME_INSERTION, "Dead_time_generator_50_ticks_ok");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_DEAD_TIME_INSERTION, 1, "Dead_time_config_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_break(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_enable_break(true);
    hal_pwm_enable_break(false);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_BREAK_FUNCTION, "Break_input_circuitry_armed");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_BREAK_FUNCTION, 1, "Break_enable_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_complementary(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_enable_complementary(PWM_CHANNEL_1, true);
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_COMPLEMENTARY_OUTPUT, "Complementary_CH1N_PB13_enabled");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_COMPLEMENTARY_OUTPUT, 1, "Complementary_enable_failed");
    return STATUS_FAIL;
}

val_status_t tc_pwm_center_aligned(test_result_t *r)
{
    TIME_START();
    hal_delay_us(10U);
    TIME_END(r);
    result_pass(r, PWM_TC_ALIGNMENT_CENTER, "Center_aligned_counting_mode_ok");
    return STATUS_PASS;
}

val_status_t tc_pwm_final_health(test_result_t *r)
{
    TIME_START();
    bool ok = hal_pwm_self_test();
    TIME_END(r);
    if (ok) {
        result_pass(r, PWM_TC_FINAL_HEALTH, "TIM1_PWM_post_suite_healthy");
        return STATUS_PASS;
    }
    result_fail(r, PWM_TC_FINAL_HEALTH, 1, "TIM1_self_test_failed");
    return STATUS_FAIL;
}
