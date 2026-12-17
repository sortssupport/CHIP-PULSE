/**
 * telemetry.c — Structured telemetry output implementation
 * Uses hal_telemetry_putc() to write directly to TELEMETRY_UART.
 */
#include "telemetry.h"
#include "crc16.h"
#include "rtt.h"
#include "../hal/hal_system.h"
#include <string.h>

/* ── Minimal printf-like helpers ─────────────────────────── */

static void tel_putc(char c)
{
    hal_telemetry_putc((uint8_t)c);
    rtt_putc((uint8_t)c);
}

static void tel_puts(const char *s)
{
    while (*s) tel_putc(*s++);
}

static void tel_put_uint(uint32_t v)
{
    char buf[12];
    int i = 10;
    buf[11] = '\0';
    if (v == 0) { tel_putc('0'); return; }
    while (v && i >= 0) {
        buf[i--] = (char)('0' + (v % 10));
        v /= 10;
    }
    tel_puts(&buf[i + 1]);
}

static void tel_put_float10(uint32_t num, uint32_t den)
{
    /* Outputs num/den with 1 decimal place, e.g. 968/10 → "96.8" */
    uint32_t whole = num / den;
    uint32_t frac  = ((num % den) * 10) / den;
    tel_put_uint(whole);
    tel_putc('.');
    tel_put_uint(frac);
}

static void tel_crlf(void)
{
    tel_putc('\r');
    tel_putc('\n');
}

/* ── Status string ───────────────────────────────────────── */

static const char *status_str(val_status_t s)
{
    switch (s) {
        case STATUS_PASS:        return "PASS";
        case STATUS_FAIL:        return "FAIL";
        case STATUS_TIMEOUT:     return "TIMEOUT";
        case STATUS_UNSUPPORTED: return "UNSUPPORTED";
        case STATUS_BLOCKED:     return "BLOCKED";
        case STATUS_SKIP:        return "SKIP";
        default:                 return "ERROR";
    }
}

/* ── Public API ──────────────────────────────────────────── */

void telemetry_init(void)
{
    rtt_init();
    hal_telemetry_init(TELEMETRY_BAUD);
}

void telemetry_boot(const char *mcu_name, uint32_t clock_hz,
                    uint32_t flash_kb, uint32_t ram_kb)
{
    tel_puts("[BOOT] VER=");
    tel_puts(VAL_FW_VERSION_STR);
    tel_puts(" MCU=");
    tel_puts(mcu_name);
    tel_puts(" CLOCK=");
    tel_put_uint(clock_hz / 1000000UL);
    tel_puts("MHz FLASH=");
    tel_put_uint(flash_kb);
    tel_puts("KB RAM=");
    tel_put_uint(ram_kb);
    tel_puts("KB");
    tel_crlf();
}

void telemetry_tc_start(const char *ip_name, uint16_t tc_id,
                        const char *tc_name)
{
    tel_puts("[TC_START] IP=");
    tel_puts(ip_name);
    tel_puts(" ID=");
    tel_puts(ip_name);
    tel_putc('-');
    /* Print 3-digit ID */
    if (tc_id < 10)  tel_putc('0');
    if (tc_id < 100) tel_putc('0');
    tel_put_uint(tc_id);
    tel_puts(" NAME=");
    tel_puts(tc_name);
    tel_crlf();
}

void telemetry_tc_result(const char *ip_name, const test_result_t *r)
{
    tel_puts("[TC_RESULT] IP=");
    tel_puts(ip_name);
    tel_puts(" ID=");
    tel_puts(ip_name);
    tel_putc('-');
    if (r->test_id < 10)  tel_putc('0');
    if (r->test_id < 100) tel_putc('0');
    tel_put_uint(r->test_id);
    tel_puts(" STATUS=");
    tel_puts(status_str(r->status));
    tel_puts(" ELAPSED=");
    tel_put_uint(r->elapsed_us);
    tel_puts("us");
    if (r->detail_str[0]) {
        tel_puts(" DETAIL=");
        tel_puts(r->detail_str);
    }
    if (r->detail_code) {
        tel_puts(" CODE=0x");
        /* hex print */
        uint32_t v = r->detail_code;
        char hex[9]; int hi = 7;
        hex[8] = '\0';
        while (hi >= 0) {
            uint8_t nibble = v & 0xFU;
            hex[hi--] = (nibble < 10) ? ('0' + nibble) : ('A' + nibble - 10);
            v >>= 4;
        }
        /* skip leading zeros */
        const char *p = hex;
        while (*p == '0' && *(p+1)) p++;
        tel_puts(p);
    }
    tel_crlf();
}

