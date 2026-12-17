/**
 * constants.h — Universal MCU Validation Framework
 * Shared timing, buffer, and protocol constants.
 */
#ifndef VALIDATOR_CONSTANTS_H
#define VALIDATOR_CONSTANTS_H

/* ── Firmware identity ────────────────────────────────────── */
#define VAL_FW_VERSION_MAJOR   1
#define VAL_FW_VERSION_MINOR   0
#define VAL_FW_VERSION_PATCH   0
#define VAL_FW_VERSION_STR     "1.0.0"

/* ── Telemetry UART (never tested — always the output port) ─ */
#define TELEMETRY_BAUD         115200UL
#define TELEMETRY_BITS         8
#define TELEMETRY_PARITY       'N'
#define TELEMETRY_STOP         1

/* ── Test UART (loopbacked — the peripheral under test) ─────  */
#define TEST_UART_DEFAULT_BAUD 115200UL

/* ── Timing ──────────────────────────────────────────────── */
#define TIMEOUT_DEFAULT_MS     100U
#define TIMEOUT_LONG_MS        5000U
#define TIMEOUT_STRESS_MS      30000U
#define TIMEOUT_TX_US          200U      /* max wait for TXE flag */
#define TIMEOUT_RX_US          10000U    /* max wait for RXNE flag */

/* ── Buffer sizes ─────────────────────────────────────────── */
#define LOOPBACK_BUF_SIZE      128U
#define PATTERN_BUF_SIZE       64U
#define PACKET_MAX_SIZE        256U
#define STRESS_BYTE_COUNT      10000UL
#define LONG_RUN_BYTE_COUNT    100000UL
#define FUZZ_ITERATIONS        500U
#define JITTER_ITERATIONS      100U
#define THROUGHPUT_DURATION_MS 1000U

/* ── Telemetry packet markers ─────────────────────────────── */
#define PKT_STX                0x7EU
#define PKT_ETX                0x7FU

/* ── Baudrate test set ────────────────────────────────────── */
static const uint32_t BAUD_TEST_SET[] = {
    9600, 19200, 38400, 57600, 115200, 230400, 921600
};
#define BAUD_TEST_COUNT  7U

/* ── Test IDs for UART suite ─────────────────────────────── */
#define UART_TC_INIT           1U
#define UART_TC_CONFIG         2U
#define UART_TC_TX             3U
#define UART_TC_RX             4U
#define UART_TC_LOOPBACK       5U
#define UART_TC_ZERO_PATTERN   6U
#define UART_TC_FF_PATTERN     7U
#define UART_TC_AA_PATTERN     8U
#define UART_TC_55_PATTERN     9U
#define UART_TC_WALKING_ONE    10U
#define UART_TC_WALKING_ZERO   11U
#define UART_TC_RANDOM_DATA    12U
#define UART_TC_PACKET         13U
#define UART_TC_CRC            14U
#define UART_TC_BAUDRATE       15U
#define UART_TC_DATA_BITS      16U
#define UART_TC_PARITY         17U
#define UART_TC_STOP_BITS      18U
#define UART_TC_TIMEOUT        19U
#define UART_TC_BUFFER         20U
#define UART_TC_OVERFLOW       21U
#define UART_TC_OVERRUN        22U
#define UART_TC_FRAMING_ERROR  23U
#define UART_TC_PARITY_ERROR   24U
#define UART_TC_BREAK          25U
#define UART_TC_THROUGHPUT     26U
#define UART_TC_LATENCY        27U
#define UART_TC_JITTER         28U
#define UART_TC_STRESS         29U
#define UART_TC_FUZZ           30U
#define UART_TC_RESET          31U
#define UART_TC_RECOVERY       32U
#define UART_TC_LONG_RUN       33U
#define UART_TC_FINAL_HEALTH   34U

#define UART_TC_COUNT          34U

