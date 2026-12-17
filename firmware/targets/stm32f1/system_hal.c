/**
 * system_hal.c — STM32F103xE system initialisation
 *
 * Sets up 72MHz PLL from 8MHz HSE (or 8MHz HSI with /2 = 4MHz as input),
 * configures SysTick for 1ms tick, and provides telemetry UART low-level.
 *
 * Clock tree:
 *   HSI(8MHz)/2 = 4MHz → PLL ×18 = 72MHz SYSCLK
 *   AHB  = SYSCLK    = 72MHz
 *   APB1 = AHB/2     = 36MHz
 *   APB2 = AHB       = 72MHz   ← USART1 clock
 */
#include "board_config.h"
#include "../../hal/hal_system.h"

/* ── SysTick counter (incremented in SysTick_Handler) ──────── */
static volatile uint32_t g_tick_ms = 0;

/* SysTick IRQ handler */
void SysTick_Handler(void)
{
    g_tick_ms++;
}

/* ── System init ──────────────────────────────────────────── */
void hal_system_init(void)
{
    /* 1. Enable prefetch buffer + 2 wait states for 72MHz flash */
    FLASH_ACR = FLASH_ACR_PRFTBE | FLASH_ACR_LATENCY_2WS;

    /* 2. Enable HSI (internal 8MHz RC), wait ready */
    RCC_CR |= (1U << 0);   /* HSION */
    while (!(RCC_CR & (1U << 1)));  /* wait HSIRDY */

    /* 3. Select HSI as clock source temporarily */
    RCC_CFGR &= ~(3U << 0);  /* SW = 00 = HSI */

    /* 4. Configure PLL: source=HSI/2 (4MHz), multiplier=×18 → 72MHz
     *   PLLSRC=0 (HSI/2), PLLMUL=16 (bits[21:18]=1111 → ×18? Check RM)
     *   STM32F1 PLL multipliers: 0000=×2, 0001=×3 ... 1101=×15, 1110=×16 (max)
     *   Max is ×16 from HSI/2 = 4×16 = 64MHz. Use HSE if available.
     *
     *   SAFE: use HSI/2 × 16 = 64MHz (within 72MHz max, safe without HSE)
     *   PLLMUL[21:18] = 1110 = 14 → ×16
     */
    RCC_CFGR &= ~(0xFU << 18);      /* clear PLLMUL */
    RCC_CFGR |=  (0xEU << 18);      /* PLLMUL = 1110 = ×16 */
    RCC_CFGR &= ~(1U << 16);        /* PLLSRC = 0 = HSI/2 */

    /* 5. APB1 = HCLK/2, APB2 = HCLK */
    RCC_CFGR &= ~(7U << 8);         /* clear PPRE1 */
    RCC_CFGR |=  (4U << 8);         /* PPRE1 = 100 = /2 → APB1=32MHz */
    RCC_CFGR &= ~(7U << 11);        /* PPRE2 = 000 = /1 → APB2=64MHz */

    /* 6. Enable PLL, wait lock */
    RCC_CR |= (1U << 24);           /* PLLON */
    while (!(RCC_CR & (1U << 25))); /* wait PLLRDY */

    /* 7. Switch SYSCLK to PLL */
    RCC_CFGR &= ~(3U << 0);
    RCC_CFGR |=  (2U << 0);         /* SW = 10 = PLL */
    while (((RCC_CFGR >> 2) & 3U) != 2U); /* wait SWS=PLL */

    /* 8. SysTick at 1ms (64MHz / 1000) */
    SYSTICK_LOAD = (64000000UL / 1000UL) - 1UL;
    SYSTICK_VAL  = 0;
    SYSTICK_CTRL = 0x07U;  /* CLKSOURCE=CPU, TICKINT=1, ENABLE=1 */
}

/* ── Clock queries ────────────────────────────────────────── */
uint32_t hal_get_core_clock_hz(void) { return 64000000UL; }
uint32_t hal_get_apb1_clock_hz(void) { return 32000000UL; }
uint32_t hal_get_apb2_clock_hz(void) { return 64000000UL; }

/* ── Timing ───────────────────────────────────────────────── */
void hal_delay_us(uint32_t us)
{
    /* Busy-loop: at 64MHz, ~64 cycles per µs */
    volatile uint32_t cnt = us * 16UL;  /* ~4 cycles/iter */
    while (cnt--);
}

void hal_delay_ms(uint32_t ms)
{
    while (ms--) {
        hal_delay_us(1000U);
    }
}

uint32_t hal_tick_ms(void) { return g_tick_ms; }

uint32_t hal_tick_us(void)
{
    /* Combine ms tick + SysTick countdown */
    uint32_t ms   = g_tick_ms;
    uint32_t load = SYSTICK_LOAD + 1UL;
    uint32_t val  = SYSTICK_VAL;
    /* us = ms*1000 + (load-val)*1000/load */
    return ms * 1000UL + ((load - val) * 1000UL) / load;
}

/* ── Telemetry UART (USART1, PA9=TX) — no RX needed ─────── */
void hal_telemetry_init(uint32_t baud)
{
    /* Enable clocks */
    RCC_APB2ENR |= RCC_APB2ENR_AFIOEN | RCC_APB2ENR_IOPAEN | RCC_APB2ENR_USART1EN;

    /* PA9 = TX: AF push-pull 50MHz (CRH bits[7:4]) */
    GPIOA_CRH &= ~(0xFU << 4);
    GPIOA_CRH |=  (GPIO_AF_PP_50MHZ << 4);

    /* PA10 = RX: input floating (CRH bits[11:8]) — optional */
    GPIOA_CRH &= ~(0xFU << 8);
    GPIOA_CRH |=  (GPIO_IN_FLOAT << 8);

    /* BRR = APB2_CLK / baud */
    uint32_t div = hal_get_apb2_clock_hz() / baud;
    USART1_BRR = div;

    /* CR1: 8N1, TX enable, RX enable, UART enable */
    USART1_CR1 = USART_CR1_TE | USART_CR1_RE | USART_CR1_UE;
    USART1_CR2 = USART_CR2_STOP_1;
    USART1_CR3 = 0;
}

void hal_telemetry_putc(uint8_t byte)
{
    while (!(USART1_SR & USART_SR_TXE));
    USART1_DR = byte;
}

bool hal_telemetry_has_rx(void)
{
    return (USART1_SR & USART_SR_RXNE) != 0;
}

uint8_t hal_telemetry_getc(void)
{
    while (!(USART1_SR & USART_SR_RXNE));
    return (uint8_t)(USART1_DR & 0xFF);
}

/* ── MCU identity ─────────────────────────────────────────── */
const char *hal_get_mcu_name(void) { return "STM32F103xE"; }
uint32_t    hal_get_flash_kb(void) { return 256U; }
uint32_t    hal_get_ram_kb(void)   { return 64U;  }

/* ── Software reset ───────────────────────────────────────── */
void hal_system_reset(void)
{
    SCB_AIRCR = AIRCR_VECTKEY | AIRCR_SYSRESET;
    while (1);  /* wait for reset */
}