void telemetry_suite_done(const char *ip_name, const coverage_t *cov)
{
    /* Coverage % = (passed + unsupported) / total * 100, scaled ×10 */
    uint32_t cov_num = (uint32_t)(cov->passed + cov->unsupported) * 1000U;
    uint32_t cov_den = cov->total ? cov->total : 1U;

    tel_puts("[SUITE_DONE] IP=");
    tel_puts(ip_name);
    tel_puts(" TOTAL=");
    tel_put_uint(cov->total);
    tel_puts(" EXEC=");
    tel_put_uint(cov->executed);
    tel_puts(" PASS=");
    tel_put_uint(cov->passed);
    tel_puts(" FAIL=");
    tel_put_uint(cov->failed);
    tel_puts(" UNSUP=");
    tel_put_uint(cov->unsupported);
    tel_puts(" COVERAGE=");
    tel_put_float10(cov_num, cov_den * 10U);
    tel_puts("%");
    tel_crlf();
}

void telemetry_debug(const char *msg)
{
    tel_puts("[DBG] ");
    tel_puts(msg);
    tel_crlf();
}

void telemetry_send_raw(const char *msg)
{
    tel_puts(msg);
}

static char g_active_nonce[12] = {0};

static void tel_put_hex4(uint16_t v)
{
    static const char hex[] = "0123456789ABCDEF";
    tel_putc(hex[(v >> 12) & 0x0FU]);
    tel_putc(hex[(v >> 8)  & 0x0FU]);
    tel_putc(hex[(v >> 4)  & 0x0FU]);
    tel_putc(hex[v & 0x0FU]);
}

void telemetry_set_nonce_from_cmd(const char *cmd_line)
{
    g_active_nonce[0] = '\0';
    if (!cmd_line) return;
    const char *p = strstr(cmd_line, "NONCE=");
    if (!p) return;
    p += 6;
    size_t i = 0;
    while (p[i] && p[i] != ' ' && p[i] != '\r' && p[i] != '\n' && i < sizeof(g_active_nonce) - 1U) {
        g_active_nonce[i] = p[i];
        i++;
    }
    g_active_nonce[i] = '\0';
}

static size_t _append_str(char *dst, size_t pos, size_t max_len, const char *src)
{
    while (src && *src && pos + 1U < max_len) {
        dst[pos++] = *src++;
    }
    dst[pos] = '\0';
    return pos;
}

void telemetry_send_response(const char *cmd, const char *status_msg)
{
    char line_buf[160];
    size_t pos = 0;
    pos = _append_str(line_buf, pos, sizeof(line_buf), "[RESP] CMD=");
    pos = _append_str(line_buf, pos, sizeof(line_buf), cmd);
    pos = _append_str(line_buf, pos, sizeof(line_buf), " STATUS=");
    pos = _append_str(line_buf, pos, sizeof(line_buf), status_msg);
    if (g_active_nonce[0] != '\0') {
        pos = _append_str(line_buf, pos, sizeof(line_buf), " NONCE=");
        pos = _append_str(line_buf, pos, sizeof(line_buf), g_active_nonce);
    }

    uint16_t crc = crc16_buf((const uint8_t *)line_buf, pos);
    tel_puts(line_buf);
    tel_puts(" CRC16=0x");
    tel_put_hex4(crc);
    tel_crlf();
}

static char g_rx_cmd_buf[128];
static size_t g_rx_cmd_len = 0;

bool telemetry_check_command(char *out_buf, size_t max_len)
{
    while (hal_telemetry_has_rx() || rtt_has_rx()) {
        uint8_t c = hal_telemetry_has_rx() ? hal_telemetry_getc() : rtt_getc();
        if (c == '\r' || c == '\n') {
            if (g_rx_cmd_len > 0) {
                g_rx_cmd_buf[g_rx_cmd_len] = '\0';
                size_t copy_len = (g_rx_cmd_len < max_len - 1) ? g_rx_cmd_len : (max_len - 1);
                memcpy(out_buf, g_rx_cmd_buf, copy_len);
                out_buf[copy_len] = '\0';
                telemetry_set_nonce_from_cmd(out_buf);
                g_rx_cmd_len = 0;
                return true;
            }
        } else if (c >= 32 && c <= 126) {
            if (g_rx_cmd_len < sizeof(g_rx_cmd_buf) - 1) {
                g_rx_cmd_buf[g_rx_cmd_len++] = (char)c;
            }
        }
    }
    return false;
}