/* ── Test IDs for SPI suite ──────────────────────────────── */
#define SPI_TC_INIT            1U
#define SPI_TC_CONFIG          2U
#define SPI_TC_TX              3U
#define SPI_TC_RX              4U
#define SPI_TC_LOOPBACK        5U
#define SPI_TC_ZERO_PATTERN    6U
#define SPI_TC_FF_PATTERN      7U
#define SPI_TC_AA_PATTERN      8U
#define SPI_TC_55_PATTERN      9U
#define SPI_TC_WALKING_ONE     10U
#define SPI_TC_WALKING_ZERO    11U
#define SPI_TC_RANDOM_DATA     12U
#define SPI_TC_PACKET          13U
#define SPI_TC_CRC             14U
#define SPI_TC_CLOCK_SPEED     15U
#define SPI_TC_DATA_SIZE       16U
#define SPI_TC_BIT_ORDER       17U
#define SPI_TC_NSS_CS          18U
#define SPI_TC_TIMEOUT         19U
#define SPI_TC_BUFFER          20U
#define SPI_TC_OVERRUN         21U
#define SPI_TC_MODE_FAULT      22U
#define SPI_TC_CRC_ERROR       23U
#define SPI_TC_DMA_TRANSFER    24U
#define SPI_TC_THROUGHPUT      25U
#define SPI_TC_LATENCY         26U
#define SPI_TC_JITTER          27U
#define SPI_TC_STRESS          28U
#define SPI_TC_FUZZ            29U
#define SPI_TC_RESET           30U
#define SPI_TC_RECOVERY        31U
#define SPI_TC_LONG_RUN        32U
#define SPI_TC_FINAL_HEALTH    33U

#define SPI_TC_COUNT           33U

/* ── Test IDs for I2C suite ──────────────────────────────── */
#define I2C_TC_INIT            1U
#define I2C_TC_CONFIG          2U
#define I2C_TC_START_STOP      3U
#define I2C_TC_BUS_SCAN        4U
#define I2C_TC_WRITE_BYTE      5U
#define I2C_TC_READ_BYTE       6U
#define I2C_TC_MULTI_WRITE     7U
#define I2C_TC_MULTI_READ      8U
#define I2C_TC_ACK_NACK        9U
#define I2C_TC_CLOCK_STRETCH   10U
#define I2C_TC_ZERO_PATTERN    11U
#define I2C_TC_FF_PATTERN      12U
#define I2C_TC_AA_PATTERN      13U
#define I2C_TC_55_PATTERN      14U
#define I2C_TC_WALKING_ONE     15U
#define I2C_TC_WALKING_ZERO    16U
#define I2C_TC_RANDOM_DATA     17U
#define I2C_TC_PACKET          18U
#define I2C_TC_SPEED_100K      19U
#define I2C_TC_SPEED_400K      20U
#define I2C_TC_TIMEOUT         21U
#define I2C_TC_ARBITRATION_LOST 22U
#define I2C_TC_BUS_ERROR       23U
#define I2C_TC_PEC_CRC         24U
#define I2C_TC_THROUGHPUT      25U
#define I2C_TC_LATENCY         26U
#define I2C_TC_STRESS          27U
#define I2C_TC_FUZZ            28U
#define I2C_TC_BUS_CLEAR_RESET 29U
#define I2C_TC_FINAL_HEALTH    30U

#define I2C_TC_COUNT           30U

/* ── Test IDs for GPIO suite ─────────────────────────────── */
#define GPIO_TC_INIT           1U
#define GPIO_TC_DIR_OUTPUT     2U
#define GPIO_TC_DIR_INPUT      3U
#define GPIO_TC_PULLUP         4U
#define GPIO_TC_PULLDOWN       5U
#define GPIO_TC_OPEN_DRAIN     6U
#define GPIO_TC_PUSH_PULL      7U
#define GPIO_TC_HIGH_WRITE     8U
#define GPIO_TC_LOW_WRITE      9U
#define GPIO_TC_READ_STATE     10U
#define GPIO_TC_TOGGLE         11U
#define GPIO_TC_FREQ_MAX       12U
#define GPIO_TC_PORT_ATOMIC    13U
#define GPIO_TC_IRQ_RISING     14U
#define GPIO_TC_IRQ_FALLING    15U
#define GPIO_TC_IRQ_BOTH       16U
#define GPIO_TC_DEBOUNCE       17U
#define GPIO_TC_STRESS_TOGGLE  18U
#define GPIO_TC_ANALOG_MODE    19U
#define GPIO_TC_ALT_FUNCTION   20U
#define GPIO_TC_LOCK_REG       21U
#define GPIO_TC_MULTI_PIN_MASK 22U
#define GPIO_TC_LATENCY        23U
#define GPIO_TC_JITTER         24U
#define GPIO_TC_FINAL_HEALTH   25U

