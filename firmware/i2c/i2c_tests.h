/**
 * i2c_tests.h — I2C1 (PB6 SCL, PB7 SDA) validation on STM32F103
 */
#ifndef I2C_TESTS_H
#define I2C_TESTS_H

#include <stdint.h>
#include <stdbool.h>
#include "../core/test_runner.h"
#include "../common/constants.h"

val_status_t tc_i2c_init(test_result_t *r);
val_status_t tc_i2c_speed_100k(test_result_t *r);
val_status_t tc_i2c_speed_400k(test_result_t *r);
val_status_t tc_i2c_bus_scan(test_result_t *r);
val_status_t tc_i2c_bus_clear_reset(test_result_t *r);
val_status_t tc_i2c_final_health(test_result_t *r);

#endif /* I2C_TESTS_H */
