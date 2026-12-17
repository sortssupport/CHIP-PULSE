/**
 * errors.h — Universal MCU Validation Framework
 * Detailed error codes returned by HAL and test functions.
 */
#ifndef VALIDATOR_ERRORS_H
#define VALIDATOR_ERRORS_H

#define ERR_OK               0x0000U
#define ERR_TIMEOUT          0x0001U
#define ERR_DATA_MISMATCH    0x0002U
#define ERR_OVERRUN          0x0004U
#define ERR_FRAMING          0x0008U
#define ERR_PARITY           0x0010U
#define ERR_NOISE            0x0020U
#define ERR_BUFFER_FULL      0x0040U
#define ERR_TX_FAULT         0x0080U
#define ERR_RX_FAULT         0x0100U
#define ERR_INIT_FAIL        0x0200U
#define ERR_CRC_MISMATCH     0x0400U
#define ERR_FLAG_NOT_SET     0x0800U
#define ERR_FLAG_UNEXPECTED  0x1000U
#define ERR_UNSUPPORTED      0xFFFFU

#endif /* VALIDATOR_ERRORS_H */
