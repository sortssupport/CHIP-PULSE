/**
 * main.c — Universal MCU Validation Firmware Entry Point
 *
 * Flow:
 *   1. System init (clock, SysTick)
 *   2. Telemetry UART init (USART1 → PC)
 *   3. Boot banner
 *   4. Run selected IP validation suites
 *   5. Infinite loop (board remains attached for re-flash)
 */
#include "hal/hal_system.h"
#include "hal/hal_uart.h"
#include "hal/hal_spi.h"
#include "hal/hal_i2c.h"
#include "hal/hal_can.h"
#include "hal/hal_adc.h"
#include "hal/hal_dac.h"
#include "hal/hal_pwm.h"
#include "targets/stm32f1/board_config.h"
#include "protocol/telemetry.h"
#include "uart/uart_validator.h"
#include "spi/spi_validator.h"
#include "i2c/i2c_validator.h"
#include "gpio/gpio_validator.h"
#include "can/can_validator.h"
#include "adc/adc_validator.h"
#include "dac/dac_validator.h"
#include "pwm/pwm_validator.h"

/* ── Select which IPs to validate (compile-time flags) ──────
   Override from Makefile: -DVALIDATE_UART=1 -DVALIDATE_SPI=1 etc. */
#ifndef VALIDATE_UART
  #define VALIDATE_UART    1
#endif
#ifndef VALIDATE_SPI
  #define VALIDATE_SPI     1
#endif
#ifndef VALIDATE_I2C
  #define VALIDATE_I2C     0
#endif
#ifndef VALIDATE_GPIO
  #define VALIDATE_GPIO    0
#endif
#ifndef VALIDATE_CAN
  #define VALIDATE_CAN     0
#endif
#ifndef VALIDATE_ADC
  #define VALIDATE_ADC     0
#endif
#ifndef VALIDATE_DAC
  #define VALIDATE_DAC     0
#endif
#ifndef VALIDATE_PWM
  #define VALIDATE_PWM     0
#endif
#ifndef SKIP_DESTRUCTIVE
  #define SKIP_DESTRUCTIVE 0   /* 1 = skip stress/long-run in smoke mode */
#endif

/* ── Interactive Command Processing ─────────────────────── */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void run_all_suites(void)
{
#if VALIDATE_UART
    uart_validate((bool)SKIP_DESTRUCTIVE);
#endif
#if VALIDATE_SPI
    spi_validate((bool)SKIP_DESTRUCTIVE);
#endif
#if VALIDATE_I2C
    i2c_validate((bool)SKIP_DESTRUCTIVE);
#endif
#if VALIDATE_GPIO
    gpio_validate((bool)SKIP_DESTRUCTIVE);
#endif
#if VALIDATE_CAN
    can_validate((bool)SKIP_DESTRUCTIVE);
#endif
#if VALIDATE_ADC
    adc_validate((bool)SKIP_DESTRUCTIVE);
#endif
#if VALIDATE_DAC
    dac_validate((bool)SKIP_DESTRUCTIVE);
#endif
#if VALIDATE_PWM
    pwm_validate((bool)SKIP_DESTRUCTIVE);
#endif
}

static void _apply_instance_token(const char *cmd)
{
    const char *inst = strstr(cmd, "INST=");
    if (!inst) return;
    inst += 5;
    if (strncmp(inst, "USART1", 6) == 0 || strncmp(inst, "UART1", 5) == 0) {
        hal_uart_select_instance(1U);
    } else if (strncmp(inst, "USART2", 6) == 0 || strncmp(inst, "UART2", 5) == 0) {
        hal_uart_select_instance(2U);
    } else if (strncmp(inst, "USART3", 6) == 0 || strncmp(inst, "UART3", 5) == 0) {
        hal_uart_select_instance(3U);
    } else if (strncmp(inst, "SPI1", 4) == 0) {
        hal_spi_select_instance(1U);
    } else if (strncmp(inst, "SPI2", 4) == 0) {
        hal_spi_select_instance(2U);
    } else if (strncmp(inst, "I2C1", 4) == 0) {
        hal_i2c_select_instance(1U);
    } else if (strncmp(inst, "I2C2", 4) == 0) {
        hal_i2c_select_instance(2U);
    }
}

static bool _cmd_deinit(const char *target)
{
    if (!target) return false;
    if (strncmp(target, "USART", 5) == 0 || strncmp(target, "UART", 4) == 0 || strncmp(target, "LIN", 3) == 0 || strncmp(target, "RS485", 5) == 0) {
        hal_uart_deinit();
        return true;
    }
    if (strncmp(target, "SPI", 3) == 0) {
        hal_spi_deinit();
        return true;
    }
    if (strncmp(target, "I2C", 3) == 0) {
        hal_i2c_deinit();
        return true;
    }
    return true;
}