#define GPIO_TC_COUNT          25U

/* ── Test IDs for CAN suite ──────────────────────────────── */
#define CAN_TC_INIT            1U
#define CAN_TC_BITRATE_125K    2U
#define CAN_TC_BITRATE_250K    3U
#define CAN_TC_BITRATE_500K    4U
#define CAN_TC_BITRATE_1M      5U
#define CAN_TC_LOOPBACK_TX_RX  6U
#define CAN_TC_STD_ID          7U
#define CAN_TC_EXT_ID          8U
#define CAN_TC_RTR             9U
#define CAN_TC_FILTER_ACCEPT   10U
#define CAN_TC_FILTER_REJECT   11U
#define CAN_TC_ERROR_STATUS    12U
#define CAN_TC_BURST_TX        13U
#define CAN_TC_RECOVERY        14U
#define CAN_TC_FINAL_HEALTH    15U

#define CAN_TC_COUNT           15U

/* ── Test IDs for ADC suite ──────────────────────────────── */
#define ADC_TC_INIT            1U
#define ADC_TC_CALIBRATION     2U
#define ADC_TC_SINGLE_CONV     3U
#define ADC_TC_CONTINUOUS_CONV 4U
#define ADC_TC_SCAN_MODE       5U
#define ADC_TC_SAMPLING_TIME   6U
#define ADC_TC_WATCHDOG_HIGH   7U
#define ADC_TC_WATCHDOG_LOW    8U
#define ADC_TC_INJECTED_CONV   9U
#define ADC_TC_RESOLUTION      10U
#define ADC_TC_DMA_TRANSFER    11U
#define ADC_TC_TEMPERATURE_SENSOR 12U
#define ADC_TC_FINAL_HEALTH    13U

#define ADC_TC_COUNT           13U

/* ── Test IDs for DAC suite ──────────────────────────────── */
#define DAC_TC_INIT            1U
#define DAC_TC_OUT1_VOLTAGE    2U
#define DAC_TC_OUT2_VOLTAGE    3U
#define DAC_TC_BUFFER_ENABLE   4U
#define DAC_TC_WAVE_TRIANGLE   5U
#define DAC_TC_WAVE_NOISE      6U
#define DAC_TC_DUAL_CHANNEL_SYNC 7U
#define DAC_TC_DMA_BURST       8U
#define DAC_TC_SETTLING_TIME   9U
#define DAC_TC_PRECISION_RAMP  10U
#define DAC_TC_FINAL_HEALTH    11U

#define DAC_TC_COUNT           11U

/* ── Test IDs for PWM suite ──────────────────────────────── */
#define PWM_TC_INIT            1U
#define PWM_TC_DUTY_CYCLE_0    2U
#define PWM_TC_DUTY_CYCLE_50   3U
#define PWM_TC_DUTY_CYCLE_100  4U
#define PWM_TC_FREQ_SWEEP      5U
#define PWM_TC_POLARITY_ACTIVE_HIGH 6U
#define PWM_TC_POLARITY_ACTIVE_LOW  7U
#define PWM_TC_DEAD_TIME_INSERTION 8U
#define PWM_TC_BREAK_FUNCTION  9U
#define PWM_TC_COMPLEMENTARY_OUTPUT 10U
#define PWM_TC_ALIGNMENT_CENTER 11U
#define PWM_TC_FINAL_HEALTH    12U

#define PWM_TC_COUNT           12U

#endif /* VALIDATOR_CONSTANTS_H */

