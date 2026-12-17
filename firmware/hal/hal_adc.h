/**
 * hal_adc.h — Generic ADC (Analog-to-Digital Converter) Hardware Abstraction Layer
 * Universal MCU Validation Framework
 */
#ifndef HAL_ADC_H
#define HAL_ADC_H

#include <stdint.h>
#include <stdbool.h>

#define ADC_DEFAULT_VREF 3.3f
#define ADC_MAX_12BIT    4095U

/* ADC Channels */
#define ADC_CH_0    0U
#define ADC_CH_1    1U
#define ADC_CH_2    2U
#define ADC_CH_3    3U
#define ADC_CH_TEMP 16U
#define ADC_CH_VREF 17U

/* API Functions */
bool     hal_adc_init(uint8_t channel);
void     hal_adc_deinit(void);
bool     hal_adc_calibrate(void);
uint16_t hal_adc_read_raw(uint8_t channel);
float    hal_adc_read_voltage(uint8_t channel, float vref);
bool     hal_adc_start_continuous(uint8_t channel);
void     hal_adc_stop_continuous(void);
bool     hal_adc_configure_watchdog(uint8_t channel, uint16_t low_thresh, uint16_t high_thresh);
bool     hal_adc_read_injected(uint8_t channel, uint16_t *value);
uint16_t hal_adc_read_vrefint(void);
float    hal_adc_read_temperature(void);
bool     hal_adc_self_test(void);

#endif /* HAL_ADC_H */
