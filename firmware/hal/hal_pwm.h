/**
 * hal_pwm.h — Generic PWM (Pulse-Width Modulation) Hardware Abstraction Layer
 * Universal MCU Validation Framework
 */
#ifndef HAL_PWM_H
#define HAL_PWM_H

#include <stdint.h>
#include <stdbool.h>

#define PWM_DEFAULT_FREQ_HZ 10000UL /* 10 kHz default */

/* PWM Channels */
#define PWM_CHANNEL_1 1U
#define PWM_CHANNEL_2 2U
#define PWM_CHANNEL_3 3U
#define PWM_CHANNEL_4 4U

/* API Functions */
bool hal_pwm_init(uint32_t frequency_hz, uint8_t channel);
void hal_pwm_deinit(uint8_t channel);
bool hal_pwm_set_duty_cycle(uint8_t channel, float duty_percent);
bool hal_pwm_set_frequency(uint32_t frequency_hz);
bool hal_pwm_set_polarity(uint8_t channel, bool active_high);
bool hal_pwm_set_dead_time(uint16_t dead_time_ticks);
bool hal_pwm_enable_complementary(uint8_t channel, bool enable);
bool hal_pwm_enable_break(bool enable);
bool hal_pwm_self_test(void);

#endif /* HAL_PWM_H */
