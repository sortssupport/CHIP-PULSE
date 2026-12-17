/**
 * board_config.h — STM32F103xE (Cortex-M3, 72MHz, 256KB Flash, 64KB RAM)
 *
 * TELEMETRY UART: USART1  PA9=TX  PA10=RX  (connects to ST-Link VCP → PC)
 * TEST UART:      USART2  PA2=TX  PA3=RX   (physically looped TX→RX)
 */
#ifndef STM32F1_BOARD_CONFIG_H
#define STM32F1_BOARD_CONFIG_H

/* ── MCU identity ─────────────────────────────────────────── */
#define BOARD_MCU_NAME     "STM32F103xE"
#define BOARD_FLASH_KB     256U
#define BOARD_RAM_KB       64U
#define BOARD_CLOCK_HZ     72000000UL   /* 72 MHz after PLL */
#define BOARD_APB1_CLK_HZ  36000000UL   /* APB1 = HCLK/2 */
#define BOARD_APB2_CLK_HZ  72000000UL   /* APB2 = HCLK */

/* ── CMSIS-style register base addresses ─────────────────── */
#define RCC_BASE           0x40021000UL
#define GPIOA_BASE         0x40010800UL
#define USART1_BASE        0x40013800UL   /* APB2 */
#define USART2_BASE        0x40004400UL   /* APB1 */
#define SYSTICK_BASE       0xE000E010UL
#define SCB_BASE           0xE000ED00UL

/* ── RCC register offsets ────────────────────────────────── */
#define RCC_CR             (*(volatile uint32_t *)(RCC_BASE + 0x00))
#define RCC_CFGR           (*(volatile uint32_t *)(RCC_BASE + 0x04))
#define RCC_CIR            (*(volatile uint32_t *)(RCC_BASE + 0x08))
#define RCC_APB2RSTR       (*(volatile uint32_t *)(RCC_BASE + 0x0C))
#define RCC_APB1RSTR       (*(volatile uint32_t *)(RCC_BASE + 0x10))
#define RCC_AHBENR         (*(volatile uint32_t *)(RCC_BASE + 0x14))
#define RCC_APB2ENR        (*(volatile uint32_t *)(RCC_BASE + 0x18))
#define RCC_APB1ENR        (*(volatile uint32_t *)(RCC_BASE + 0x1C))

/* RCC_APB2ENR bits */
#define RCC_APB2ENR_AFIOEN    (1U <<  0)
#define RCC_APB2ENR_IOPAEN    (1U <<  2)
#define RCC_APB2ENR_IOPBEN    (1U <<  3)
#define RCC_APB2ENR_IOPCEN    (1U <<  4)
#define RCC_APB2ENR_ADC1EN    (1U <<  9)
#define RCC_APB2ENR_ADC2EN    (1U << 10)
#define RCC_APB2ENR_TIM1EN    (1U << 11)
#define RCC_APB2ENR_SPI1EN    (1U << 12)
#define RCC_APB2ENR_USART1EN  (1U << 14)
/* RCC_APB1ENR bits */
#define RCC_APB1ENR_TIM2EN    (1U <<  0)
#define RCC_APB1ENR_TIM3EN    (1U <<  1)
#define RCC_APB1ENR_TIM4EN    (1U <<  2)
#define RCC_APB1ENR_USART2EN  (1U << 17)
#define RCC_APB1ENR_CAN1EN    (1U << 25)
#define RCC_APB1ENR_DACEN     (1U << 29)


/* ── SPI1 registers (APB2 base 0x40013000) ───────────────── */
#define SPI1_BASE          0x40013000UL
#define SPI1_CR1           (*(volatile uint32_t *)(SPI1_BASE + 0x00))
#define SPI1_CR2           (*(volatile uint32_t *)(SPI1_BASE + 0x04))
#define SPI1_SR            (*(volatile uint32_t *)(SPI1_BASE + 0x08))
#define SPI1_DR            (*(volatile uint32_t *)(SPI1_BASE + 0x0C))
#define SPI1_CRCPR         (*(volatile uint32_t *)(SPI1_BASE + 0x10))
#define SPI1_RXCRCR        (*(volatile uint32_t *)(SPI1_BASE + 0x14))
#define SPI1_TXCRCR        (*(volatile uint32_t *)(SPI1_BASE + 0x18))

/* SPI_CR1 bits */
#define SPI_CR1_CPHA       (1U << 0)
#define SPI_CR1_CPOL       (1U << 1)
#define SPI_CR1_MSTR       (1U << 2)
#define SPI_CR1_BR_MASK    (7U << 3)
#define SPI_CR1_SPE        (1U << 6)
#define SPI_CR1_LSBFIRST   (1U << 7)
#define SPI_CR1_SSI        (1U << 8)
#define SPI_CR1_SSM        (1U << 9)
#define SPI_CR1_RXONLY     (1U << 10)
#define SPI_CR1_DFF        (1U << 11)
#define SPI_CR1_CRCNEXT    (1U << 12)
#define SPI_CR1_CRCEN      (1U << 13)
#define SPI_CR1_BIDIOE     (1U << 14)
#define SPI_CR1_BIDIMODE   (1U << 15)

/* GPIO Output PP 50MHz */
#define GPIO_OUT_PP_50MHZ  0x3U

