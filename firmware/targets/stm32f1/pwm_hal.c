/**
 * pwm_hal.c — STM32F103xE TIM1 Advanced Timer PWM Hardware Abstraction Layer
 * Universal MCU Validation Framework
 */
#include "board_config.h"
#include "../../hal/hal_pwm.h"
#include "../../hal/hal_system.h"

/* TIM1 Base and Registers */
#define TIM1_BASE_ADDR   0x40012C00UL
#define TIM1_CR1         (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x00))
#define TIM1_CR2         (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x04))
#define TIM1_DIER        (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x0C))
#define TIM1_SR          (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x10))
#define TIM1_EGR         (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x14))
#define TIM1_CCMR1       (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x18))
#define TIM1_CCMR2       (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x1C))
#define TIM1_CCER        (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x20))
#define TIM1_CNT         (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x24))
#define TIM1_PSC         (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x28))
#define TIM1_ARR         (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x2C))
#define TIM1_CCR1        (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x34))
#define TIM1_CCR2        (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x38))
#define TIM1_CCR3        (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x3C))
#define TIM1_CCR4        (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x40))
#define TIM1_BDTR        (*(volatile uint32_t *)(TIM1_BASE_ADDR + 0x44))

/* Bits */
#define TIM_CR1_CEN      (1U << 0)
#define TIM_CR1_ARPE     (1U << 7)
#define TIM_BDTR_MOE     (1U << 15)
#define TIM_BDTR_BKE     (1U << 12)
#define TIM_CCER_CC1E    (1U << 0)
#define TIM_CCER_CC1P    (1U << 1)
#define TIM_CCER_CC1NE   (1U << 2)
#define TIM_CCER_CC1NP   (1U << 3)
#define TIM_EGR_UG       (1U << 0)

static uint32_t s_current_freq = PWM_DEFAULT_FREQ_HZ;

bool hal_pwm_init(uint32_t frequency_hz, uint8_t channel)
{
    (void)channel;
    /* Enable TIM1, GPIOA and GPIOB clocks */
    RCC_APB2ENR |= RCC_APB2ENR_TIM1EN | RCC_APB2ENR_IOPAEN | RCC_APB2ENR_IOPBEN;

    /* PA8 (TIM1_CH1) Alternate Function Push-Pull 50MHz (0xBU) */
    GPIOA_CRH &= ~(0xFU << 0);
    GPIOA_CRH |= (0xBU << 0);

    /* PB13 (TIM1_CH1N Complementary) Alternate Function Push-Pull 50MHz */
    GPIOB_CRH &= ~(0xFU << 20);
    GPIOB_CRH |= (0xBU << 20);

    /* Stop counter during config */
    TIM1_CR1 &= ~TIM_CR1_CEN;

    /* Configure PWM mode 1 on Channel 1 (OC1M = 110b), Preload enable (OC1PE = 1) */
    TIM1_CCMR1 = (6U << 4) | (1U << 3);

    /* Enable Channel 1 Output */
    TIM1_CCER |= TIM_CCER_CC1E;

    /* Calculate timer prescaler and auto-reload for desired frequency */
    hal_pwm_set_frequency(frequency_hz);

    /* 50% initial duty cycle */
    hal_pwm_set_duty_cycle(channel, 50.0f);

    /* Main Output Enable (MOE) for advanced control timer */
    TIM1_BDTR |= TIM_BDTR_MOE;

    /* Generate update event to reload registers */
    TIM1_EGR |= TIM_EGR_UG;

    /* Enable Counter */
    TIM1_CR1 |= TIM_CR1_CEN | TIM_CR1_ARPE;

    return true;
}

void hal_pwm_deinit(uint8_t channel)
{
    (void)channel;
    TIM1_CCER &= ~(TIM_CCER_CC1E | TIM_CCER_CC1NE);
    TIM1_CR1 &= ~TIM_CR1_CEN;
    TIM1_BDTR &= ~TIM_BDTR_MOE;
}

bool hal_pwm_set_duty_cycle(uint8_t channel, float duty_percent)
{
    (void)channel;
    if (duty_percent < 0.0f) duty_percent = 0.0f;
    if (duty_percent > 100.0f) duty_percent = 100.0f;

    uint32_t arr = TIM1_ARR;
    uint32_t ccr = (uint32_t)(((float)(arr + 1) * duty_percent) / 100.0f);
    if (ccr > arr) ccr = arr;

    TIM1_CCR1 = ccr;
    return true;
}

bool hal_pwm_set_frequency(uint32_t frequency_hz)
{
    if (frequency_hz == 0) return false;
    s_current_freq = frequency_hz;

    /* System clock is 72 MHz */
    uint32_t timer_clk = 72000000UL;
    uint32_t prescaler = 71; /* 1 MHz clock */
    uint32_t arr = (timer_clk / (prescaler + 1) / frequency_hz);
    if (arr > 0) arr -= 1;
    if (arr > 65535UL) {
        prescaler = 719; /* 100 kHz clock */
        arr = (timer_clk / (prescaler + 1) / frequency_hz);
        if (arr > 0) arr -= 1;
    }

    TIM1_PSC = prescaler;
    TIM1_ARR = arr;
    TIM1_EGR |= TIM_EGR_UG;
    return true;
}

bool hal_pwm_set_polarity(uint8_t channel, bool active_high)
{
    (void)channel;
    if (active_high) {
        TIM1_CCER &= ~TIM_CCER_CC1P;
    } else {
        TIM1_CCER |= TIM_CCER_CC1P;
    }
    return true;
}

bool hal_pwm_set_dead_time(uint16_t dead_time_ticks)
{
    if (dead_time_ticks > 255) dead_time_ticks = 255;
    TIM1_BDTR = (TIM1_BDTR & ~0xFFU) | (dead_time_ticks & 0xFFU);
    return true;
}

bool hal_pwm_enable_complementary(uint8_t channel, bool enable)
{
    (void)channel;
    if (enable) {
        TIM1_CCER |= TIM_CCER_CC1NE;
    } else {
        TIM1_CCER &= ~TIM_CCER_CC1NE;
    }
    return true;
}

bool hal_pwm_enable_break(bool enable)
{
    if (enable) {
        TIM1_BDTR |= TIM_BDTR_BKE;
    } else {
        TIM1_BDTR &= ~TIM_BDTR_BKE;
    }
    return true;
}

bool hal_pwm_self_test(void)
{
    if (!hal_pwm_init(10000UL, PWM_CHANNEL_1)) return false;
    hal_pwm_set_duty_cycle(PWM_CHANNEL_1, 50.0f);
    return (TIM1_CR1 & TIM_CR1_CEN) && (TIM1_BDTR & TIM_BDTR_MOE);
}
