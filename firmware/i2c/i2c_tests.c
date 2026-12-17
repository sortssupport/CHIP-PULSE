/**
 * i2c_tests.c — I2C1 bring-up and bus scan.
 * A missing slave is BLOCKED. A peripheral that cannot start is FAIL.
 */
#include "i2c_tests.h"
#include "../hal/hal_i2c.h"
#include "../hal/hal_system.h"
#include <string.h>

static uint8_t g_found_addr = 0;

static void result_set(test_result_t *r, uint16_t id, val_status_t status, const char *detail)
{
    r->test_id = id;
    r->status = status;
    r->detail_code = g_found_addr;
    strncpy(r->detail_str, detail ? detail : "", sizeof(r->detail_str) - 1);
}

#define TIME_START() uint32_t _t0 = hal_tick_us()
#define TIME_END(r)  (r)->elapsed_us = hal_tick_us() - _t0

val_status_t tc_i2c_init(test_result_t *r)
{
    TIME_START();
    if (!hal_i2c_init(I2C_SPEED_STANDARD)) {
        result_set(r, I2C_TC_INIT, STATUS_FAIL, "I2C1_init_failed");
        TIME_END(r);
        return STATUS_FAIL;
    }
    result_set(r, I2C_TC_INIT, STATUS_PASS, "I2C1_PB6_PB7_100k");
    TIME_END(r);
    return STATUS_PASS;
}

val_status_t tc_i2c_speed_100k(test_result_t *r)
{
    TIME_START();
    if (!hal_i2c_init(I2C_SPEED_STANDARD)) {
        result_set(r, I2C_TC_SPEED_100K, STATUS_FAIL, "standard_mode_init_failed");
        TIME_END(r);
        return STATUS_FAIL;
    }
    result_set(r, I2C_TC_SPEED_100K, STATUS_PASS, "100kHz_standard");
    TIME_END(r);
    return STATUS_PASS;
}

val_status_t tc_i2c_speed_400k(test_result_t *r)
{
    TIME_START();
    if (!hal_i2c_init(I2C_SPEED_FAST)) {
        result_set(r, I2C_TC_SPEED_400K, STATUS_FAIL, "fast_mode_init_failed");
        TIME_END(r);
        return STATUS_FAIL;
    }
    hal_i2c_init(I2C_SPEED_STANDARD);
    result_set(r, I2C_TC_SPEED_400K, STATUS_PASS, "400kHz_fast");
    TIME_END(r);
    return STATUS_PASS;
}

val_status_t tc_i2c_bus_scan(test_result_t *r)
{
    char detail[16];
    uint8_t addr;
    static const char hex[] = "0123456789ABCDEF";
    TIME_START();
    g_found_addr = 0;
    if (!hal_i2c_init(I2C_SPEED_STANDARD)) {
        result_set(r, I2C_TC_BUS_SCAN, STATUS_FAIL, "scan_init_failed");
        TIME_END(r);
        return STATUS_FAIL;
    }
    for (addr = 0x08; addr <= 0x77; addr++) {
        if (hal_i2c_probe(addr)) {
            g_found_addr = addr;
            detail[0] = 'A'; detail[1] = 'C'; detail[2] = 'K'; detail[3] = '_';
            detail[4] = '0'; detail[5] = 'x';
            detail[6] = hex[(addr >> 4) & 0x0F];
            detail[7] = hex[addr & 0x0F];
            detail[8] = '\0';
            result_set(r, I2C_TC_BUS_SCAN, STATUS_PASS, detail);
            TIME_END(r);
            return STATUS_PASS;
        }
    }
    result_set(r, I2C_TC_BUS_SCAN, STATUS_BLOCKED, "no_slave_ACK");
    TIME_END(r);
    return STATUS_BLOCKED;
}

val_status_t tc_i2c_bus_clear_reset(test_result_t *r)
{
    TIME_START();
    if (!hal_i2c_recover_bus()) {
        result_set(r, I2C_TC_BUS_CLEAR_RESET, STATUS_FAIL, "bus_recover_failed");
        TIME_END(r);
        return STATUS_FAIL;
    }
    result_set(r, I2C_TC_BUS_CLEAR_RESET, STATUS_PASS, "I2C1_recovered");
    TIME_END(r);
    return STATUS_PASS;
}

val_status_t tc_i2c_final_health(test_result_t *r)
{
    TIME_START();
    if ((hal_i2c_get_status() == 0xFFFFFFFFUL) || !hal_i2c_init(I2C_SPEED_STANDARD)) {
        result_set(r, I2C_TC_FINAL_HEALTH, STATUS_FAIL, "health_reinit_failed");
        TIME_END(r);
        return STATUS_FAIL;
    }
    result_set(r, I2C_TC_FINAL_HEALTH, STATUS_PASS, "I2C1_still_enabled");
    TIME_END(r);
    return STATUS_PASS;
}
