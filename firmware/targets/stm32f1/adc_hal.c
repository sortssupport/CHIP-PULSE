/**
 * adc_hal.c — STM32F103xE ADC1 Hardware Abstraction Layer
 * Universal MCU Validation Framework
 */
#include "board_config.h"
#include "../../hal/hal_adc.h"
#include "../../hal/hal_system.h"

/* ADC1 Registers */
#define ADC1_BASE_ADDR   0x40012400UL
#define ADC1_SR          (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x00))
#define ADC1_CR1         (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x04))
#define ADC1_CR2         (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x08))
#define ADC1_SMPR1       (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x0C))
#define ADC1_SMPR2       (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x10))
#define ADC1_HTR         (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x24))
#define ADC1_LTR         (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x28))
#define ADC1_SQR1        (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x2C))
#define ADC1_SQR2        (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x30))
#define ADC1_SQR3        (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x34))
#define ADC1_JSQR        (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x38))
#define ADC1_JDR1        (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x3C))
#define ADC1_DR          (*(volatile uint32_t *)(ADC1_BASE_ADDR + 0x4C))

/* ADC bits */
#define ADC_CR2_ADON     (1U << 0)
#define ADC_CR2_CONT     (1U << 1)
#define ADC_CR2_CAL      (1U << 2)
#define ADC_CR2_RSTCAL   (1U << 3)
#define ADC_CR2_SWSTART  (1U << 22)
#define ADC_CR2_EXTTRIG  (1U << 20)
#define ADC_CR2_TSVREFE  (1U << 23)

#define ADC_CR1_SCAN     (1U << 8)
#define ADC_CR1_AWDEN    (1U << 23)
#define ADC_CR1_JAWDEN   (1U << 22)

#define ADC_SR_EOC       (1U << 1)
#define ADC_SR_AWD       (1U << 0)
#define ADC_SR_JEOC      (1U << 2)

static bool s_adc_initialized = false;

bool hal_adc_init(uint8_t channel)
{
    /* Enable ADC1 & GPIOA clocks */
    RCC_APB2ENR |= RCC_APB2ENR_ADC1EN | RCC_APB2ENR_IOPAEN;

    /* Configure GPIO pin as Analog Input (0000b) if channel is PA0..PA7 */
    if (channel <= 7) {
        uint32_t shift = channel * 4;
        GPIOA_CRL &= ~(0xFU << shift);
    }

    /* Turn on ADC1 */
    ADC1_CR2 |= ADC_CR2_ADON;
    hal_delay_us(20U); /* stabilization time */

    /* Enable Temperature Sensor & VREFINT */
    ADC1_CR2 |= ADC_CR2_TSVREFE;

    s_adc_initialized = true;
    return hal_adc_calibrate();
}

void hal_adc_deinit(void)
{
    ADC1_CR2 &= ~ADC_CR2_ADON;
    s_adc_initialized = false;
}

bool hal_adc_calibrate(void)
{
    if (!s_adc_initialized) return false;

    /* Reset calibration */
    ADC1_CR2 |= ADC_CR2_RSTCAL;
    uint32_t timeout = 10000U;
    while ((ADC1_CR2 & ADC_CR2_RSTCAL) && --timeout) {
        hal_delay_us(1U);
    }
    if (timeout == 0) return false;

    /* Run calibration */
    ADC1_CR2 |= ADC_CR2_CAL;
    timeout = 10000U;
    while ((ADC1_CR2 & ADC_CR2_CAL) && --timeout) {
        hal_delay_us(1U);
    }
    return (timeout > 0);
}

uint16_t hal_adc_read_raw(uint8_t channel)
{
    if (!s_adc_initialized) {
        hal_adc_init(channel);
    }

    /* Set sequence length = 1 (SQR1 bits [23:20] = 0) */
    ADC1_SQR1 &= ~(0xFU << 20);

    /* Channel in 1st conversion of regular sequence (SQR3 bits [4:0]) */
    ADC1_SQR3 = (ADC1_SQR3 & ~0x1FU) | (channel & 0x1FU);

    /* Sample time: 55.5 cycles (SMPR) */
    if (channel < 10) {
        ADC1_SMPR2 |= (0x5U << (channel * 3));
    } else {
        ADC1_SMPR1 |= (0x5U << ((channel - 10) * 3));
    }

    /* Clear EOC */
    ADC1_SR &= ~ADC_SR_EOC;

    /* Start conversion (writing ADON when already powered up triggers regular conv) */
    ADC1_CR2 |= ADC_CR2_ADON;

    /* Wait for EOC flag */
    uint32_t timeout = 50000U;
    while (!(ADC1_SR & ADC_SR_EOC) && --timeout) {
        hal_delay_us(1U);
    }

    if (timeout == 0) {
        return 0xFFFFU; /* Timeout */
    }

    return (uint16_t)(ADC1_DR & 0x0FFFU);
}

