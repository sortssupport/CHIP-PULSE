/**
 * can_hal.c — STM32F103xE bxCAN HAL implementation
 *
 * CAN1 peripheral (APB1 base 0x40006400)
 * Pins: PA11 (RX), PA12 (TX) or PB8 (RX), PB9 (TX) via AFIO remap.
 * Supports silicon internal loopback (LBKM) and silent mode (SILM)
 * for testing without external transceiver or with loopback jumpers.
 */
#include "board_config.h"
#include "../../hal/hal_can.h"
#include "../../hal/hal_system.h"

/* bxCAN Base & Registers */
#define CAN1_BASE        0x40006400UL
#define CAN1_MCR         (*(volatile uint32_t *)(CAN1_BASE + 0x000))
#define CAN1_MSR         (*(volatile uint32_t *)(CAN1_BASE + 0x004))
#define CAN1_TSR         (*(volatile uint32_t *)(CAN1_BASE + 0x008))
#define CAN1_RF0R        (*(volatile uint32_t *)(CAN1_BASE + 0x00C))
#define CAN1_RF1R        (*(volatile uint32_t *)(CAN1_BASE + 0x010))
#define CAN1_IER         (*(volatile uint32_t *)(CAN1_BASE + 0x014))
#define CAN1_ESR         (*(volatile uint32_t *)(CAN1_BASE + 0x018))
#define CAN1_BTR         (*(volatile uint32_t *)(CAN1_BASE + 0x01C))

/* Tx Mailbox 0 */
#define CAN1_TI0R        (*(volatile uint32_t *)(CAN1_BASE + 0x180))
#define CAN1_TDT0R       (*(volatile uint32_t *)(CAN1_BASE + 0x184))
#define CAN1_TDL0R       (*(volatile uint32_t *)(CAN1_BASE + 0x188))
#define CAN1_TDH0R       (*(volatile uint32_t *)(CAN1_BASE + 0x18C))

/* Rx FIFO 0 */
#define CAN1_RI0R        (*(volatile uint32_t *)(CAN1_BASE + 0x1B0))
#define CAN1_RDT0R       (*(volatile uint32_t *)(CAN1_BASE + 0x1B4))
#define CAN1_RDL0R       (*(volatile uint32_t *)(CAN1_BASE + 0x1B8))
#define CAN1_RDH0R       (*(volatile uint32_t *)(CAN1_BASE + 0x1BC))

/* Filter Registers */
#define CAN1_FMR         (*(volatile uint32_t *)(CAN1_BASE + 0x200))
#define CAN1_FM1R        (*(volatile uint32_t *)(CAN1_BASE + 0x204))
#define CAN1_FS1R        (*(volatile uint32_t *)(CAN1_BASE + 0x20C))
#define CAN1_FFA1R       (*(volatile uint32_t *)(CAN1_BASE + 0x214))
#define CAN1_FA1R        (*(volatile uint32_t *)(CAN1_BASE + 0x21C))
#define CAN1_F0R1        (*(volatile uint32_t *)(CAN1_BASE + 0x240))
#define CAN1_F0R2        (*(volatile uint32_t *)(CAN1_BASE + 0x244))

/* MCR bits */
#define CAN_MCR_INRQ     (1U << 0)
#define CAN_MCR_SLEEP    (1U << 1)
#define CAN_MCR_TXFP     (1U << 2)
#define CAN_MCR_RFLM     (1U << 3)
#define CAN_MCR_NART     (1U << 4)
#define CAN_MCR_AWUM     (1U << 5)
#define CAN_MCR_ABOM     (1U << 6)
#define CAN_MCR_TTCM     (1U << 7)
#define CAN_MCR_RESET    (1U << 15)

/* MSR bits */
#define CAN_MSR_INAK     (1U << 0)
#define CAN_MSR_SLAK     (1U << 1)

/* BTR bits */
#define CAN_BTR_SILM     (1U << 31)
#define CAN_BTR_LBKM     (1U << 30)

/* TSR bits */
#define CAN_TSR_TME0     (1U << 26)
#define CAN_TSR_TXOK0    (1U << 1)
#define CAN_TSR_RQCP0    (1U << 0)

/* RF0R bits */
#define CAN_RF0R_FMP0    (3U << 0)
#define CAN_RF0R_RFOM0   (1U << 5)
#define CAN_RF0R_FOVR0   (1U << 4)

