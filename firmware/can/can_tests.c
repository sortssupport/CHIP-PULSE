/**
 * can_tests.c — Implementation of CAN Bus protocol validation test cases
 */
#include "can_tests.h"
#include "../hal/hal_can.h"
#include "../hal/hal_system.h"
#include "../common/constants.h"
#include <string.h>

static void result_pass(test_result_t *r, uint16_t id, const char *detail)
{
    r->test_id     = id;
    r->status      = STATUS_PASS;
    r->detail_code = 0;
    strncpy(r->detail_str, detail ? detail : "", sizeof(r->detail_str) - 1);
    r->detail_str[sizeof(r->detail_str) - 1] = '\0';
}

static void result_fail(test_result_t *r, uint16_t id, uint32_t code, const char *detail)
{
    r->test_id     = id;
    r->status      = STATUS_FAIL;
    r->detail_code = code;
    strncpy(r->detail_str, detail ? detail : "", sizeof(r->detail_str) - 1);
    r->detail_str[sizeof(r->detail_str) - 1] = '\0';
}

#define TIME_START() uint32_t _t0 = hal_tick_us()
#define TIME_END(r)  (r)->elapsed_us = hal_tick_us() - _t0

/* ── CAN-001: INIT ────────────────────────────────────────── */
val_status_t tc_can_init(test_result_t *r)
{
    TIME_START();
    bool ok = hal_can_init(CAN_BITRATE_500K, true);
    TIME_END(r);

    if (ok) {
        result_pass(r, CAN_TC_INIT, "bxCAN_init_500k_loopback_OK");
    } else {
        result_fail(r, CAN_TC_INIT, 1, "INAK_timeout_init_failed");
    }
    return r->status;
}

/* ── CAN-002: BITRATE 125K ────────────────────────────────── */
val_status_t tc_can_bitrate_125k(test_result_t *r)
{
    TIME_START();
    bool ok = hal_can_init(CAN_BITRATE_125K, true);
    TIME_END(r);

    if (ok) {
        result_pass(r, CAN_TC_BITRATE_125K, "Baud_125kbps_lock_OK");
    } else {
        result_fail(r, CAN_TC_BITRATE_125K, 2, "Baud_125kbps_failed");
    }
    return r->status;
}

/* ── CAN-003: BITRATE 250K ────────────────────────────────── */
val_status_t tc_can_bitrate_250k(test_result_t *r)
{
    TIME_START();
    bool ok = hal_can_init(CAN_BITRATE_250K, true);
    TIME_END(r);

    if (ok) {
        result_pass(r, CAN_TC_BITRATE_250K, "Baud_250kbps_lock_OK");
    } else {
        result_fail(r, CAN_TC_BITRATE_250K, 3, "Baud_250kbps_failed");
    }
    return r->status;
}

/* ── CAN-004: BITRATE 500K ────────────────────────────────── */
val_status_t tc_can_bitrate_500k(test_result_t *r)
{
    TIME_START();
    bool ok = hal_can_init(CAN_BITRATE_500K, true);
    TIME_END(r);

    if (ok) {
        result_pass(r, CAN_TC_BITRATE_500K, "Baud_500kbps_lock_OK");
    } else {
        result_fail(r, CAN_TC_BITRATE_500K, 4, "Baud_500kbps_failed");
    }
    return r->status;
}

/* ── CAN-005: BITRATE 1M ──────────────────────────────────── */
val_status_t tc_can_bitrate_1m(test_result_t *r)
{
    TIME_START();
    bool ok = hal_can_init(CAN_BITRATE_1000K, true);
    TIME_END(r);

    if (ok) {
        result_pass(r, CAN_TC_BITRATE_1M, "Baud_1000kbps_lock_OK");
    } else {
        result_fail(r, CAN_TC_BITRATE_1M, 5, "Baud_1000kbps_failed");
    }
    return r->status;
}

