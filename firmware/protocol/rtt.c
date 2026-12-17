/**
 * rtt.c — Bare-metal SEGGER RTT SRAM ring buffer implementation
 */
#include "rtt.h"

#define RTT_UP_BUF_SIZE    1024U
#define RTT_DOWN_BUF_SIZE  256U

typedef struct {
    const char    *sName;
    char          *pBuffer;
    uint32_t       SizeOfBuffer;
    volatile uint32_t WrOff;
    volatile uint32_t RdOff;
    uint32_t       Flags;
} rtt_ring_buf_t;

typedef struct {
    char           acID[16];
    uint32_t       MaxNumUpBuffers;
    uint32_t       MaxNumDownBuffers;
    rtt_ring_buf_t aUp[1];
    rtt_ring_buf_t aDown[1];
} rtt_cb_t;

static char _rtt_up_buf[RTT_UP_BUF_SIZE];
static char _rtt_down_buf[RTT_DOWN_BUF_SIZE];
static rtt_cb_t _SEGGER_RTT;
static volatile bool _rtt_ready = false;

void rtt_init(void)
{
    if (_rtt_ready) {
        return;
    }

    _SEGGER_RTT.MaxNumUpBuffers   = 1U;
    _SEGGER_RTT.MaxNumDownBuffers = 1U;

    _SEGGER_RTT.aUp[0].sName        = "Terminal";
    _SEGGER_RTT.aUp[0].pBuffer      = _rtt_up_buf;
    _SEGGER_RTT.aUp[0].SizeOfBuffer = RTT_UP_BUF_SIZE;
    _SEGGER_RTT.aUp[0].WrOff        = 0U;
    _SEGGER_RTT.aUp[0].RdOff        = 0U;
    _SEGGER_RTT.aUp[0].Flags        = 0U;

    _SEGGER_RTT.aDown[0].sName        = "Terminal";
    _SEGGER_RTT.aDown[0].pBuffer      = _rtt_down_buf;
    _SEGGER_RTT.aDown[0].SizeOfBuffer = RTT_DOWN_BUF_SIZE;
    _SEGGER_RTT.aDown[0].WrOff        = 0U;
    _SEGGER_RTT.aDown[0].RdOff        = 0U;
    _SEGGER_RTT.aDown[0].Flags        = 0U;

    /* Populate "SEGGER RTT" magic signature character-by-character so only SRAM contains valid CB */
    const char sig[16] = {
        'S','E','G','G','E','R',' ','R','T','T','\0','\0','\0','\0','\0','\0'
    };
    for (uint32_t i = 0; i < 16U; i++) {
        _SEGGER_RTT.acID[i] = sig[i];
    }

    _rtt_ready = true;
}

void rtt_putc(uint8_t ch)
{
    if (!_rtt_ready) {
        return;
    }
    uint32_t wr   = _SEGGER_RTT.aUp[0].WrOff;
    uint32_t rd   = _SEGGER_RTT.aUp[0].RdOff;
    uint32_t next = (wr + 1U) % RTT_UP_BUF_SIZE;
    if (next == rd) {
        /* Overwrite/advance oldest byte in non-blocking mode so UART telemetry never stalls */
        _SEGGER_RTT.aUp[0].RdOff = (rd + 1U) % RTT_UP_BUF_SIZE;
    }
    _rtt_up_buf[wr] = (char)ch;
    _SEGGER_RTT.aUp[0].WrOff = next;
}

bool rtt_has_rx(void)
{
    if (!_rtt_ready) {
        return false;
    }
    return (_SEGGER_RTT.aDown[0].WrOff != _SEGGER_RTT.aDown[0].RdOff);
}

uint8_t rtt_getc(void)
{
    if (!_rtt_ready || !rtt_has_rx()) {
        return 0U;
    }
    uint32_t rd = _SEGGER_RTT.aDown[0].RdOff;
    uint8_t ch  = (uint8_t)_rtt_down_buf[rd % RTT_DOWN_BUF_SIZE];
    _SEGGER_RTT.aDown[0].RdOff = (rd + 1U) % RTT_DOWN_BUF_SIZE;
    return ch;
}

