/**
 * gpio_hal.c — STM32F103xE GPIO & EXTI HAL implementation
 *
 * GPIO Ports: GPIOA, GPIOB, GPIOC, GPIOD
 * Onboard LED: PC13 (Active LOW)
 * User Button: PA0 (EXTI0, Rising edge)
 * Loopback Pair: PA1 (Output) -> PA2 (Input with EXTI2)
 */
#include "board_config.h"
#include "../../hal/hal_gpio.h"

/* GPIOC Base */
#define GPIOB_BASE       0x40010C00UL
#define GPIOC_BASE       0x40011000UL
#define GPIOD_BASE       0x40011400UL
#define AFIO_BASE        0x40010000UL
#define EXTI_BASE        0x40010400UL

/* Port registers */
#define GPIOB_CRL        (*(volatile uint32_t *)(GPIOB_BASE + 0x00))
#define GPIOB_CRH        (*(volatile uint32_t *)(GPIOB_BASE + 0x04))
#define GPIOB_IDR        (*(volatile uint32_t *)(GPIOB_BASE + 0x08))
#define GPIOB_ODR        (*(volatile uint32_t *)(GPIOB_BASE + 0x0C))
#define GPIOB_BSRR       (*(volatile uint32_t *)(GPIOB_BASE + 0x10))
#define GPIOB_BRR        (*(volatile uint32_t *)(GPIOB_BASE + 0x14))

#define GPIOC_CRH        (*(volatile uint32_t *)(GPIOC_BASE + 0x04))
#define GPIOC_IDR        (*(volatile uint32_t *)(GPIOC_BASE + 0x08))
#define GPIOC_ODR        (*(volatile uint32_t *)(GPIOC_BASE + 0x0C))
#define GPIOC_BSRR       (*(volatile uint32_t *)(GPIOC_BASE + 0x10))
#define GPIOC_BRR        (*(volatile uint32_t *)(GPIOC_BASE + 0x14))

#define GPIOA_BSRR       (*(volatile uint32_t *)(GPIOA_BASE + 0x10))
#define GPIOA_BRR        (*(volatile uint32_t *)(GPIOA_BASE + 0x14))

/* AFIO EXTICR */
#define AFIO_EXTICR1     (*(volatile uint32_t *)(AFIO_BASE + 0x08))
#define AFIO_EXTICR2     (*(volatile uint32_t *)(AFIO_BASE + 0x0C))
#define AFIO_EXTICR3     (*(volatile uint32_t *)(AFIO_BASE + 0x10))
#define AFIO_EXTICR4     (*(volatile uint32_t *)(AFIO_BASE + 0x14))

/* EXTI Registers */
#define EXTI_IMR         (*(volatile uint32_t *)(EXTI_BASE + 0x00))
#define EXTI_EMR         (*(volatile uint32_t *)(EXTI_BASE + 0x04))
#define EXTI_RTSR        (*(volatile uint32_t *)(EXTI_BASE + 0x08))
#define EXTI_FTSR        (*(volatile uint32_t *)(EXTI_BASE + 0x0C))
#define EXTI_SWIER       (*(volatile uint32_t *)(EXTI_BASE + 0x10))
#define EXTI_PR          (*(volatile uint32_t *)(EXTI_BASE + 0x14))

/* RCC Bits */
#define RCC_APB2ENR_IOPCEN (1U << 4)

static uint32_t get_mode_bits(hal_gpio_mode_t mode, uint8_t speed_mhz)
{
    uint32_t speed_bits = 0x3; /* 50MHz default */
    if (speed_mhz <= 2) speed_bits = 0x2;
    else if (speed_mhz <= 10) speed_bits = 0x1;

    switch (mode) {
        case GPIO_MODE_INPUT_FLOATING: return 0x4;
        case GPIO_MODE_INPUT_PULLUP:   return 0x8;
        case GPIO_MODE_INPUT_PULLDOWN: return 0x8;
        case GPIO_MODE_OUTPUT_PP:      return (0x0 << 2) | speed_bits;
        case GPIO_MODE_OUTPUT_OD:      return (0x1 << 2) | speed_bits;
        case GPIO_MODE_AF_PP:          return (0x2 << 2) | speed_bits;
        case GPIO_MODE_AF_OD:          return (0x3 << 2) | speed_bits;
        default:                       return 0x4;
    }
}

