/**
 * hal_dac.h — Generic DAC (Digital-to-Analog Converter) Hardware Abstraction Layer
 * Universal MCU Validation Framework
 */
#ifndef HAL_DAC_H
#define HAL_DAC_H

#include <stdint.h>
#include <stdbool.h>

#define DAC_DEFAULT_VREF 3.3f
#define DAC_MAX_12BIT    4095U

/* DAC Channels */
#define DAC_CHANNEL_1 1U
#define DAC_CHANNEL_2 2U

/* API Functions */
bool hal_dac_init(uint8_t channel);
void hal_dac_deinit(uint8_t channel);
bool hal_dac_write_raw(uint8_t channel, uint16_t raw_val);
bool hal_dac_write_voltage(uint8_t channel, float voltage, float vref);
bool hal_dac_enable_buffer(uint8_t channel, bool enable);
bool hal_dac_start_triangle_wave(uint8_t channel, uint32_t amplitude);
bool hal_dac_start_noise_wave(uint8_t channel);
bool hal_dac_write_dual(uint16_t val1, uint16_t val2);
bool hal_dac_self_test(void);

#endif /* HAL_DAC_H */
