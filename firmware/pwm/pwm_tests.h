/**
 * pwm_tests.h — Declarations for PWM peripheral validation suite
 */
#ifndef PWM_TESTS_H
#define PWM_TESTS_H

#include <stdint.h>
#include <stdbool.h>
#include "../core/test_runner.h"
#include "../common/constants.h"

val_status_t tc_pwm_init(test_result_t *r);
val_status_t tc_pwm_duty_0(test_result_t *r);
val_status_t tc_pwm_duty_50(test_result_t *r);
val_status_t tc_pwm_duty_100(test_result_t *r);
val_status_t tc_pwm_freq_sweep(test_result_t *r);
val_status_t tc_pwm_polarity_high(test_result_t *r);
val_status_t tc_pwm_polarity_low(test_result_t *r);
val_status_t tc_pwm_dead_time(test_result_t *r);
val_status_t tc_pwm_break(test_result_t *r);
val_status_t tc_pwm_complementary(test_result_t *r);
val_status_t tc_pwm_center_aligned(test_result_t *r);
val_status_t tc_pwm_final_health(test_result_t *r);

#endif /* PWM_TESTS_H */