/* RCC */
#define RCC_APB1ENR_CAN1EN (1U << 25)

static void can1_gpio_init(void)
{
    RCC_APB2ENR |= RCC_APB2ENR_AFIOEN | RCC_APB2ENR_IOPAEN;
    RCC_APB1ENR |= RCC_APB1ENR_CAN1EN;

    /* PA11 = CAN_RX: Input floating (0x4) */
    GPIOA_CRH &= ~(0xFU << 12);
    GPIOA_CRH |=  (GPIO_IN_FLOAT << 12);

    /* PA12 = CAN_TX: AF Push-Pull 50MHz (0xB) */
    GPIOA_CRH &= ~(0xFU << 16);
    GPIOA_CRH |=  (GPIO_AF_PP_50MHZ << 16);
}

bool hal_can_init(uint32_t bitrate, bool loopback_mode)
{
    can1_gpio_init();

    /* Request Initialization mode */
    CAN1_MCR &= ~CAN_MCR_SLEEP;
    CAN1_MCR |= CAN_MCR_INRQ;

    uint32_t timeout = 100000U;
    while (!(CAN1_MSR & CAN_MSR_INAK) && --timeout);
    if (!timeout) return false;

    /* Bit timing: APB1 = 36 MHz
     * For 500kbps: 36MHz / (18 * 4) = 500 kHz (prescaler=4, TS1=12, TS2=5, SJW=1)
     */
    uint32_t prescaler = 4;
    if (bitrate == CAN_BITRATE_125K) prescaler = 16;
    else if (bitrate == CAN_BITRATE_250K) prescaler = 8;
    else if (bitrate == CAN_BITRATE_500K) prescaler = 4;
    else if (bitrate == CAN_BITRATE_1000K) prescaler = 2;

    uint32_t btr = ((prescaler - 1) & 0x3FFU)
                 | (11U << 16)   /* TS1 = 12 tq */
                 | (4U << 20)    /* TS2 = 5 tq */
                 | (0U << 24);   /* SJW = 1 tq */

#ifndef CAN_BTR_SILM
#define CAN_BTR_SILM       (1U << 31)
#endif
#ifndef CAN_BTR_LBKM
#define CAN_BTR_LBKM       (1U << 30)
#endif

    if (loopback_mode) {
        /* Combined Loopback + Silent Mode: provides internal ACK on silicon without external transceiver */
        btr |= (CAN_BTR_LBKM | CAN_BTR_SILM);
    }

    CAN1_BTR = btr;

    /* Filter init: Accept all frames */
    CAN1_FMR |= (1U << 0);       /* FINIT = 1 */
    CAN1_FA1R &= ~(1U << 0);     /* Deactivate filter 0 */
    CAN1_FS1R |= (1U << 0);      /* 32-bit scale */
    CAN1_FM1R &= ~(1U << 0);     /* Mask mode */
    CAN1_F0R1 = 0;               /* ID = 0 */
    CAN1_F0R2 = 0;               /* Mask = 0 (accept all) */
    CAN1_FA1R |= (1U << 0);      /* Activate filter 0 */
    CAN1_FMR &= ~(1U << 0);      /* FINIT = 0 */

    /* Leave init mode */
    CAN1_MCR &= ~CAN_MCR_INRQ;
    timeout = 100000U;
    while ((CAN1_MSR & CAN_MSR_INAK) && --timeout);
    if (!timeout) return false;

    return true;
}

void hal_can_deinit(void)
{
    CAN1_MCR |= CAN_MCR_RESET;
}

bool hal_can_transmit(const hal_can_msg_t *msg, uint32_t timeout_us)
{
    (void)timeout_us;
    if (!(CAN1_TSR & CAN_TSR_TME0)) return false;

    /* Configure mailbox 0 */
    if (msg->is_extended) {
        CAN1_TI0R = (msg->id << 3) | (1U << 2); /* IDE = 1 */
    } else {
        CAN1_TI0R = (msg->id << 21);            /* Standard 11-bit */
    }
    if (msg->is_rtr) CAN1_TI0R |= (1U << 1);

    CAN1_TDT0R = (msg->dlc & 0x0FU);
    CAN1_TDL0R = ((uint32_t)msg->data[3] << 24) | ((uint32_t)msg->data[2] << 16) |
                 ((uint32_t)msg->data[1] << 8)  | (uint32_t)msg->data[0];
    CAN1_TDH0R = ((uint32_t)msg->data[7] << 24) | ((uint32_t)msg->data[6] << 16) |
                 ((uint32_t)msg->data[5] << 8)  | (uint32_t)msg->data[4];

    /* Request transmit */
    CAN1_TI0R |= (1U << 0); /* TXRQ */

    uint32_t timeout = 200000U;
    while (!(CAN1_TSR & CAN_TSR_RQCP0) && --timeout);
    if (!timeout) return false;
    bool ok = (CAN1_TSR & CAN_TSR_TXOK0) != 0;
    CAN1_TSR |= CAN_TSR_RQCP0; /* rc_w1: clear completion flag */
    return ok;
}

