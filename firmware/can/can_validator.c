/**
 * can_validator.c — CAN validation suite orchestrator
 * Registers CAN loopback tests, executes them, and streams telemetry to UART1.
 */
#include "can_validator.h"
#include "can_tests.h"
#include "../protocol/telemetry.h"
#include "../common/constants.h"
#include <stdbool.h>

#define IP_NAME "CAN"

static const test_desc_t can_test_table[] = {
    {CAN_TC_INIT,           "INIT",           "bxCAN_Init_500kbps_Loopback",   tc_can_init,           false},
    {CAN_TC_BITRATE_125K,   "BITRATE_125K",   "Bitrate_125kbps_Prescaler_16",  tc_can_bitrate_125k,   false},
    {CAN_TC_BITRATE_250K,   "BITRATE_250K",   "Bitrate_250kbps_Prescaler_8",   tc_can_bitrate_250k,   false},
    {CAN_TC_BITRATE_500K,   "BITRATE_500K",   "Bitrate_500kbps_Prescaler_4",   tc_can_bitrate_500k,   false},
    {CAN_TC_BITRATE_1M,     "BITRATE_1M",     "Bitrate_1000kbps_Prescaler_2",  tc_can_bitrate_1m,     false},
    {CAN_TC_LOOPBACK_TX_RX, "LOOPBACK_ECHO",  "Payload_8B_Loopback_Echo",      tc_can_loopback_tx_rx, false},
    {CAN_TC_STD_ID,         "STD_11BIT_ID",   "Standard_11bit_Boundary_IDs",   tc_can_std_id,         false},
    {CAN_TC_EXT_ID,         "EXT_29BIT_ID",   "Extended_29bit_IDE_Assertion",  tc_can_ext_id,         false},
    {CAN_TC_RTR,            "RTR_FRAME",      "Remote_Transmission_Request",   tc_can_rtr,            false},
    {CAN_TC_FILTER_ACCEPT,  "FILTER_MATCH",   "Bank1_Exact_ID_Acceptance",     tc_can_filter_accept,  false},
    {CAN_TC_FILTER_REJECT,  "FILTER_REJECT",  "Bank1_Mismatched_ID_Rejection", tc_can_filter_reject,  false},
    {CAN_TC_ERROR_STATUS,   "ERROR_COUNTERS", "ESR_TEC_REC_Error_Passive_0",   tc_can_error_status,   false},
    {CAN_TC_BURST_TX,       "BURST_FLOOD",    "Burst_Mailbox_Saturation_10x",  tc_can_burst_tx,       false},
    {CAN_TC_RECOVERY,       "RESET_RECOVERY", "MCR_Reset_and_Reinit_Recovery", tc_can_recovery,       false},
    {CAN_TC_FINAL_HEALTH,   "FINAL_HEALTH",   "No_Bus_Off_Normal_Operating",   tc_can_final_health,   false},
};

#define ACTIVE_CAN_TESTS (sizeof(can_test_table) / sizeof(can_test_table[0]))

void can_validate(bool skip_destructive)
{
    (void)skip_destructive;
    coverage_t cov = {0};
    cov.total = ACTIVE_CAN_TESTS;

    for (uint8_t i = 0; i < ACTIVE_CAN_TESTS; i++) {
        const test_desc_t *td = &can_test_table[i];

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