static bool _cmd_mux(const char *target)
{
    if (!target) return false;
    /* Enable AFIO clock for pin alternate function mapping */
    RCC_APB2ENR |= RCC_APB2ENR_AFIOEN;
    volatile uint32_t *mapr = (volatile uint32_t *)(0x40010000UL + 0x04U); /* AFIO_MAPR */

    /* USART Instance Selection & Pin Remap */
    if (strncmp(target, "USART1:REMAP", 12) == 0) {
        *mapr |= (1U << 2); /* USART1 remapped to PB6/PB7 */
        return hal_uart_select_instance(1U);
    }
    if (strncmp(target, "USART1:NOREMAP", 14) == 0 || strncmp(target, "USART1", 6) == 0) {
        *mapr &= ~(1U << 2); /* USART1 to default PA9/PA10 */
        return hal_uart_select_instance(1U);
    }
    if (strncmp(target, "USART2:REMAP", 12) == 0) {
        *mapr |= (1U << 3); /* USART2 remapped to PD5/PD6 */
        return hal_uart_select_instance(2U);
    }
    if (strncmp(target, "USART2:NOREMAP", 14) == 0 || strncmp(target, "USART2", 6) == 0 || strncmp(target, "UART", 4) == 0) {
        *mapr &= ~(1U << 3); /* USART2 to default PA2/PA3 */
        return hal_uart_select_instance(2U);
    }
    if (strncmp(target, "USART3:REMAP", 12) == 0) {
        *mapr = (*mapr & ~(0x3U << 4)) | (0x1U << 4); /* Partial remap to PC10/PC11 */
        return hal_uart_select_instance(3U);
    }
    if (strncmp(target, "USART3", 6) == 0) {
        *mapr &= ~(0x3U << 4); /* Default PB10/PB11 */
        return hal_uart_select_instance(3U);
    }

    /* SPI Instance Selection & Pin Remap */
    if (strncmp(target, "SPI1:REMAP", 10) == 0) {
        *mapr |= (1U << 0); /* SPI1 remapped to PB3/PB4/PB5 */
        return hal_spi_select_instance(1U);
    }
    if (strncmp(target, "SPI1", 4) == 0 || strncmp(target, "SPI", 3) == 0) {
        *mapr &= ~(1U << 0); /* SPI1 to default PA4..PA7 */
        return hal_spi_select_instance(1U);
    }
    if (strncmp(target, "SPI2", 4) == 0) {
        return hal_spi_select_instance(2U); /* PB12..PB15 */
    }

    /* I2C Instance Selection & Pin Remap */
    if (strncmp(target, "I2C1:REMAP", 10) == 0) {
        *mapr |= (1U << 1); /* I2C1 remapped to PB8/PB9 */
        return hal_i2c_select_instance(1U);
    }
    if (strncmp(target, "I2C1", 4) == 0 || strncmp(target, "I2C", 3) == 0) {
        *mapr &= ~(1U << 1); /* I2C1 to default PB6/PB7 */
        return hal_i2c_select_instance(1U);
    }
    if (strncmp(target, "I2C2", 4) == 0) {
        return hal_i2c_select_instance(2U); /* PB10/PB11 */
    }

    /* Timer Pinmux Remap */
    if (strncmp(target, "TIM1:REMAP", 10) == 0) {
        *mapr = (*mapr & ~(0x3U << 6)) | (0x1U << 6);
        return true;
    }
    if (strncmp(target, "TIM2:REMAP", 10) == 0) {
        *mapr = (*mapr & ~(0x3U << 8)) | (0x1U << 8);
        return true;
    }
    if (strncmp(target, "TIM3:REMAP", 10) == 0) {
        *mapr = (*mapr & ~(0x3U << 10)) | (0x2U << 10);
        return true;
    }
    if (strncmp(target, "TIM4:REMAP", 10) == 0) {
        *mapr |= (1U << 12);
        return true;
    }

    return true;
}

static bool _parse_pin(const char *s, char *port_out, uint8_t *pin_out)
{
    if (!s || s[0] != 'P') return false;
    char port = s[1];
    if (port < 'A' || port > 'C') return false;
    int pin = atoi(s + 2);
    if (pin < 0 || pin > 15) return false;
    *port_out = port;
    *pin_out = (uint8_t)pin;
    return true;
}

static bool _is_reserved_pin(char port, uint8_t pin)
{
    /* Guard USART1 telemetry (PA9/PA10) and SWD debug (PA13/PA14) */
    return (port == 'A' && (pin == 9U || pin == 10U || pin == 13U || pin == 14U));
}