bool hal_can_receive(hal_can_msg_t *msg, uint32_t timeout_us)
{
    (void)timeout_us;
    uint32_t timeout = 200000U;
    while (((CAN1_RF0R & CAN_RF0R_FMP0) == 0) && --timeout);
    if (!timeout) return false;

    if (CAN1_RI0R & (1U << 2)) {
        msg->is_extended = true;
        msg->id = (CAN1_RI0R >> 3);
    } else {
        msg->is_extended = false;
        msg->id = (CAN1_RI0R >> 21) & 0x7FFU;
    }
    msg->is_rtr = (CAN1_RI0R & (1U << 1)) != 0;
    msg->dlc = CAN1_RDT0R & 0x0FU;

    uint32_t data_l = CAN1_RDL0R;
    uint32_t data_h = CAN1_RDH0R;
    msg->data[0] = (uint8_t)(data_l & 0xFF);
    msg->data[1] = (uint8_t)((data_l >> 8) & 0xFF);
    msg->data[2] = (uint8_t)((data_l >> 16) & 0xFF);
    msg->data[3] = (uint8_t)((data_l >> 24) & 0xFF);
    msg->data[4] = (uint8_t)(data_h & 0xFF);
    msg->data[5] = (uint8_t)((data_h >> 8) & 0xFF);
    msg->data[6] = (uint8_t)((data_h >> 16) & 0xFF);
    msg->data[7] = (uint8_t)((data_h >> 24) & 0xFF);

    /* Release FIFO output mailbox */
    CAN1_RF0R |= CAN_RF0R_RFOM0;
    uint32_t to = 10000U;
    while ((CAN1_RF0R & CAN_RF0R_RFOM0) && --to);
    return true;
}

void hal_can_flush_rx(void)
{
    while (CAN1_RF0R & CAN_RF0R_FMP0) {
        CAN1_RF0R |= CAN_RF0R_RFOM0;
        uint32_t to = 10000U;
        while ((CAN1_RF0R & CAN_RF0R_RFOM0) && --to);
    }
}

uint32_t hal_can_get_error_status(void)
{
    return CAN1_ESR;
}

bool hal_can_configure_filter(uint8_t bank_idx, uint32_t id_match, uint32_t mask, bool extended)
{
    if (bank_idx >= 14) return false;

    CAN1_FMR |= (1U << 0);                  /* FINIT = 1 */
    CAN1_FA1R &= ~(1U << bank_idx);         /* Deactivate filter */
    CAN1_FS1R |= (1U << bank_idx);          /* 32-bit scale */
    CAN1_FM1R &= ~(1U << bank_idx);         /* Id/Mask mode */
    CAN1_FFA1R &= ~(1U << bank_idx);        /* Assign to FIFO 0 */

    volatile uint32_t *f_reg1 = (volatile uint32_t *)(CAN1_BASE + 0x240 + bank_idx * 8);
    volatile uint32_t *f_reg2 = (volatile uint32_t *)(CAN1_BASE + 0x244 + bank_idx * 8);

    if (extended) {
        *f_reg1 = ((id_match & 0x1FFFFFFFUL) << 3) | (1U << 2);
        *f_reg2 = ((mask & 0x1FFFFFFFUL) << 3) | (1U << 2);
    } else {
        *f_reg1 = ((id_match & 0x7FFUL) << 21);
        *f_reg2 = ((mask & 0x7FFUL) << 21);
    }

    CAN1_FA1R |= (1U << bank_idx);          /* Activate filter */
    CAN1_FMR &= ~(1U << 0);                 /* FINIT = 0 */
    return true;
}

void hal_can_enable_interrupts(void)
{
    CAN1_IER |= (1U << 1);                  /* FMPIE0 */
}

void hal_can_disable_interrupts(void)
{
    CAN1_IER = 0;
}

