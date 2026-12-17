/**
 * gpio_tests.h — Declarations for GPIO physical loopback validation
 * Jumper requirement: Connect MCU pin PB0 (Out) to PB1 (In) with a jumper wire.
 */
#ifndef GPIO_TESTS_H
#define GPIO_TESTS_H

#include <stdint.h>
#include <stdbool.h>
#include "../core/test_runner.h"
#include "../common/constants.h"

val_status_t tc_gpio_init(test_result_t *r);
val_status_t tc_gpio_low_read(test_result_t *r);
val_status_t tc_gpio_high_read(test_result_t *r);
val_status_t tc_gpio_toggle_fast(test_result_t *r);
val_status_t tc_gpio_pulldown(test_result_t *r);

#endif /* GPIO_TESTS_H */
