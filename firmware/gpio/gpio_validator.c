/**
 * gpio_validator.c — GPIO validation suite orchestrator
 * Registers GPIO loopback tests, executes them, streams telemetry to UART1.
 */
#include "gpio_validator.h"
#include "gpio_tests.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"
#include <stdbool.h>

#define IP_NAME "GPIO"

static const test_desc_t gpio_test_table[] = {
    {GPIO_TC_INIT,        "INIT",        "PB0_out_PB1_in_init",       tc_gpio_init,        false},
    {GPIO_TC_LOW_WRITE,   "LOW_READ",    "Output_low_readback",       tc_gpio_low_read,    false},
    {GPIO_TC_HIGH_WRITE,  "HIGH_READ",   "Output_high_readback",      tc_gpio_high_read,   false},
    {GPIO_TC_TOGGLE,      "FAST_TOGGLE", "500_fast_edge_toggles",     tc_gpio_toggle_fast, false},
    {GPIO_TC_PULLDOWN,    "PULLDOWN",    "Internal_pulldown_verify",  tc_gpio_pulldown,    false},
};

#define ACTIVE_GPIO_TESTS (sizeof(gpio_test_table) / sizeof(gpio_test_table[0]))

void gpio_validate(bool skip_destructive)
{
    (void)skip_destructive;
    coverage_t cov = {0};
    cov.total = ACTIVE_GPIO_TESTS;

    for (uint8_t i = 0; i < ACTIVE_GPIO_TESTS; i++) {
        const test_desc_t *td = &gpio_test_table[i];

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
