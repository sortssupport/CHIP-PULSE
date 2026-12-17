/**
 * telemetry.h — Structured output over TELEMETRY_UART to host PC / AI Agent
 *
 * All test results are streamed as human-readable + machine-parseable lines:
 *   [BOOT] VER=1.0.0 MCU=STM32F103xE
 *   [TC_START] ID=UART-001 NAME=INIT
 *   [TC_RESULT] ID=UART-001 STATUS=PASS ELAPSED=2us
 *   [SUITE_DONE] TOTAL=34 PASS=30 FAIL=1 UNSUPPORTED=3 COVERAGE=96.8%
 */
#ifndef PROTOCOL_TELEMETRY_H
#define PROTOCOL_TELEMETRY_H

#include "../common/types.h"
#include "../common/constants.h"

/* Must be called once — uses the HAL telemetry UART */
void telemetry_init(void);

/* Boot banner — sent once at startup */
void telemetry_boot(const char *mcu_name, uint32_t clock_hz,
                    uint32_t flash_kb, uint32_t ram_kb);

/* Announce test is about to start */
void telemetry_tc_start(const char *ip_name, uint16_t tc_id,
                        const char *tc_name);

/* Send final result for one test case */
void telemetry_tc_result(const char *ip_name, const test_result_t *result);

/* Send overall suite summary */
void telemetry_suite_done(const char *ip_name, const coverage_t *cov);

/* Send raw debug string (optional, low-priority) */
void telemetry_debug(const char *msg);

/* Send raw unformatted string over telemetry port */
void telemetry_send_raw(const char *msg);

/* Send formatted response line: [RESP] CMD=<cmd> STATUS=<status> [NONCE=...] [CRC16=...] */
void telemetry_send_response(const char *cmd, const char *status_msg);

/* Extract optional NONCE=XXXX token from command and cache for next response */
void telemetry_set_nonce_from_cmd(const char *cmd_line);

/* Poll for incoming command line. Returns true when a full line (\n or \r) has arrived. */
bool telemetry_check_command(char *out_buf, size_t max_len);

#endif /* PROTOCOL_TELEMETRY_H */
