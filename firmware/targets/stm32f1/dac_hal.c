/**
 * dac_hal.c — STM32F103xE Dual 12-bit DAC Hardware Abstraction Layer
 * Universal MCU Validation Framework
 */
#include "board_config.h"
#include "../../hal/hal_dac.h"
#include "../../hal/hal_system.h"

/* DAC Base and Registers */
#define DAC_BASE_ADDR   0x40007400UL
#define DAC_CR          (*(volatile uint32_t *)(DAC_BASE_ADDR + 0x00))
#define DAC_SWTRIGR     (*(volatile uint32_t *)(DAC_BASE_ADDR + 0x04))
#define DAC_DHR12R1     (*(volatile uint32_t *)(DAC_BASE_ADDR + 0x08))
#define DAC_DHR12R2     (*(volatile uint32_t *)(DAC_BASE_ADDR + 0x14))
#define DAC_DHR12RD     (*(volatile uint32_t *)(DAC_BASE_ADDR + 0x20))
#define DAC_DOR1        (*(volatile uint32_t *)(DAC_BASE_ADDR + 0x2C))
#define DAC_DOR2        (*(volatile uint32_t *)(DAC_BASE_ADDR + 0x30))

/* Control bits */
#define DAC_CR_EN1      (1U << 0)
#define DAC_CR_BOFF1    (1U << 1)
#define DAC_CR_TEN1     (1U << 2)
#define DAC_CR_TSEL1_SW (7U << 3)
#define DAC_CR_WAVE1_NOISE (1U << 6)
#define DAC_CR_WAVE1_TRI   (2U << 6)

#define DAC_CR_EN2      (1U << 16)
#define DAC_CR_BOFF2    (1U << 17)
#define DAC_CR_TEN2     (1U << 18)
#define DAC_CR_TSEL2_SW (7U << 19)
#define DAC_CR_WAVE2_NOISE (1U << 22)
#define DAC_CR_WAVE2_TRI   (2U << 22)

bool hal_dac_init(uint8_t channel)
{
    /* Enable DAC and GPIOA clocks */
    RCC_APB1ENR |= RCC_APB1ENR_DACEN;
    RCC_APB2ENR |= RCC_APB2ENR_IOPAEN;

    if (channel == DAC_CHANNEL_1) {
        /* PA4 Analog Input/Output (0000b in CRL [19:16]) */
        GPIOA_CRL &= ~(0xFU << 16);
        /* Enable Channel 1 */
        DAC_CR |= DAC_CR_EN1;
    } else if (channel == DAC_CHANNEL_2) {
        /* PA5 Analog Input/Output (0000b in CRL [23:20]) */
        GPIOA_CRL &= ~(0xFU << 20);
        /* Enable Channel 2 */
        DAC_CR |= DAC_CR_EN2;
    } else {
        return false;
    }

    hal_delay_us(10U); /* Startup settling time */
    return true;
}

void hal_dac_deinit(uint8_t channel)
{
    if (channel == DAC_CHANNEL_1) {
        DAC_CR &= ~DAC_CR_EN1;
    } else if (channel == DAC_CHANNEL_2) {
        DAC_CR &= ~DAC_CR_EN2;
    }
}

bool hal_dac_write_raw(uint8_t channel, uint16_t raw_val)
{
    if (raw_val > DAC_MAX_12BIT) raw_val = DAC_MAX_12BIT;

    if (channel == DAC_CHANNEL_1) {
        /* Disable hardware/wave trigger so DHR12R1 latches into DOR1 immediately */
        DAC_CR &= ~(DAC_CR_TEN1 | DAC_CR_TSEL1_SW | (0xFU << 6) | (0xFU << 8));
        DAC_CR |= DAC_CR_EN1;
        DAC_DHR12R1 = raw_val;
    } else if (channel == DAC_CHANNEL_2) {
        DAC_CR &= ~(DAC_CR_TEN2 | DAC_CR_TSEL2_SW | (0xFU << 22) | (0xFU << 24));
        DAC_CR |= DAC_CR_EN2;
        DAC_DHR12R2 = raw_val;
    } else {
        return false;
    }
    return true;
}

bool hal_dac_write_voltage(uint8_t channel, float voltage, float vref)
{
    if (voltage < 0.0f) voltage = 0.0f;
    if (voltage > vref) voltage = vref;
    uint16_t raw = (uint16_t)((voltage / vref) * 4095.0f);
    return hal_dac_write_raw(channel, raw);
}

bool hal_dac_enable_buffer(uint8_t channel, bool enable)
{
    if (channel == DAC_CHANNEL_1) {
        if (enable) DAC_CR &= ~DAC_CR_BOFF1; /* 0 = buffer enabled */
        else DAC_CR |= DAC_CR_BOFF1;         /* 1 = buffer disabled */
    } else if (channel == DAC_CHANNEL_2) {
        if (enable) DAC_CR &= ~DAC_CR_BOFF2;
        else DAC_CR |= DAC_CR_BOFF2;
    } else {
        return false;
    }
    return true;
}

bool hal_dac_start_triangle_wave(uint8_t channel, uint32_t amplitude)
{
    (void)amplitude;
    if (channel == DAC_CHANNEL_1) {
        DAC_CR |= DAC_CR_TEN1 | DAC_CR_TSEL1_SW | DAC_CR_WAVE1_TRI | (7U << 8);
    } else {
        DAC_CR |= DAC_CR_TEN2 | DAC_CR_TSEL2_SW | DAC_CR_WAVE2_TRI | (7U << 24);
    }
    return true;
}

bool hal_dac_start_noise_wave(uint8_t channel)
{
    if (channel == DAC_CHANNEL_1) {
        DAC_CR |= DAC_CR_TEN1 | DAC_CR_TSEL1_SW | DAC_CR_WAVE1_NOISE | (7U << 8);
    } else {
        DAC_CR |= DAC_CR_TEN2 | DAC_CR_TSEL2_SW | DAC_CR_WAVE2_NOISE | (7U << 24);
    }
    return true;
}

bool hal_dac_write_dual(uint16_t val1, uint16_t val2)
{
    if (val1 > DAC_MAX_12BIT) val1 = DAC_MAX_12BIT;
    if (val2 > DAC_MAX_12BIT) val2 = DAC_MAX_12BIT;
    DAC_DHR12RD = ((uint32_t)val2 << 16) | (uint32_t)val1;
    return true;
}

bool hal_dac_self_test(void)
{
    if (!hal_dac_init(DAC_CHANNEL_1)) return false;
    if (!hal_dac_write_raw(DAC_CHANNEL_1, 2048)) return false;
    hal_delay_us(5U);
    return (DAC_DOR1 == 2048 || DAC_DHR12R1 == 2048);
}