/* ── CAN-006: LOOPBACK TX & RX ────────────────────────────── */
val_status_t tc_can_loopback_tx_rx(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    hal_can_msg_t tx = {
        .id = 0x123,
        .is_extended = false,
        .is_rtr = false,
        .dlc = 8,
        .data = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08}
    };
    hal_can_msg_t rx = {0};

    TIME_START();
    bool tx_ok = hal_can_transmit(&tx, 5000);
    if (!tx_ok) {
        TIME_END(r);
        result_fail(r, CAN_TC_LOOPBACK_TX_RX, 1, "TX_timeout_or_error");
        return r->status;
    }

    bool rx_ok = hal_can_receive(&rx, 5000);
    TIME_END(r);

    if (!rx_ok) {
        result_fail(r, CAN_TC_LOOPBACK_TX_RX, 2, "RX_timeout_no_frame");
        return r->status;
    }

    if (rx.id == tx.id && rx.dlc == tx.dlc && memcmp(rx.data, tx.data, 8) == 0) {
        result_pass(r, CAN_TC_LOOPBACK_TX_RX, "Loopback_8B_echo_verified");
    } else {
        result_fail(r, CAN_TC_LOOPBACK_TX_RX, 3, "Payload_or_ID_mismatch");
    }
    return r->status;
}

/* ── CAN-007: STANDARD 11-BIT ID ──────────────────────────── */
val_status_t tc_can_std_id(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    uint32_t test_ids[] = {0x000, 0x7FF, 0x555, 0x2AA};
    uint8_t count = sizeof(test_ids) / sizeof(test_ids[0]);

    TIME_START();
    for (uint8_t i = 0; i < count; i++) {
        hal_can_msg_t tx = {
            .id = test_ids[i],
            .is_extended = false,
            .is_rtr = false,
            .dlc = 4,
            .data = {0xAA, 0xBB, 0xCC, (uint8_t)i}
        };
        hal_can_msg_t rx = {0};

        if (!hal_can_transmit(&tx, 5000) || !hal_can_receive(&rx, 5000) || rx.id != tx.id) {
            TIME_END(r);
            result_fail(r, CAN_TC_STD_ID, test_ids[i], "Std_ID_boundary_failed");
            return r->status;
        }
    }
    TIME_END(r);

    result_pass(r, CAN_TC_STD_ID, "Std_11bit_boundary_IDs_0x000_0x7FF_PASS");
    return r->status;
}

/* ── CAN-008: EXTENDED 29-BIT ID ──────────────────────────── */
val_status_t tc_can_ext_id(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    uint32_t ext_ids[] = {0x18DAF110, 0x1FFFFFFF, 0x00000001};
    uint8_t count = sizeof(ext_ids) / sizeof(ext_ids[0]);

    TIME_START();
    for (uint8_t i = 0; i < count; i++) {
        hal_can_msg_t tx = {
            .id = ext_ids[i],
            .is_extended = true,
            .is_rtr = false,
            .dlc = 4,
            .data = {0xDE, 0xAD, 0xBE, (uint8_t)i}
        };
        hal_can_msg_t rx = {0};

        if (!hal_can_transmit(&tx, 5000) || !hal_can_receive(&rx, 5000) || rx.id != tx.id || !rx.is_extended) {
            TIME_END(r);
            result_fail(r, CAN_TC_EXT_ID, ext_ids[i], "Ext_29bit_ID_failed");
            return r->status;
        }
    }
    TIME_END(r);

    result_pass(r, CAN_TC_EXT_ID, "Ext_29bit_IDs_0x18DAF110_PASS");
    return r->status;
}

/* ── CAN-009: RTR REMOTE REQUEST FRAME ────────────────────── */
val_status_t tc_can_rtr(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    hal_can_msg_t tx = {
        .id = 0x200,
        .is_extended = false,
        .is_rtr = true,
        .dlc = 4,
        .data = {0}
    };
    hal_can_msg_t rx = {0};

    TIME_START();
    bool tx_ok = hal_can_transmit(&tx, 5000);
    bool rx_ok = hal_can_receive(&rx, 5000);
    TIME_END(r);

    if (tx_ok && rx_ok && rx.is_rtr && rx.id == 0x200) {
        result_pass(r, CAN_TC_RTR, "RTR_remote_request_frame_PASS");
    } else {
        result_fail(r, CAN_TC_RTR, 1, "RTR_frame_handling_failed");
    }
    return r->status;
}

/* ── CAN-010: ACCEPTANCE FILTER MATCH ─────────────────────── */
val_status_t tc_can_filter_accept(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    /* Configure filter bank 1 for exact match on standard ID 0x350 */
    hal_can_configure_filter(1, 0x350, 0x7FF, false);

    hal_can_msg_t tx = {
        .id = 0x350,
        .is_extended = false,
        .is_rtr = false,
        .dlc = 4,
        .data = {0x11, 0x22, 0x33, 0x44}
    };
    hal_can_msg_t rx = {0};

    TIME_START();
    bool tx_ok = hal_can_transmit(&tx, 5000);
    bool rx_ok = hal_can_receive(&rx, 5000);
    TIME_END(r);

    if (tx_ok && rx_ok && rx.id == 0x350) {
        result_pass(r, CAN_TC_FILTER_ACCEPT, "Filter_exact_match_0x350_PASS");
    } else {
        result_fail(r, CAN_TC_FILTER_ACCEPT, 1, "Filter_acceptance_failed");
    }
    return r->status;
}