/* ── GPIOA registers ─────────────────────────────────────── */
#define GPIOA_CRL  (*(volatile uint32_t *)(GPIOA_BASE + 0x00))  /* PA0-PA7  */
#define GPIOA_CRH  (*(volatile uint32_t *)(GPIOA_BASE + 0x04))  /* PA8-PA15 */
#define GPIOA_IDR  (*(volatile uint32_t *)(GPIOA_BASE + 0x08))
#define GPIOA_ODR  (*(volatile uint32_t *)(GPIOA_BASE + 0x0C))
#define GPIOA_BSRR (*(volatile uint32_t *)(GPIOA_BASE + 0x10))
#define GPIOA_BRR  (*(volatile uint32_t *)(GPIOA_BASE + 0x14))

/* ── GPIOB registers ─────────────────────────────────────── */
#define GPIOB_BASE 0x40010C00UL
#define GPIOB_CRL  (*(volatile uint32_t *)(GPIOB_BASE + 0x00))  /* PB0-PB7  */
#define GPIOB_CRH  (*(volatile uint32_t *)(GPIOB_BASE + 0x04))  /* PB8-PB15 */
#define GPIOB_IDR  (*(volatile uint32_t *)(GPIOB_BASE + 0x08))
#define GPIOB_ODR  (*(volatile uint32_t *)(GPIOB_BASE + 0x0C))
#define GPIOB_BSRR (*(volatile uint32_t *)(GPIOB_BASE + 0x10))
#define GPIOB_BRR  (*(volatile uint32_t *)(GPIOB_BASE + 0x14))

/* GPIO mode/config nibble values for CRL/CRH:
 *   Output AF push-pull 50MHz: 0b1011 = 0xB
 *   Input floating:            0b0100 = 0x4
 *   Input pull-up/pull-down:   0b1000 = 0x8
 */
#define GPIO_AF_PP_50MHZ   0xBU
#define GPIO_IN_FLOAT      0x4U
#define GPIO_IN_PUPD       0x8U

/* ── USART registers (shared layout for USART1 and USART2) ── */
#define USART_SR_OFF    0x00U
#define USART_DR_OFF    0x04U
#define USART_BRR_OFF   0x08U
#define USART_CR1_OFF   0x0CU
#define USART_CR2_OFF   0x10U
#define USART_CR3_OFF   0x14U

#define USART1_SR   (*(volatile uint32_t *)(USART1_BASE + USART_SR_OFF))
#define USART1_DR   (*(volatile uint32_t *)(USART1_BASE + USART_DR_OFF))
#define USART1_BRR  (*(volatile uint32_t *)(USART1_BASE + USART_BRR_OFF))
#define USART1_CR1  (*(volatile uint32_t *)(USART1_BASE + USART_CR1_OFF))
#define USART1_CR2  (*(volatile uint32_t *)(USART1_BASE + USART_CR2_OFF))
#define USART1_CR3  (*(volatile uint32_t *)(USART1_BASE + USART_CR3_OFF))

#define USART2_SR   (*(volatile uint32_t *)(USART2_BASE + USART_SR_OFF))
#define USART2_DR   (*(volatile uint32_t *)(USART2_BASE + USART_DR_OFF))
#define USART2_BRR  (*(volatile uint32_t *)(USART2_BASE + USART_BRR_OFF))
#define USART2_CR1  (*(volatile uint32_t *)(USART2_BASE + USART_CR1_OFF))
#define USART2_CR2  (*(volatile uint32_t *)(USART2_BASE + USART_CR2_OFF))
#define USART2_CR3  (*(volatile uint32_t *)(USART2_BASE + USART_CR3_OFF))

/* USART_SR bits */
#define USART_SR_TXE   (1U << 7)
#define USART_SR_TC    (1U << 6)
#define USART_SR_RXNE  (1U << 5)
#define USART_SR_IDLE  (1U << 4)
#define USART_SR_ORE   (1U << 3)
#define USART_SR_NE    (1U << 2)
#define USART_SR_FE    (1U << 1)
#define USART_SR_PE    (1U << 0)

/* USART_CR1 bits */
#define USART_CR1_UE   (1U << 13)
#define USART_CR1_M    (1U << 12)   /* 0=8bit, 1=9bit */
#define USART_CR1_PCE  (1U << 10)
#define USART_CR1_PS   (1U <<  9)   /* 0=even, 1=odd */
#define USART_CR1_TE   (1U <<  3)
#define USART_CR1_RE   (1U <<  2)
#define USART_CR1_SBK  (1U <<  0)   /* Send Break */

/* USART_CR2 bits */
#define USART_CR2_STOP_1   (0U << 12)
#define USART_CR2_STOP_2   (2U << 12)
#define USART_CR2_STOP_MASK (3U << 12)
#define USART_CR2_LINEN    (1U << 14)

/* ── SysTick ─────────────────────────────────────────────── */
#define SYSTICK_CTRL    (*(volatile uint32_t *)(SYSTICK_BASE + 0x00))
#define SYSTICK_LOAD    (*(volatile uint32_t *)(SYSTICK_BASE + 0x04))
#define SYSTICK_VAL     (*(volatile uint32_t *)(SYSTICK_BASE + 0x08))
#define SYSTICK_CALIB   (*(volatile uint32_t *)(SYSTICK_BASE + 0x0C))

/* ── SCB (for software reset) ────────────────────────────── */
#define SCB_AIRCR       (*(volatile uint32_t *)(SCB_BASE + 0x0C))
#define AIRCR_VECTKEY   0x05FA0000UL
#define AIRCR_SYSRESET  (1U << 2)

/* ── Flash latency (needed before PLL at 72MHz) ──────────── */
#define FLASH_ACR       (*(volatile uint32_t *)0x40022000UL)
#define FLASH_ACR_LATENCY_2WS  0x02U   /* 2 wait states for 72MHz */
#define FLASH_ACR_PRFTBE       (1U << 4)

#endif /* STM32F1_BOARD_CONFIG_H */
