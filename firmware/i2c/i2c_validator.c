/**
 * i2c_validator.c — I2C validation suite orchestrator
 */
#include "i2c_validator.h"
#include "i2c_tests.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"
#include <stdbool.h>

#define IP_NAME "I2C"

static const test_desc_t i2c_test_table[] = {
    {I2C_TC_INIT,            "INIT",       "I2C1_100k_init",        tc_i2c_init,            false},
    {I2C_TC_SPEED_100K,      "SPEED_100K", "Standard_mode_100kHz",  tc_i2c_speed_100k,      false},
    {I2C_TC_SPEED_400K,      "SPEED_400K", "Fast_mode_400kHz",      tc_i2c_speed_400k,      false},
    {I2C_TC_BUS_SCAN,        "BUS_SCAN",   "7bit_address_scan",     tc_i2c_bus_scan,        false},
    {I2C_TC_BUS_CLEAR_RESET, "BUS_CLEAR",  "Software_reset_recover", tc_i2c_bus_clear_reset, false},
    {I2C_TC_FINAL_HEALTH,    "HEALTH",     "Post_suite_health",     tc_i2c_final_health,    false},
};

#define ACTIVE_I2C_TESTS (sizeof(i2c_test_table) / sizeof(i2c_test_table[0]))

void i2c_validate(bool skip_destructive)
{
    (void)skip_destructive;
    coverage_t cov = {0};
    cov.total = ACTIVE_I2C_TESTS;

    for (uint8_t i = 0; i < ACTIVE_I2C_TESTS; i++) {
        const test_desc_t *td = &i2c_test_table[i];
        test_result_t result = {0};

        telemetry_tc_start(IP_NAME, td->id, td->name);
        result.test_id = td->id;
        td->fn(&result);
        cov.executed++;

        switch (result.status) {
            case STATUS_PASS:        cov.passed++;      break;
            case STATUS_FAIL:        cov.failed++;      break;
            case STATUS_BLOCKED:     cov.skipped++;     break;
            case STATUS_UNSUPPORTED: cov.unsupported++; break;
            default:                 cov.failed++;      break;
        }
        telemetry_tc_result(IP_NAME, &result);
    }
    telemetry_suite_done(IP_NAME, &cov);
}