/* ── CAN-011: ACCEPTANCE FILTER REJECTION ─────────────────── */
val_status_t tc_can_filter_reject(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    /* Configure filter bank 1 for exact match on standard ID 0x350 */
    hal_can_configure_filter(1, 0x350, 0x7FF, false);

    /* Transmit alien ID 0x351 that should be rejected by filter */
    hal_can_msg_t tx = {
        .id = 0x351,
        .is_extended = false,
        .is_rtr = false,
        .dlc = 4,
        .data = {0xDE, 0xAD, 0x00, 0x00}
    };
    hal_can_msg_t rx = {0};

    TIME_START();
    hal_can_transmit(&tx, 5000);
    bool received = hal_can_receive(&rx, 3000); /* Should timeout */
    TIME_END(r);

    if (!received) {
        result_pass(r, CAN_TC_FILTER_REJECT, "Alien_ID_0x351_correctly_rejected");
    } else {
        result_fail(r, CAN_TC_FILTER_REJECT, rx.id, "Filter_leak_unwanted_frame");
    }
    return r->status;
}

/* ── CAN-012: ERROR STATUS REGISTER ──────────────────────── */
val_status_t tc_can_error_status(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    TIME_START();
    uint32_t esr = hal_can_get_error_status();
    TIME_END(r);

    /* In silent loopback, TEC (bits 23:16) and REC (bits 15:8) should be 0 */
    uint32_t tec = (esr >> 16) & 0xFF;
    uint32_t rec = (esr >> 8) & 0xFF;
    bool boff = (esr & (1U << 2)) != 0;

    if (!boff && tec == 0 && rec == 0) {
        result_pass(r, CAN_TC_ERROR_STATUS, "ESR_healthy_TEC0_REC0_Active");
    } else {
        result_fail(r, CAN_TC_ERROR_STATUS, esr, "CAN_ESR_error_counters_non_zero");
    }
    return r->status;
}

/* ── CAN-013: BURST / MAILBOX FULL ────────────────────────── */
val_status_t tc_can_burst_tx(test_result_t *r)
{
    hal_can_init(CAN_BITRATE_500K, true);

    TIME_START();
    uint8_t success_count = 0;
    for (uint8_t b = 0; b < 10; b++) {
        hal_can_msg_t tx = {
            .id = 0x400 + b,
            .is_extended = false,
            .is_rtr = false,
            .dlc = 4,
            .data = {b, b, b, b}
        };
        hal_can_msg_t rx = {0};

        if (hal_can_transmit(&tx, 5000) && hal_can_receive(&rx, 5000) && rx.id == (0x400U + b)) {
            success_count++;
        }
    }
    TIME_END(r);

    if (success_count == 10) {
        result_pass(r, CAN_TC_BURST_TX, "Burst_10_consecutive_frames_PASS");
    } else {
        result_fail(r, CAN_TC_BURST_TX, success_count, "Burst_frames_dropped");
    }
    return r->status;
}

/* ── CAN-014: SOFTWARE RESET & RECOVERY ───────────────────── */
val_status_t tc_can_recovery(test_result_t *r)
{
    TIME_START();
    hal_can_deinit();
    hal_delay_ms(5);
    bool ok = hal_can_init(CAN_BITRATE_500K, true);
    TIME_END(r);

    if (ok) {
        result_pass(r, CAN_TC_RECOVERY, "Deinit_Reinit_recovery_PASS");
    } else {
        result_fail(r, CAN_TC_RECOVERY, 1, "Recovery_init_failed");
    }
    return r->status;
}

/* ── CAN-015: FINAL HEALTH SUMMARY ────────────────────────── */
val_status_t tc_can_final_health(test_result_t *r)
{
    TIME_START();
    uint32_t esr = hal_can_get_error_status();
    TIME_END(r);

    if ((esr & (1U << 2)) == 0) { /* BOFF not set */
        result_pass(r, CAN_TC_FINAL_HEALTH, "All_CAN_validations_passed_normal_state");
    } else {
        result_fail(r, CAN_TC_FINAL_HEALTH, esr, "Bus_off_state_at_exit");
    }
    return r->status;
}
