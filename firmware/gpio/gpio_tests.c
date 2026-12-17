/**
 * gpio_tests.c — Implementation of physical GPIO loopback validation
 * Jumper requirement: Connect MCU pin PB0 (Out) to PB1 (In) with a jumper wire.
 */
#include "gpio_tests.h"
#include "../targets/stm32f1/board_config.h"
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

/* ── GPIO-001: INIT ────────────────────────────────────────── */
val_status_t tc_gpio_init(test_result_t *r)
{
    TIME_START();
    /* Enable GPIOB clock */
    RCC_APB2ENR |= RCC_APB2ENR_IOPBEN;

    /* PB0: Output Push-Pull 50MHz (bits [3:0] = 0x3) */
    GPIOB_CRL &= ~(0xFU);
    GPIOB_CRL |= 0x3U;

    /* PB1: Input with Pull-Up/Pull-Down (bits [7:4] = 0x8) */
    GPIOB_CRL &= ~(0xFU << 4);
    GPIOB_CRL |= (0x8U << 4);

    /* Set Pull-Down on PB1 by writing 0 to ODR bit 1 */
    GPIOB_ODR &= ~(1U << 1);

    /* Initial state: PB0 Low */
    GPIOB_ODR &= ~(1U << 0);
    TIME_END(r);

    result_pass(r, GPIO_TC_INIT, "PB0_out_PB1_in_configured");
    return STATUS_PASS;
}

/* ── GPIO-002: OUTPUT LOW READ ─────────────────────────────── */
val_status_t tc_gpio_low_read(test_result_t *r)
{
    TIME_START();
    GPIOB_ODR &= ~(1U << 0); /* Output 0 */
    hal_delay_us(5U);

    uint32_t val = (GPIOB_IDR >> 1) & 1U;
    TIME_END(r);

    if (val == 0) {
        result_pass(r, GPIO_TC_LOW_WRITE, "PB0_low_read_PB1_low_OK");
        return STATUS_PASS;
    } else {
        result_fail(r, GPIO_TC_LOW_WRITE, val, "PB1_expected_low_got_high");
        return STATUS_FAIL;
    }
}

/* ── GPIO-003: OUTPUT HIGH READ ────────────────────────────── */
val_status_t tc_gpio_high_read(test_result_t *r)
{
    TIME_START();
    GPIOB_ODR |= (1U << 0); /* Output 1 */
    hal_delay_us(5U);

    uint32_t val = (GPIOB_IDR >> 1) & 1U;
    TIME_END(r);

    if (val == 1) {
        result_pass(r, GPIO_TC_HIGH_WRITE, "PB0_high_read_PB1_high_OK");
        return STATUS_PASS;
    } else {
        result_fail(r, GPIO_TC_HIGH_WRITE, val, "PB1_expected_high_got_low_check_jumper_PB0_PB1");
        return STATUS_FAIL;
    }
}

/* ── GPIO-004: SPEED TOGGLE FAST ───────────────────────────── */
val_status_t tc_gpio_toggle_fast(test_result_t *r)
{
    TIME_START();
    uint32_t errors = 0;
    for (uint32_t i = 0; i < 500; i++) {
        /* Drive High */
        GPIOB_ODR |= (1U << 0);
        hal_delay_us(1U);
        if (((GPIOB_IDR >> 1) & 1U) != 1U) errors++;

        /* Drive Low */
        GPIOB_ODR &= ~(1U << 0);
        hal_delay_us(1U);
        if (((GPIOB_IDR >> 1) & 1U) != 0U) errors++;
    }
    TIME_END(r);

    if (errors == 0) {
        result_pass(r, GPIO_TC_TOGGLE, "500_cycles_verified_zero_errors");
        return STATUS_PASS;
    } else {
        result_fail(r, GPIO_TC_TOGGLE, errors, "toggle_edge_mismatches");
        return STATUS_FAIL;
    }
}

/* ── GPIO-005: PULL-DOWN RESISTOR VERIFY ───────────────────── */
val_status_t tc_gpio_pulldown(test_result_t *r)
{
    TIME_START();
    /* Float PB0 (Input floating 0x4) */
    GPIOB_CRL &= ~(0xFU);
    GPIOB_CRL |= 0x4U;
    hal_delay_us(10U);

    /* With PB0 floating, PB1 internal pull-down should hold PB1 Low */
    uint32_t val = (GPIOB_IDR >> 1) & 1U;

    /* Restore PB0 as Output push-pull 50MHz (0x3) */
    GPIOB_CRL &= ~(0xFU);
    GPIOB_CRL |= 0x3U;
    GPIOB_ODR &= ~(1U << 0);
    TIME_END(r);

    if (val == 0) {
        result_pass(r, GPIO_TC_PULLDOWN, "internal_pulldown_verified");
        return STATUS_PASS;
    } else {
        result_fail(r, GPIO_TC_PULLDOWN, val, "floating_line_not_pulled_down");
        return STATUS_FAIL;
    }
}