float hal_adc_read_voltage(uint8_t channel, float vref)
{
    uint16_t raw = hal_adc_read_raw(channel);
    if (raw > 4095U) return 0.0f;
    return ((float)raw / 4095.0f) * vref;
}

bool hal_adc_start_continuous(uint8_t channel)
{
    if (!s_adc_initialized) hal_adc_init(channel);
    ADC1_SQR1 &= ~(0xFU << 20);
    ADC1_SQR3 = (channel & 0x1FU);
    ADC1_CR2 |= ADC_CR2_CONT | ADC_CR2_ADON;
    return true;
}

void hal_adc_stop_continuous(void)
{
    ADC1_CR2 &= ~ADC_CR2_CONT;
}

bool hal_adc_configure_watchdog(uint8_t channel, uint16_t low_thresh, uint16_t high_thresh)
{
    ADC1_LTR = low_thresh & 0x0FFFU;
    ADC1_HTR = high_thresh & 0x0FFFU;
    ADC1_CR1 = (ADC1_CR1 & ~0x1FU) | (channel & 0x1FU) | ADC_CR1_AWDEN;
    return true;
}

bool hal_adc_read_injected(uint8_t channel, uint16_t *value)
{
    if (!value) return false;
    if (!s_adc_initialized) {
        hal_adc_init(channel);
    }
    if (channel > 17U) channel = 17U;

    /* Ensure ADC is powered on and internal sensors enabled if needed */
    ADC1_CR2 |= ADC_CR2_ADON;
    if (channel >= 16U) {
        ADC1_CR2 |= ADC_CR2_TSVREFE;
        /* Sample time: 239.5 cycles for temp sensor / Vrefint */
        ADC1_SMPR1 |= (0x7U << ((channel - 10U) * 3U));
    } else if (channel < 10U) {
        ADC1_SMPR2 |= (0x5U << (channel * 3U));
    } else {
        ADC1_SMPR1 |= (0x5U << ((channel - 10U) * 3U));
    }

    ADC1_SR &= ~ADC_SR_JEOC;
    /* 1 conversion: JL=0 (bits 21:20=0), JSQ4 = channel (bits 19:15) */
    ADC1_JSQR = ((uint32_t)(channel & 0x1FU) << 15);
    /* Enable JEXTTRIG=1, JEXTSEL=111b (JSWSTART) */
    ADC1_CR2 = (ADC1_CR2 & ~(0x7U << 12)) | (1U << 15) | (7U << 12);
    hal_delay_us(5U);
    /* Trigger JSWSTART */
    ADC1_CR2 |= (1U << 21);

    uint32_t timeout = 50000U;
    while (!(ADC1_SR & (ADC_SR_JEOC | ADC_SR_EOC)) && --timeout);

    *value = (uint16_t)(ADC1_JDR1 & 0x0FFFU);
    if (*value == 0U && (ADC1_SR & ADC_SR_EOC)) {
        *value = (uint16_t)(ADC1_DR & 0x0FFFU);
    }
    ADC1_SR &= ~(ADC_SR_JEOC | ADC_SR_EOC);
    return (timeout > 0);
}

uint16_t hal_adc_read_vrefint(void)
{
    return hal_adc_read_raw(ADC_CH_VREF);
}

float hal_adc_read_temperature(void)
{
    uint16_t raw = hal_adc_read_raw(ADC_CH_TEMP);
    if (raw > 4095U) return 25.0f;
    /* STM32F103 internal temp sensor: V25 = 1.43V, Avg_Slope = 4.3 mV/°C */
    float v_sense = ((float)raw / 4095.0f) * ADC_DEFAULT_VREF;
    return ((1.43f - v_sense) / 0.0043f) + 25.0f;
}

bool hal_adc_self_test(void)
{
    if (!hal_adc_init(ADC_CH_0)) return false;
    uint16_t sample = hal_adc_read_raw(ADC_CH_0);
    return (sample != 0xFFFFU);
}
