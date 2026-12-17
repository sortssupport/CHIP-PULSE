/**
 * types.h — Universal MCU Validation Framework
 * Common type definitions for all targets.
 */
#ifndef VALIDATOR_TYPES_H
#define VALIDATOR_TYPES_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* ── Status codes ─────────────────────────────────────────── */
typedef enum {
    STATUS_OK          = 0,
    STATUS_PASS        = 0,
    STATUS_FAIL        = 1,
    STATUS_TIMEOUT     = 2,
    STATUS_ERROR       = 3,
    STATUS_UNSUPPORTED = 4,
    STATUS_BLOCKED     = 5,
    STATUS_SKIP        = 6
} val_status_t;

/* ── Test result record ───────────────────────────────────── */
typedef struct {
    uint16_t     test_id;        /* e.g. 1 for UART-001 */
    val_status_t status;
    uint32_t     elapsed_us;     /* execution time in microseconds */
    uint32_t     detail_code;    /* extra info: register value, byte count, etc. */
    char         detail_str[48]; /* short human-readable detail */
} test_result_t;

/* ── Test descriptor ──────────────────────────────────────── */
typedef val_status_t (*test_fn_t)(test_result_t *out);

typedef struct {
    uint16_t    id;
    const char *name;
    const char *description;
    test_fn_t   fn;
    bool        is_destructive; /* skipped in smoke mode */
} test_desc_t;

/* ── Coverage counters ────────────────────────────────────── */
typedef struct {
    uint16_t total;
    uint16_t executed;
    uint16_t passed;
    uint16_t failed;
    uint16_t unsupported;
    uint16_t skipped;
} coverage_t;

#endif /* VALIDATOR_TYPES_H */
