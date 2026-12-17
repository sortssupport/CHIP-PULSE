/**
 * can_tests.h — Declarations for CAN Bus protocol validation suite
 */
#ifndef CAN_TESTS_H
#define CAN_TESTS_H

#include <stdint.h>
#include <stdbool.h>
#include "../core/test_runner.h"
#include "../common/constants.h"

val_status_t tc_can_init(test_result_t *r);
val_status_t tc_can_bitrate_125k(test_result_t *r);
val_status_t tc_can_bitrate_250k(test_result_t *r);
val_status_t tc_can_bitrate_500k(test_result_t *r);
val_status_t tc_can_bitrate_1m(test_result_t *r);
val_status_t tc_can_loopback_tx_rx(test_result_t *r);
val_status_t tc_can_std_id(test_result_t *r);
val_status_t tc_can_ext_id(test_result_t *r);
val_status_t tc_can_rtr(test_result_t *r);
val_status_t tc_can_filter_accept(test_result_t *r);
val_status_t tc_can_filter_reject(test_result_t *r);
val_status_t tc_can_error_status(test_result_t *r);
val_status_t tc_can_burst_tx(test_result_t *r);
val_status_t tc_can_recovery(test_result_t *r);
val_status_t tc_can_final_health(test_result_t *r);

#endif /* CAN_TESTS_H */
