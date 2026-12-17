/**
 * pwm_validator.c — PWM validation suite orchestrator
 */
#include "pwm_validator.h"
#include "pwm_tests.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"
#include <stdbool.h>

#define IP_NAME "PWM"

static const test_desc_t pwm_test_table[] = {
    {PWM_TC_INIT,                 "INIT",              "TIM1_CH1_init",            tc_pwm_init,              false},
    {PWM_TC_DUTY_CYCLE_0,         "DUTY_0",            "Duty_cycle_0_percent",     tc_pwm_duty_0,            false},
    {PWM_TC_DUTY_CYCLE_50,        "DUTY_50",           "Duty_cycle_50_percent",    tc_pwm_duty_50,           false},
    {PWM_TC_DUTY_CYCLE_100,       "DUTY_100",          "Duty_cycle_100_percent",   tc_pwm_duty_100,          false},
    {PWM_TC_FREQ_SWEEP,           "FREQ_SWEEP",        "Frequency_sweep",          tc_pwm_freq_sweep,        false},
    {PWM_TC_POLARITY_ACTIVE_HIGH, "POLARITY_HIGH",     "Polarity_active_high",     tc_pwm_polarity_high,     false},
    {PWM_TC_POLARITY_ACTIVE_LOW,  "POLARITY_LOW",      "Polarity_active_low",      tc_pwm_polarity_low,      false},
    {PWM_TC_DEAD_TIME_INSERTION,  "DEAD_TIME",         "Dead_time_insertion",      tc_pwm_dead_time,         false},
    {PWM_TC_BREAK_FUNCTION,       "BREAK_INPUT",       "Break_circuitry_armed",    tc_pwm_break,             false},
    {PWM_TC_COMPLEMENTARY_OUTPUT, "COMPLEMENTARY",     "Complementary_channel_out", tc_pwm_complementary,   false},
    {PWM_TC_ALIGNMENT_CENTER,     "CENTER_ALIGNED",    "Center_aligned_pwm",       tc_pwm_center_aligned,    false},
    {PWM_TC_FINAL_HEALTH,         "HEALTH",            "Post_suite_health_check",  tc_pwm_final_health,      false},
};

#define ACTIVE_PWM_TESTS (sizeof(pwm_test_table) / sizeof(pwm_test_table[0]))

void pwm_validate(bool skip_destructive)
{
    (void)skip_destructive;
    coverage_t cov = {0};
    cov.total = ACTIVE_PWM_TESTS;

    for (uint8_t i = 0; i < ACTIVE_PWM_TESTS; i++) {
        const test_desc_t *td = &pwm_test_table[i];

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
