/**
 * crc16.h — CRC16-CCITT (poly 0x1021, init 0xFFFF)
 */
#ifndef PROTOCOL_CRC16_H
#define PROTOCOL_CRC16_H

#include <stdint.h>
#include <stddef.h>

uint16_t crc16_update(uint16_t crc, uint8_t byte);
uint16_t crc16_buf(const uint8_t *data, size_t len);

#endif /* PROTOCOL_CRC16_H */
