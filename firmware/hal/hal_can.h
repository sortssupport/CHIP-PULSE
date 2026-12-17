/**
 * hal_can.h — Generic CAN Hardware Abstraction Layer
 */
#ifndef HAL_CAN_H
#define HAL_CAN_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

#define CAN_BITRATE_125K    125000UL
#define CAN_BITRATE_250K    250000UL
#define CAN_BITRATE_500K    500000UL
#define CAN_BITRATE_1000K  1000000UL

typedef struct {
    uint32_t id;
    bool is_extended;
    bool is_rtr;
    uint8_t dlc;
    uint8_t data[8];
} hal_can_msg_t;

/* Capabilities */
#define CAN_CAP_LOOPBACK_SILICON (1U << 0)
#define CAN_CAP_SILENT_MODE      (1U << 1)
#define CAN_CAP_EXTENDED_ID      (1U << 2)
#define CAN_CAP_FILTER_BANK      (1U << 3)
#define CAN_CAP_FIFO_INTERRUPT   (1U << 4)

/* Functions */
bool hal_can_init(uint32_t bitrate, bool loopback_mode);
void hal_can_deinit(void);
bool hal_can_transmit(const hal_can_msg_t *msg, uint32_t timeout_us);
bool hal_can_receive(hal_can_msg_t *msg, uint32_t timeout_us);
bool hal_can_configure_filter(uint8_t bank_idx, uint32_t id_match, uint32_t mask, bool extended);
void hal_can_flush_rx(void);
uint32_t hal_can_get_error_status(void);
void hal_can_enable_interrupts(void);
void hal_can_disable_interrupts(void);

#endif /* HAL_CAN_H */
