/**
 * rtt.h — Minimal SEGGER RTT Control Block (UpBuffer[0] + DownBuffer[0]) in SRAM
 *
 * Allows 2-wire SWD probing (swd_debugger.read_rtt_console / write_rtt_console)
 * without requiring an external USB-UART bridge.
 */
#ifndef PROTOCOL_RTT_H
#define PROTOCOL_RTT_H

#include <stdint.h>
#include <stdbool.h>

void    rtt_init(void);
void    rtt_putc(uint8_t ch);
bool    rtt_has_rx(void);
uint8_t rtt_getc(void);

#endif /* PROTOCOL_RTT_H */