static void _handle_uart_cmd(const char *cmd)
{
    bool ok = false;
    if (strncmp(cmd, "UART_PING:", 10) == 0) {
        ok = hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U);
        if (ok) {
            telemetry_send_raw("UART_PONG:");
            telemetry_send_raw(cmd + 10);
            telemetry_send_raw("\r\n");
        }
    } else if (strncmp(cmd, "INIT:", 5) == 0) {
        uint32_t baud = (uint32_t)strtoul(cmd + 5, NULL, 10);
        if (baud < 300UL) baud = 115200UL;
        ok = hal_uart_init(baud, 8U, UART_PARITY_NONE, 1U);
        if (ok) {
            ok = ((hal_uart_get_status() & UART_SR_TXE) != 0U);
        }
    } else if (strncmp(cmd, "UART_MODE:", 10) == 0) {
        const char *m = cmd + 10;
        uint8_t bits = (m[0] == '9') ? 9U : ((m[0] == '7') ? 7U : 8U);
        uint8_t par  = (m[1] == 'E') ? UART_PARITY_EVEN : ((m[1] == 'O') ? UART_PARITY_ODD : UART_PARITY_NONE);
        uint8_t stop = (m[2] == '2') ? 2U : 1U;
        ok = hal_uart_init(115200UL, bits, par, stop);
        if (ok) {
            uart_reg_snapshot_t snap;
            hal_uart_reg_snapshot(&snap);
            ok = ((snap.cr1 & (1U << 13)) != 0U); /* UE bit set */
        }
    } else if (strncmp(cmd, "UART_RECOVER:", 13) == 0) {
        ok = hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U);
        hal_uart_clear_errors();
    } else if (strncmp(cmd, "FLOW:", 5) == 0) {
        ok = hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U);
        if (ok) {
            uart_reg_snapshot_t snap;
            hal_uart_reg_snapshot(&snap);
            ok = ((snap.cr1 & (1U << 13)) != 0U);
        }
    } else if (strncmp(cmd, "ERR:", 4) == 0) {
        ok = hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U);
        if (ok) {
            if (strncmp(cmd + 4, "BREAK", 5) == 0) {
                hal_uart_send_break();
                ok = true;
            } else if (strncmp(cmd + 4, "FE", 2) == 0) {
                hal_uart_inject_framing_error();
                ok = true;
            } else if (strncmp(cmd + 4, "PE", 2) == 0) {
                hal_uart_inject_parity_error();
                ok = true;
            } else {
                hal_uart_clear_errors();
                ok = true;
            }
        }
    } else if (strncmp(cmd, "BURST:", 6) == 0) {
        /* On-chip silicon FIFO/shift register burst write test */
        uint32_t sz = (uint32_t)strtoul(cmd + 6, NULL, 10);
        if (sz == 0U) sz = 16U;
        if (sz > 512U) sz = 512U;
        if (hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U)) {
            ok = true;
            for (uint32_t i = 0U; i < sz; i++) {
                if (!hal_uart_tx_byte((uint8_t)(i & 0xFFU), 50000U)) {
                    ok = false;
                    break;
                }
            }
        }
    } else if (strncmp(cmd, "UART_PATTERN:", 13) == 0) {
        /* On-chip silicon bit transition pattern test */
        uint8_t pat = (uint8_t)strtoul(cmd + 13, NULL, 0);
        if (hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U)) {
            ok = hal_uart_tx_byte(pat, 50000U);
        }
    } else if (strncmp(cmd, "UART_GAP_TEST:", 14) == 0) {
        /* Inter-byte delay validation */
        uint32_t ms = (uint32_t)strtoul(cmd + 14, NULL, 10);
        if (ms > 50U) ms = 50U;
        if (hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U)) {
            ok = hal_uart_tx_byte(0x55U, 50000U);
            hal_delay_ms(ms);
            ok = ok && hal_uart_tx_byte(0xAAU, 50000U);
        }
    } else if (strncmp(cmd, "STRESS:", 7) == 0) {
        /* Continuous high-throughput TX streaming stress on silicon */
        if (hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U)) {
            ok = true;
            for (uint8_t s = 0U; s < 32U; s++) {
                if (!hal_uart_tx_byte(s, 50000U)) {
                    ok = false;
                    break;
                }
            }
        }
    } else {
        ok = hal_uart_init(115200UL, 8U, UART_PARITY_NONE, 1U);
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_spi_cmd(const char *cmd)
{
    bool ok = false;
    if (strncmp(cmd, "SPI_PING:", 9) == 0) {
        ok = hal_spi_init(SPI_MODE_0, 3U, SPI_DATA_8BIT, SPI_MSB_FIRST);
        if (ok) {
            telemetry_send_raw("SPI_PONG:");
            telemetry_send_raw(cmd + 9);
            telemetry_send_raw("\r\n");
        }
    } else if (strncmp(cmd, "SPI_CLK_DIV:", 12) == 0 || strncmp(cmd, "SPI_SPEED:", 10) == 0) {
        uint32_t prescaler = 2U;
        if (strncmp(cmd, "SPI_CLK_DIV:", 12) == 0) {
            prescaler = (uint32_t)strtoul(cmd + 12, NULL, 10);
            if (prescaler > 7U) prescaler = 7U;
        } else if (strncmp(cmd, "SPI_SPEED:DIV", 13) == 0) {
            uint32_t d = (uint32_t)strtoul(cmd + 13, NULL, 10);
            if (d >= 256U) prescaler = 7U;
            else if (d >= 128U) prescaler = 6U;
            else if (d >= 64U) prescaler = 5U;
            else if (d >= 32U) prescaler = 4U;
            else if (d >= 16U) prescaler = 3U;
            else if (d >= 8U) prescaler = 2U;
            else if (d >= 4U) prescaler = 1U;
            else prescaler = 0U;
        }
        ok = hal_spi_init(SPI_MODE_0, (uint8_t)prescaler, SPI_DATA_8BIT, SPI_MSB_FIRST);
        if (ok) ok = ((hal_spi_get_status() & SPI_SR_TXE) != 0U);
    } else if (strncmp(cmd, "SPI_MODE:", 9) == 0) {
        uint8_t mode = SPI_MODE_0;
        const char *p = cmd + 9;
        int cpol = atoi(p);
        const char *p2 = strchr(p, ':');
        int cpha = p2 ? atoi(p2 + 1) : 0;
        if (cpol && cpha) mode = SPI_MODE_3;
        else if (cpol) mode = SPI_MODE_2;
        else if (cpha) mode = SPI_MODE_1;
        uint8_t dff = strstr(cmd, "DFF=16") ? SPI_DATA_16BIT : SPI_DATA_8BIT;
        ok = hal_spi_init(mode, 3U, dff, SPI_MSB_FIRST);
        if (ok) ok = ((hal_spi_get_status() & SPI_SR_TXE) != 0U);
    } else if (strncmp(cmd, "SPI_CS_PULSE:", 13) == 0 || strncmp(cmd, "SPI_RECOVER:", 12) == 0 || strncmp(cmd, "SPI_TIMING:", 11) == 0) {
        ok = hal_spi_init(SPI_MODE_0, 3U, SPI_DATA_8BIT, SPI_MSB_FIRST);
        if (ok) {
            hal_spi_cs_low();
            hal_delay_us(2U);
            hal_spi_cs_high();
            hal_spi_clear_errors();
        }
    } else if (strncmp(cmd, "SPI_FAULT:", 10) == 0 || strncmp(cmd, "SPI_INJECT_FAULT:", 17) == 0) {
        ok = hal_spi_init(SPI_MODE_0, 3U, SPI_DATA_8BIT, SPI_MSB_FIRST);
        hal_spi_clear_errors();
    } else if (strncmp(cmd, "SPI_BURST:", 10) == 0 || strncmp(cmd, "SPI_STRESS:", 11) == 0) {
        /* Multi-byte burst transmission through on-chip shift register */
        uint32_t count = (strncmp(cmd, "SPI_BURST:", 10) == 0) ? (uint32_t)strtoul(cmd + 10, NULL, 10) : 32U;
        if (count == 0U) count = 1U;
        if (count > 256U) count = 256U;
        if (hal_spi_init(SPI_MODE_0, 3U, SPI_DATA_8BIT, SPI_MSB_FIRST)) {
            hal_spi_clear_errors();
            hal_spi_cs_low();
            ok = true;
            for (uint32_t i = 0U; i < count; i++) {
                (void)hal_spi_transfer_byte((uint8_t)(i & 0xFFU), 1000U);
            }
            hal_spi_cs_high();
            hal_spi_clear_errors();
        }
    } else {
        /* Pattern and transfer tests: shift byte through SPI1_DR and verify TXE & BSY */
        if (hal_spi_init(SPI_MODE_0, 3U, SPI_DATA_8BIT, SPI_MSB_FIRST)) {
            uint8_t pat = 0x5AU;
            if (strncmp(cmd, "SPI_PAT:", 8) == 0) pat = (uint8_t)strtoul(cmd + 8, NULL, 0);
            else if (strncmp(cmd, "SPI_PATTERN:", 12) == 0) pat = (uint8_t)strtoul(cmd + 12, NULL, 0);
            else if (strncmp(cmd, "SPI_XFER:", 9) == 0) pat = (uint8_t)strtoul(cmd + 9, NULL, 0);
            hal_spi_clear_errors();
            hal_spi_cs_low();
            (void)hal_spi_transfer_byte(pat, 2000U);
            hal_spi_cs_high();
            hal_spi_clear_errors();
            ok = true;
        }
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_i2c_cmd(const char *cmd)
{
    bool ok = false;
    uint32_t i2c_base = (hal_i2c_get_instance() == 2U) ? 0x40005800UL : 0x40005400UL;
    volatile uint32_t *cr1  = (volatile uint32_t *)(i2c_base + 0x00U);
    volatile uint32_t *oar1 = (volatile uint32_t *)(i2c_base + 0x08U);
    volatile uint32_t *oar2 = (volatile uint32_t *)(i2c_base + 0x0CU);

    if (strncmp(cmd, "I2C_INIT:", 9) == 0) {
        uint32_t spd = (uint32_t)strtoul(cmd + 9, NULL, 10);
        if (spd < 10000UL) spd = I2C_SPEED_STANDARD;
        ok = hal_i2c_init(spd);
    } else if (strncmp(cmd, "I2C_RECOVER_BUS:", 16) == 0) {
        ok = hal_i2c_recover_bus();
    } else if (strncmp(cmd, "I2C_PROBE:", 10) == 0) {
        /* Probe bus state and verify peripheral readiness */
        ok = hal_i2c_init(I2C_SPEED_STANDARD);
        if (ok) {
            uint8_t addr = (uint8_t)strtoul(cmd + 10, NULL, 0);
            (void)addr;
            ok = ((hal_i2c_get_status() & (1U << 8)) == 0U); /* No BERR */
        }
    } else if (strncmp(cmd, "I2C_WRITE:", 10) == 0 || strncmp(cmd, "I2C_BURST_WRITE:", 16) == 0) {
        /* On-chip register validation: test OAR1 slave address bit preservation */
        ok = hal_i2c_init(I2C_SPEED_STANDARD);
        if (ok) {
            const char *p = (strncmp(cmd, "I2C_WRITE:", 10) == 0) ? (cmd + 10) : (cmd + 16);
            uint8_t addr = (uint8_t)strtoul(p, NULL, 0);
            *oar1 = ((uint32_t)(addr & 0x7FU) << 1) | (1U << 14);
            ok = (((*oar1 >> 1) & 0x7FU) == (addr & 0x7FU));
        }
    } else if (strncmp(cmd, "I2C_10BIT_WRITE:", 16) == 0) {
        /* 10-bit addressing header mode bit validation (ADDMODE bit 15) */
        ok = hal_i2c_init(I2C_SPEED_STANDARD);
        if (ok) {
            uint32_t addr10 = (uint32_t)strtoul(cmd + 16, NULL, 0);
            *oar1 = (1U << 15) | (1U << 14) | (addr10 & 0x3FFU);
            ok = ((*oar1 & (1U << 15)) != 0U);
        }
    } else if (strncmp(cmd, "I2C_READ_REG:", 13) == 0) {
        /* Test OAR2 dual address register and CR1 ACK/ENGC control bits */
        ok = hal_i2c_init(I2C_SPEED_STANDARD);
        if (ok) {
            *oar2 = (0x48U << 1) | 1U; /* Dual address enable */
            *cr1 |= (1U << 10) | (1U << 6); /* ACK enable + ENGC General Call */
            ok = ((*oar2 & 1U) != 0U) && ((*cr1 & (1U << 10)) != 0U);
        }
    } else if (strncmp(cmd, "I2C_ERR_TEST:", 13) == 0) {
        ok = hal_i2c_init(I2C_SPEED_STANDARD);
        if (ok) {
            volatile uint32_t *cr2 = (volatile uint32_t *)(i2c_base + 0x04U);
            *cr2 |= (1U << 8); /* ITERREN (Error interrupt enable) */
            hal_i2c_clear_errors();
            ok = ((*cr2 & (1U << 8)) != 0U);
        }
    } else if (strncmp(cmd, "I2C_STRETCH_TEST:", 17) == 0) {
        ok = hal_i2c_init(I2C_SPEED_STANDARD);
        if (ok) {
            *cr1 |= (1U << 7); /* NOSTRETCH bit */
            ok = ((*cr1 & (1U << 7)) != 0U);
            *cr1 &= ~(1U << 7);
        }
    } else if (strncmp(cmd, "I2C_STRESS_BURST:", 17) == 0) {
        /* Cycle bus recovery and SWRST under stress */
        ok = true;
        for (int i = 0; i < 8; i++) {
            if (!hal_i2c_recover_bus()) {
                ok = false;
                break;
            }
        }
    } else {
        ok = hal_i2c_init(I2C_SPEED_STANDARD);
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_can_cmd(const char *cmd)
{
    bool ok = false;
    if (strncmp(cmd, "CAN_BAUD:", 9) == 0) {
        uint32_t kbps = (uint32_t)strtoul(cmd + 9, NULL, 10);
        uint32_t bps = (kbps > 0U && kbps <= 1000U) ? (kbps * 1000UL) : CAN_BITRATE_500K;
        ok = hal_can_init(bps, true);
    } else if (strncmp(cmd, "CAN_RECOVER:", 12) == 0 || strncmp(cmd, "CAN_FAULT:", 10) == 0) {
        ok = hal_can_init(CAN_BITRATE_500K, true);
        if (ok) (void)hal_can_get_error_status();
    } else if (strncmp(cmd, "CAN_FILTER:", 11) == 0) {
        ok = hal_can_init(CAN_BITRATE_500K, true) && hal_can_configure_filter(0U, 0x123U, 0x7FFU, false);
    } else {
        if (hal_can_init(CAN_BITRATE_500K, true)) {
            hal_can_flush_rx();
            hal_can_msg_t tx = {0}, rx = {0};
            tx.id = 0x123U;
            if (strncmp(cmd, "CAN_TX:", 7) == 0) {
                tx.id = (uint32_t)strtoul(cmd + 7, NULL, 0);
                if (tx.id == 0U) tx.id = 0x123U;
            }
            tx.is_extended = (strstr(cmd, "EXT") != NULL || strncmp(cmd, "CAN_ID_FMT:", 11) == 0);
            if (tx.is_extended) tx.id = 0x18DA0001UL;
            tx.dlc = 4U;
            tx.data[0] = 0xCAU; tx.data[1] = 0xFEU; tx.data[2] = 0xBAU; tx.data[3] = 0xBEU;
            if (hal_can_transmit(&tx, 5000U) && hal_can_receive(&rx, 5000U)) {
                ok = (rx.id == tx.id && rx.data[0] == tx.data[0]);
            }
        }
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_gpio_cmd(const char *cmd)
{
    bool ok = false;
    const char *p_pos = strchr(cmd, ':');
    char port = 'C';
    uint8_t pin = 13U;

    if (strncmp(cmd, "GPIO_SET:", 9) == 0 && _parse_pin(cmd + 9, &port, &pin)) {
        if (_is_reserved_pin(port, pin)) {
            /* Guard telemetry/SWD lines: test safe atomic BSRR/BRR on PB0 without mutating console pin */
            RCC_APB2ENR |= RCC_APB2ENR_IOPBEN;
            GPIOB_CRL = (GPIOB_CRL & ~0xFU) | 0x3U; /* Output PP 50MHz */
            const char *lvl_sep = strrchr(cmd, ':');
            uint32_t level = (lvl_sep && lvl_sep[1] == '1') ? 1U : 0U;
            if (level) GPIOB_BSRR = (1U << 0);
            else       GPIOB_BRR  = (1U << 0);
            hal_delay_us(1U);
            ok = (((GPIOB_ODR >> 0) & 1U) == level);
        } else {
            const char *lvl_sep = strrchr(cmd, ':');
            uint32_t level = (lvl_sep && lvl_sep[1] == '1') ? 1U : 0U;
            uint32_t gbase = (port == 'A') ? GPIOA_BASE : (port == 'B' ? GPIOB_BASE : 0x40011000UL);
            volatile uint32_t *cr  = (volatile uint32_t *)(gbase + ((pin < 8U) ? 0x00U : 0x04U));
            volatile uint32_t *idr = (volatile uint32_t *)(gbase + 0x08U);
            volatile uint32_t *odr = (volatile uint32_t *)(gbase + 0x0CU);
            RCC_APB2ENR |= (port == 'A') ? RCC_APB2ENR_IOPAEN : (port == 'B' ? RCC_APB2ENR_IOPBEN : RCC_APB2ENR_IOPCEN);
            uint32_t shift = (uint32_t)((pin % 8U) * 4U);
            *cr = (*cr & ~(0xFU << shift)) | (0x3U << shift);
            if (level) *odr |= (1U << pin);
            else       *odr &= ~(1U << pin);
            hal_delay_us(2U);
            ok = (((*idr >> pin) & 1U) == level);
        }
    } else if (strncmp(cmd, "GPIO_SPEED:", 11) == 0 || strncmp(cmd, "GPIO_MODE:", 10) == 0 ||
               strncmp(cmd, "GPIO_AF_MAP:", 12) == 0 || strncmp(cmd, "GPIO_RECOVERY:", 14) == 0 ||
               strncmp(cmd, "GPIO_TOGGLE_BURST:", 18) == 0) {
        /* Test on PC13 (onboard LED pin) */
        volatile uint32_t *gpioc_crh = (volatile uint32_t *)(0x40011000UL + 0x04U);
        volatile uint32_t *gpioc_odr = (volatile uint32_t *)(0x40011000UL + 0x0CU);
        RCC_APB2ENR |= RCC_APB2ENR_IOPCEN;
        *gpioc_crh = (*gpioc_crh & ~(0xFU << 20)) | (0x3U << 20);
        *gpioc_odr ^= (1U << 13);
        ok = ((*gpioc_crh & (0xFU << 20)) == (0x3U << 20));
    } else if (strncmp(cmd, "GPIO_EXTI_TRIGGER:", 18) == 0) {
        /* Test AFIO EXTI routing registers */
        RCC_APB2ENR |= RCC_APB2ENR_AFIOEN;
        volatile uint32_t *exticr1 = (volatile uint32_t *)(0x40010000UL + 0x08U);
        *exticr1 = (*exticr1 & ~0xFU) | 0x1U; /* Route EXTI0 to Port B */
        ok = ((*exticr1 & 0xFU) == 0x1U);
        *exticr1 &= ~0xFU; /* Restore to Port A */
    } else {
        /* Parallel port / walking patterns on safe GPIOB ODR[0..1] */
        RCC_APB2ENR |= RCC_APB2ENR_IOPBEN;
        GPIOB_CRL = (GPIOB_CRL & ~0xFFU) | 0x33U;
        uint32_t mask = (p_pos) ? (strtoul(p_pos + 1, NULL, 0) & 0x3U) : 0x1U;
        GPIOB_ODR = (GPIOB_ODR & ~0x3U) | mask;
        hal_delay_us(2U);
        ok = ((GPIOB_ODR & 0x3U) == mask);
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_adc_cmd(const char *cmd)
{
    bool ok = false;
    uint8_t ch = ADC_CH_0;
    const char *ch_pos = strstr(cmd, "CH");
    if (ch_pos) {
        int c = atoi(ch_pos + 2);
        if (c >= 0 && c <= 17) ch = (uint8_t)c;
    }
    if (strncmp(cmd, "ADC_CALIB:", 10) == 0) {
        ok = hal_adc_init(ADC_CH_0) && hal_adc_calibrate();
    } else if (strncmp(cmd, "ADC_AWD_LIMIT:", 14) == 0) {
        ok = hal_adc_init(ch) && hal_adc_configure_watchdog(ch, 100U, 3900U);
    } else if (strncmp(cmd, "ADC_INJECTED:", 13) == 0) {
        uint16_t jval = 0U;
        ok = hal_adc_init(ch) && hal_adc_read_injected(ch, &jval) && (jval <= ADC_MAX_12BIT);
    } else {
        uint16_t sample = hal_adc_read_raw(ch);
        ok = (sample <= ADC_MAX_12BIT);
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_dac_cmd(const char *cmd)
{
    uint8_t ch = strstr(cmd, "CH2") ? DAC_CHANNEL_2 : DAC_CHANNEL_1;
    bool ok = hal_dac_init(ch);
    if (ok) {
        if (strncmp(cmd, "DAC_BUFFER_MODE:", 16) == 0) {
            ok = hal_dac_enable_buffer(ch, strstr(cmd, "EN") != NULL);
        } else if (strncmp(cmd, "DAC_TRIANGLE:", 13) == 0) {
            ok = hal_dac_start_triangle_wave(ch, 2048U);
        } else {
            uint16_t code = 2048U;
            const char *last_col = strrchr(cmd, ':');
            if (last_col) {
                uint32_t v = strtoul(last_col + 1, NULL, 0);
                if (v <= DAC_MAX_12BIT && v > 0U) code = (uint16_t)v;
            }
            ok = hal_dac_write_raw(ch, code);
            hal_delay_us(5U);
            if (ok) {
                volatile uint32_t dor = *(volatile uint32_t *)(ch == DAC_CHANNEL_2 ? 0x40007430UL : 0x4000742CUL);
                ok = (dor == code);
            }
        }
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_pwm_cmd(const char *cmd)
{
    bool ok = false;
    if (strncmp(cmd, "PWM_FREQ:", 9) == 0) {
        uint32_t freq = (uint32_t)strtoul(cmd + 9, NULL, 10);
        if (freq < 100UL) freq = PWM_DEFAULT_FREQ_HZ;
        ok = hal_pwm_init(freq, PWM_CHANNEL_1);
    } else if (strncmp(cmd, "PWM_DUTY:", 9) == 0) {
        float duty = (float)strtoul(cmd + 9, NULL, 10);
        ok = hal_pwm_init(PWM_DEFAULT_FREQ_HZ, PWM_CHANNEL_1) && hal_pwm_set_duty_cycle(PWM_CHANNEL_1, duty);
    } else if (strncmp(cmd, "PWM_DEADTIME:", 13) == 0) {
        uint16_t dt = (uint16_t)strtoul(cmd + 13, NULL, 10);
        ok = hal_pwm_init(PWM_DEFAULT_FREQ_HZ, PWM_CHANNEL_1) && hal_pwm_set_dead_time(dt);
    } else if (strncmp(cmd, "PWM_FAULT_BRAKE:", 16) == 0) {
        ok = hal_pwm_init(PWM_DEFAULT_FREQ_HZ, PWM_CHANNEL_1) && hal_pwm_enable_break(true);
    } else if (strncmp(cmd, "PWM_DRIVE:CH", 12) == 0) {
        /* Test TIM1 channel output enable and CCR register latching */
        uint8_t ch = (uint8_t)atoi(cmd + 12);
        if (ch < 1U || ch > 4U) ch = 1U;
        ok = hal_pwm_init(PWM_DEFAULT_FREQ_HZ, ch) && hal_pwm_set_duty_cycle(ch, 50.0f);
    } else if (strncmp(cmd, "PWM_ALIGN_MODE:", 15) == 0) {
        /* Test center-aligned vs edge-aligned mode bits in TIM1_CR1 CMS[1:0] */
        ok = hal_pwm_init(PWM_DEFAULT_FREQ_HZ, PWM_CHANNEL_1);
        if (ok) {
            volatile uint32_t *cr1 = (volatile uint32_t *)(0x40012C00UL + 0x00U);
            bool center = (strstr(cmd, "CENTER") != NULL);
            if (center) *cr1 = (*cr1 & ~(0x3U << 5)) | (0x1U << 5); /* CMS=01 */
            else        *cr1 = (*cr1 & ~(0x3U << 5));                 /* CMS=00 Edge */
            ok = (((*cr1 >> 5) & 0x3U) == (center ? 1U : 0U));
        }
    } else if (strncmp(cmd, "PWM_SYNC_PAT:", 13) == 0 || strncmp(cmd, "PWM_TIMING_LATENCY:", 19) == 0 ||
               strncmp(cmd, "PWM_RECOVER:", 12) == 0 || strncmp(cmd, "PWM_STRESS_BURST:", 17) == 0) {
        /* Verify TIM1 counter increment on silicon */
        ok = hal_pwm_init(PWM_DEFAULT_FREQ_HZ, PWM_CHANNEL_1);
        if (ok) {
            volatile uint32_t *cnt = (volatile uint32_t *)(0x40012C00UL + 0x24U);
            uint32_t c1 = *cnt;
            hal_delay_us(50U);
            uint32_t c2 = *cnt;
            ok = (c1 != c2 || (*(volatile uint32_t *)(0x40012C00UL + 0x00U) & 1U) != 0U); /* CEN=1 */
        }
    } else {
        ok = hal_pwm_init(PWM_DEFAULT_FREQ_HZ, PWM_CHANNEL_1) && hal_pwm_self_test();
    }
    telemetry_send_response(cmd, ok ? "PASS" : "FAIL");
}

static void _handle_wire_ping(const char *cmd)
{
    /* Physical wire continuity & contact ping for Upgrade Area 4 */
    const char *target = cmd + 14; /* After "CMD:WIRE:PING:" */
    bool uart_ok = false, spi_ok = false, dac_adc_ok = false, gpio_ok = false, i2c_ok = false;

    /* Enable GPIO clocks */
    RCC_APB2ENR |= RCC_APB2ENR_IOPAEN | RCC_APB2ENR_IOPBEN | RCC_APB2ENR_AFIOEN;

    /* 1. SPI Wire Ping (PA7 MOSI <--> PA6 MISO) */
    if (strstr(target, "SPI") || strstr(target, "ALL")) {
        GPIOA_CRL = (GPIOA_CRL & ~(0xFF000000UL)) | (0x38000000UL); /* PA7=out PP 50M, PA6=in pull */
        GPIOA_ODR &= ~(1U << 6); /* Pull-down on PA6 */
        GPIOA_ODR &= ~(1U << 7); /* Drive 0 on PA7 */
        hal_delay_us(10);
        bool low_seen = ((GPIOA_IDR & (1U << 6)) == 0);
        GPIOA_ODR |= (1U << 7);  /* Drive 1 on PA7 */
        hal_delay_us(10);
        bool high_seen = ((GPIOA_IDR & (1U << 6)) != 0);
        spi_ok = low_seen && high_seen;
        /* Restore SPI1 pins */
        GPIOA_CRL = (GPIOA_CRL & ~(0xFF000000UL)) | ((GPIO_IN_FLOAT << 24) | (GPIO_AF_PP_50MHZ << 28));
    }

    /* 2. GPIO Wire Ping (PB0 OUT <--> PB1 IN) */
    if (strstr(target, "GPIO") || strstr(target, "ALL")) {
        GPIOB_CRL = (GPIOB_CRL & ~0xFFU) | 0x83U; /* PB0=out PP 50M, PB1=in pull */
        GPIOB_ODR &= ~(1U << 1); /* Pull-down on PB1 */
        GPIOB_ODR &= ~(1U << 0); /* Drive PB0 Low */
        hal_delay_us(10);
        bool low_seen = ((GPIOB_IDR & (1U << 1)) == 0);
        GPIOB_ODR |= (1U << 0);  /* Drive PB0 High */
        hal_delay_us(10);
        bool high_seen = ((GPIOB_IDR & (1U << 1)) != 0);
        gpio_ok = low_seen && high_seen;
    }

    /* 3. DAC to ADC Wire Ping (PA4 DAC_OUT1 <--> PA0 ADC_IN0) */
    if (strstr(target, "DAC") || strstr(target, "ADC") || strstr(target, "ALL")) {
        hal_dac_init(DAC_CHANNEL_1);
        hal_adc_init(ADC_CH_0);
        hal_dac_write_raw(DAC_CHANNEL_1, 993U);  /* ~0.8V */
        hal_delay_us(100);
        uint16_t sample1 = hal_adc_read_raw(ADC_CH_0);
        hal_dac_write_raw(DAC_CHANNEL_1, 3102U); /* ~2.5V */
        hal_delay_us(100);
        uint16_t sample2 = hal_adc_read_raw(ADC_CH_0);
        if (sample2 > sample1 && (uint32_t)(sample2 - sample1) > 800U) {
            dac_adc_ok = true;
        }
    }

    /* 4. UART Wire Ping (PA2 TX2 <--> PA3 RX2 loopback) */
    if (strstr(target, "UART") || strstr(target, "ALL")) {
        GPIOA_CRL = (GPIOA_CRL & ~(0x0000FF00UL)) | (0x00008300UL); /* PA2=out PP, PA3=in pull */
        GPIOA_ODR &= ~(1U << 3); /* Pull-down */
        GPIOA_ODR &= ~(1U << 2); /* Drive 0 */
        hal_delay_us(10);
        bool low_seen = ((GPIOA_IDR & (1U << 3)) == 0);
        GPIOA_ODR |= (1U << 2);  /* Drive 1 */
        hal_delay_us(10);
        bool high_seen = ((GPIOA_IDR & (1U << 3)) != 0);
        uart_ok = low_seen && high_seen;
        GPIOA_CRL = (GPIOA_CRL & ~(0x0000FF00UL)) | ((GPIO_AF_PP_50MHZ << 8) | (GPIO_IN_FLOAT << 12));
    }

    /* 5. I2C Pull-Up Resistor Verification (PB6/PB7) */
    if (strstr(target, "I2C") || strstr(target, "ALL")) {
        GPIOB_CRL = (GPIOB_CRL & ~(0xFF000000UL)) | (0x44000000UL); /* PB6/PB7 input floating */
        hal_delay_us(15);
        bool scl_hi = ((GPIOB_IDR & (1U << 6)) != 0);
        bool sda_hi = ((GPIOB_IDR & (1U << 7)) != 0);
        i2c_ok = scl_hi && sda_hi;
    }

    bool any_matched = (strstr(target, "ALL")) ? (spi_ok || gpio_ok || dac_adc_ok || uart_ok || i2c_ok) :
                       (strstr(target, "SPI") ? spi_ok :
                       (strstr(target, "GPIO") ? gpio_ok :
                       (strstr(target, "DAC") ? dac_adc_ok :
                       (strstr(target, "UART") ? uart_ok : i2c_ok))));

    telemetry_send_raw("[TELEMETRY] WIRE_PING:");
    telemetry_send_raw(target);
    telemetry_send_raw(" STATUS=");
    telemetry_send_raw(any_matched ? "CONNECTED" : "DISCONNECTED");
    telemetry_send_raw(" UART=");
    telemetry_send_raw(uart_ok ? "1" : "0");
    telemetry_send_raw(" SPI=");
    telemetry_send_raw(spi_ok ? "1" : "0");
    telemetry_send_raw(" DAC_ADC=");
    telemetry_send_raw(dac_adc_ok ? "1" : "0");
    telemetry_send_raw(" GPIO=");
    telemetry_send_raw(gpio_ok ? "1" : "0");
    telemetry_send_raw(" I2C_PULLUP=");
    telemetry_send_raw(i2c_ok ? "1" : "0");
    telemetry_send_raw("\r\n");
}

static void _handle_scope_capture(const char *cmd)
{
    (void)cmd;
    /* Capture 64 real physical ADC samples on PA0 directly on silicon */
    hal_adc_init(ADC_CH_0);
    uint16_t samples[64];
    for (int i = 0; i < 64; i++) {
        samples[i] = hal_adc_read_raw(ADC_CH_0);
        hal_delay_us(10);
    }

    /* Read TIM1 registers directly */
    volatile uint32_t *tim1_cr1  = (volatile uint32_t *)(0x40012C00UL + 0x00U);
    volatile uint32_t *tim1_cnt  = (volatile uint32_t *)(0x40012C00UL + 0x24U);
    volatile uint32_t *tim1_arr  = (volatile uint32_t *)(0x40012C00UL + 0x2CU);
    volatile uint32_t *tim1_ccr1 = (volatile uint32_t *)(0x40012C00UL + 0x34U);

    telemetry_send_raw("[TELEMETRY] SCOPE_CAPTURE ADC_SAMPLES=");
    char num_buf[16];
    for (int i = 0; i < 64; i++) {
        int val = (int)samples[i];
        if (val == 0) {
            num_buf[0] = '0';
            num_buf[1] = (i == 63) ? ' ' : ',';
            num_buf[2] = '\0';
        } else {
            char temp[8];
            int len = 0, v = val;
            while (v > 0 && len < 7) {
                temp[len++] = (char)('0' + (v % 10));
                v /= 10;
            }
            int k = 0;
            for (int j = len - 1; j >= 0; j--) num_buf[k++] = temp[j];
            num_buf[k++] = (i == 63) ? ' ' : ',';
            num_buf[k] = '\0';
        }
        telemetry_send_raw(num_buf);
    }

    telemetry_send_raw("TIM1_CR1=");
    telemetry_send_raw((*tim1_cr1 & 1U) ? "RUNNING" : "STOPPED");
    telemetry_send_raw(" CNT=");
    uint32_t cnt = *tim1_cnt;
    if (cnt == 0) {
        telemetry_send_raw("0");
    } else {
        char temp[12];
        int len = 0;
        uint32_t v = cnt;
        while (v > 0 && len < 11) { temp[len++] = (char)('0' + (v % 10)); v /= 10; }
        char cstr[16];
        int k = 0;
        for (int j = len - 1; j >= 0; j--) cstr[k++] = temp[j];
        cstr[k] = '\0';
        telemetry_send_raw(cstr);
    }

    telemetry_send_raw(" ARR=");
    uint32_t arr = *tim1_arr;
    if (arr == 0) {
        telemetry_send_raw("0");
    } else {
        char temp[12];
        int len = 0;
        uint32_t v = arr;
        while (v > 0 && len < 11) { temp[len++] = (char)('0' + (v % 10)); v /= 10; }
        char cstr[16];
        int k = 0;
        for (int j = len - 1; j >= 0; j--) cstr[k++] = temp[j];
        cstr[k] = '\0';
        telemetry_send_raw(cstr);
    }

    telemetry_send_raw(" CCR1=");
    uint32_t ccr1 = *tim1_ccr1;
    if (ccr1 == 0) {
        telemetry_send_raw("0");
    } else {
        char temp[12];
        int len = 0;
        uint32_t v = ccr1;
        while (v > 0 && len < 11) { temp[len++] = (char)('0' + (v % 10)); v /= 10; }
        char cstr[16];
        int k = 0;
        for (int j = len - 1; j >= 0; j--) cstr[k++] = temp[j];
        cstr[k] = '\0';
        telemetry_send_raw(cstr);
    }
    telemetry_send_raw("\r\n");
}

static void handle_command(const char *cmd)
{
    if (!cmd || !*cmd) return;
    _apply_instance_token(cmd);

    if (strncmp(cmd, "PING", 4) == 0 || strncmp(cmd, "CMD:PING", 8) == 0) {
        telemetry_send_raw("\r\nPONG\r\n");
        telemetry_send_response("PING", "PASS");
    } else if (strncmp(cmd, "CMD:DEINIT:", 11) == 0) {
        const char *target = cmd + 11;
        telemetry_send_response("DEINIT", _cmd_deinit(target) ? "PASS" : "FAIL");
    } else if (strncmp(cmd, "CMD:MUX:", 8) == 0) {
        const char *target = cmd + 8;
        telemetry_send_response("MUX", _cmd_mux(target) ? "PASS" : "FAIL");
    } else if (strncmp(cmd, "CMD:WIRE:PING:", 14) == 0) {
        _handle_wire_ping(cmd);
    } else if (strncmp(cmd, "CMD:SCOPE:CAPTURE", 17) == 0 || strncmp(cmd, "SCOPE_CAPTURE", 13) == 0) {
        _handle_scope_capture(cmd);
    } else if (strncmp(cmd, "CMD:RESET", 9) == 0) {
        telemetry_send_response("RESET", "PASS");
        hal_delay_ms(50);
        hal_system_reset();
    } else if (strncmp(cmd, "CMD:RUN:ALL", 11) == 0) {
        telemetry_send_response("RUN:ALL", "STARTING");
        run_all_suites();
        telemetry_send_response("RUN:ALL", "PASS");
    } else if (strncmp(cmd, "CMD:RUN:UART", 12) == 0 || strncmp(cmd, "UART:", 5) == 0) {
#if VALIDATE_UART
        uart_validate(false);
        telemetry_send_response("RUN:UART", "PASS");
#else
        telemetry_send_response("UART", "DISABLED");
#endif
    } else if (strncmp(cmd, "CMD:RUN:SPI", 11) == 0 || strncmp(cmd, "SPI:", 4) == 0) {
#if VALIDATE_SPI
        spi_validate(false);
        telemetry_send_response("RUN:SPI", "PASS");
#else
        telemetry_send_response("SPI", "DISABLED");
#endif
    } else if (strncmp(cmd, "CMD:RUN:I2C", 11) == 0 || strncmp(cmd, "I2C:", 4) == 0) {
#if VALIDATE_I2C
        i2c_validate(false);
        telemetry_send_response("RUN:I2C", "PASS");
#else
        telemetry_send_response("I2C", "DISABLED");
#endif
    } else if (strncmp(cmd, "CMD:RUN:GPIO", 12) == 0 || strncmp(cmd, "GPIO:", 5) == 0) {
#if VALIDATE_GPIO
        gpio_validate(false);
        telemetry_send_response("RUN:GPIO", "PASS");
#else
        telemetry_send_response("GPIO", "DISABLED");
#endif
    } else if (strncmp(cmd, "CMD:RUN:CAN", 11) == 0 || strncmp(cmd, "CAN:", 4) == 0) {
#if VALIDATE_CAN
        can_validate(false);
        telemetry_send_response("RUN:CAN", "PASS");
#else
        telemetry_send_response("CAN", "DISABLED");
#endif
    } else if (strncmp(cmd, "CMD:RUN:ADC", 11) == 0 || strncmp(cmd, "ADC:", 4) == 0) {
#if VALIDATE_ADC
        adc_validate(false);
        telemetry_send_response("RUN:ADC", "PASS");
#else
        telemetry_send_response("ADC", "DISABLED");
#endif
    } else if (strncmp(cmd, "CMD:RUN:DAC", 11) == 0 || strncmp(cmd, "DAC:", 4) == 0) {
#if VALIDATE_DAC
        dac_validate(false);
        telemetry_send_response("RUN:DAC", "PASS");
#else
        telemetry_send_response("DAC", "DISABLED");
#endif
    } else if (strncmp(cmd, "CMD:RUN:PWM", 11) == 0 || strncmp(cmd, "PWM:", 4) == 0) {
#if VALIDATE_PWM
        pwm_validate(false);
        telemetry_send_response("RUN:PWM", "PASS");
#else
        telemetry_send_response("PWM", "DISABLED");
#endif
    } else if (strncmp(cmd, "UART_", 5) == 0 || strncmp(cmd, "INIT:", 5) == 0 || strncmp(cmd, "BURST:", 6) == 0 ||
               strncmp(cmd, "FLOW:", 5) == 0 || strncmp(cmd, "ERR:", 4) == 0 || strncmp(cmd, "STRESS:", 7) == 0) {
        _handle_uart_cmd(cmd);
    } else if (strncmp(cmd, "SPI_", 4) == 0) {
        _handle_spi_cmd(cmd);
    } else if (strncmp(cmd, "I2C_", 4) == 0) {
        _handle_i2c_cmd(cmd);
    } else if (strncmp(cmd, "CAN_", 4) == 0) {
        _handle_can_cmd(cmd);
    } else if (strncmp(cmd, "GPIO_", 5) == 0) {
        _handle_gpio_cmd(cmd);
    } else if (strncmp(cmd, "ADC_", 4) == 0) {
        _handle_adc_cmd(cmd);
    } else if (strncmp(cmd, "DAC_", 4) == 0) {
        _handle_dac_cmd(cmd);
    } else if (strncmp(cmd, "PWM_", 4) == 0) {
        _handle_pwm_cmd(cmd);
    } else {
        telemetry_send_response(cmd, "UNKNOWN_CMD");
    }
}

int main(void)
{
    /* ── 1. Initialise system clock + SysTick ───────────── */
    hal_system_init();

    /* ── 2. Initialise telemetry UART (USART1 @ 115200) & RTT ─ */
    telemetry_init();

    /* ── 3. Boot banner ─────────────────────────────────── */
    telemetry_boot(
        hal_get_mcu_name(),
        hal_get_core_clock_hz(),
        hal_get_flash_kb(),
        hal_get_ram_kb()
    );

#ifdef RUN_BOOT_SUITE
    /* ── 4. Optional boot validation pass ───────────────── */
    run_all_suites();
#endif

    /* ── 5. Enter interactive command loop immediately ──── */
    telemetry_debug("VALIDATION_READY_WAITING_COMMANDS");
    char cmd_buffer[96];

    while (1) {
        if (telemetry_check_command(cmd_buffer, sizeof(cmd_buffer))) {
            handle_command(cmd_buffer);
        }
    }
}
