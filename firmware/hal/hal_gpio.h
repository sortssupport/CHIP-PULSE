/**
 * hal_gpio.h — Generic GPIO Hardware Abstraction Layer
 */
#ifndef HAL_GPIO_H
#define HAL_GPIO_H

#include <stdint.h>
#include <stdbool.h>

typedef enum {
    GPIO_PORT_A = 0,
    GPIO_PORT_B = 1,
    GPIO_PORT_C = 2,
    GPIO_PORT_D = 3,
} hal_gpio_port_t;

typedef enum {
    GPIO_MODE_INPUT_FLOATING = 0,
    GPIO_MODE_INPUT_PULLUP,
    GPIO_MODE_INPUT_PULLDOWN,
    GPIO_MODE_OUTPUT_PP,
    GPIO_MODE_OUTPUT_OD,
    GPIO_MODE_AF_PP,
    GPIO_MODE_AF_OD,
} hal_gpio_mode_t;

typedef enum {
    EXTI_TRIGGER_RISING = 0,
    EXTI_TRIGGER_FALLING,
    EXTI_TRIGGER_RISING_FALLING,
} hal_exti_trigger_t;

/* Functions */
bool hal_gpio_init_pin(hal_gpio_port_t port, uint8_t pin, hal_gpio_mode_t mode, uint8_t speed_mhz);
void hal_gpio_write_pin(hal_gpio_port_t port, uint8_t pin, bool state);
bool hal_gpio_read_pin(hal_gpio_port_t port, uint8_t pin);
void hal_gpio_toggle_pin(hal_gpio_port_t port, uint8_t pin);
bool hal_gpio_configure_exti(hal_gpio_port_t port, uint8_t pin, hal_exti_trigger_t trigger);
void hal_gpio_enable_irq(uint8_t pin);
void hal_gpio_disable_irq(uint8_t pin);

#endif /* HAL_GPIO_H */
