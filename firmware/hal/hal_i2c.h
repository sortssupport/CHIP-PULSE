/**
 * hal_i2c.h — Generic I2C Hardware Abstraction Layer
 */
#ifndef HAL_I2C_H
#define HAL_I2C_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

#define I2C_SPEED_STANDARD   100000UL  /* 100 kHz */
#define I2C_SPEED_FAST       400000UL  /* 400 kHz */
#define I2C_SPEED_FAST_PLUS 1000000UL  /* 1 MHz */

/* I2C Capabilities */
#define I2C_CAP_STANDARD_MODE   (1U << 0)
#define I2C_CAP_FAST_MODE       (1U << 1)
#define I2C_CAP_FAST_MODE_PLUS  (1U << 2)
#define I2C_CAP_DMA             (1U << 3)
#define I2C_CAP_SMBUS           (1U << 4)
#define I2C_CAP_10BIT_ADDR      (1U << 5)
#define I2C_CAP_CLOCK_STRETCH   (1U << 6)

/* Functions */
bool    hal_i2c_select_instance(uint8_t instance_id); /* 1=I2C1, 2=I2C2 */
uint8_t hal_i2c_get_instance(void);
bool    hal_i2c_init(uint32_t speed_hz);
void hal_i2c_deinit(void);
bool hal_i2c_master_write(uint8_t slave_addr, const uint8_t *buf, size_t len);
bool hal_i2c_master_read(uint8_t slave_addr, uint8_t *buf, size_t len);
/* Address-only probe. true = slave ACK. false = NACK or the bus did not complete. */
bool hal_i2c_probe(uint8_t slave_addr);
bool hal_i2c_recover_bus(void);
uint32_t hal_i2c_get_status(void);
void hal_i2c_enable_interrupts(void);
void hal_i2c_disable_interrupts(void);
void hal_i2c_inject_arlo(void);
void hal_i2c_inject_berr(void);
void hal_i2c_clear_errors(void);
void hal_i2c_set_clock_stretch(bool enable);

#endif /* HAL_I2C_H */