bool hal_gpio_init_pin(hal_gpio_port_t port, uint8_t pin, hal_gpio_mode_t mode, uint8_t speed_mhz)
{
    if (pin > 15) return false;
    RCC_APB2ENR |= RCC_APB2ENR_AFIOEN;

    volatile uint32_t *cr;
    uint32_t pos;

    if (port == GPIO_PORT_A) {
        RCC_APB2ENR |= RCC_APB2ENR_IOPAEN;
        cr = (pin < 8) ? &GPIOA_CRL : &GPIOA_CRH;
        pos = (pin % 8) * 4;
    } else if (port == GPIO_PORT_B) {
        RCC_APB2ENR |= RCC_APB2ENR_IOPBEN;
        cr = (pin < 8) ? &GPIOB_CRL : &GPIOB_CRH;
        pos = (pin % 8) * 4;
    } else if (port == GPIO_PORT_C) {
        RCC_APB2ENR |= RCC_APB2ENR_IOPCEN;
        cr = &GPIOC_CRH;
        pos = (pin % 8) * 4;
    } else {
        return false;
    }

    uint32_t bits = get_mode_bits(mode, speed_mhz);
    *cr &= ~(0xFU << pos);
    *cr |= (bits << pos);

    if (mode == GPIO_MODE_INPUT_PULLUP) {
        hal_gpio_write_pin(port, pin, true);
    } else if (mode == GPIO_MODE_INPUT_PULLDOWN) {
        hal_gpio_write_pin(port, pin, false);
    }

    return true;
}

void hal_gpio_write_pin(hal_gpio_port_t port, uint8_t pin, bool state)
{
    if (port == GPIO_PORT_A) {
        if (state) GPIOA_BSRR = (1U << pin);
        else GPIOA_BRR = (1U << pin);
    } else if (port == GPIO_PORT_B) {
        if (state) GPIOB_BSRR = (1U << pin);
        else GPIOB_BRR = (1U << pin);
    } else if (port == GPIO_PORT_C) {
        if (state) GPIOC_BSRR = (1U << pin);
        else GPIOC_BRR = (1U << pin);
    }
}

bool hal_gpio_read_pin(hal_gpio_port_t port, uint8_t pin)
{
    if (port == GPIO_PORT_A) return (GPIOA_IDR & (1U << pin)) != 0;
    if (port == GPIO_PORT_B) return (GPIOB_IDR & (1U << pin)) != 0;
    if (port == GPIO_PORT_C) return (GPIOC_IDR & (1U << pin)) != 0;
    return false;
}

void hal_gpio_toggle_pin(hal_gpio_port_t port, uint8_t pin)
{
    bool cur = hal_gpio_read_pin(port, pin);
    hal_gpio_write_pin(port, pin, !cur);
}

bool hal_gpio_configure_exti(hal_gpio_port_t port, uint8_t pin, hal_exti_trigger_t trigger)
{
    if (pin > 15) return false;

    /* Map EXTI line to Port in AFIO_EXTICR */
    uint32_t cr_idx = pin / 4;
    uint32_t cr_shift = (pin % 4) * 4;
    volatile uint32_t *exticr = &AFIO_EXTICR1 + cr_idx;

    *exticr &= ~(0xFU << cr_shift);
    *exticr |= ((uint32_t)port << cr_shift);

    /* Unmask interrupt */
    EXTI_IMR |= (1U << pin);

    /* Set triggers */
    if (trigger == EXTI_TRIGGER_RISING) {
        EXTI_RTSR |= (1U << pin);
        EXTI_FTSR &= ~(1U << pin);
    } else if (trigger == EXTI_TRIGGER_FALLING) {
        EXTI_FTSR |= (1U << pin);
        EXTI_RTSR &= ~(1U << pin);
    } else {
        EXTI_RTSR |= (1U << pin);
        EXTI_FTSR |= (1U << pin);
    }

    return true;
}
