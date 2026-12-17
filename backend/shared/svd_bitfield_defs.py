"""CMSIS-SVD Bitfield Definitions for STM32F1 Microcontrollers.

Provides bitfield definitions, bit ranges, descriptions, and enum decoders
for live register inspection over SWD.
"""

from typing import Dict, List, Any

# Bitfield schema:
# name: field name
# bit_offset: bit position (0..31)
# bit_width: width in bits
# description: human-readable explanation

def _gpio_cr_fields(high: bool = False) -> List[Dict[str, Any]]:
    fields = []
    base_pin = 8 if high else 0
    for i in range(8):
        pin = base_pin + i
        offset = i * 4
        fields.append({
            "name": f"MODE{pin}",
            "bit_offset": offset,
            "bit_width": 2,
            "description": f"Pin {pin} speed: 00=Input, 01=10MHz, 10=2MHz, 11=50MHz"
        })
        fields.append({
            "name": f"CNF{pin}",
            "bit_offset": offset + 2,
            "bit_width": 2,
            "description": f"Pin {pin} config: Input(00=Analog, 01=Float, 10=Pull), Output(00=PP, 01=OD, 10=AF-PP, 11=AF-OD)"
        })
    return fields


def _gpio_io_fields(name_prefix: str) -> List[Dict[str, Any]]:
    return [
        {"name": f"{name_prefix}{i}", "bit_offset": i, "bit_width": 1, "description": f"Pin {i} digital logic level"}
        for i in range(16)
    ]


STM32F1_BITFIELDS: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "RCC": {
        "CR": [
            {"name": "PLLRDY", "bit_offset": 25, "bit_width": 1, "description": "PLL clock ready flag"},
            {"name": "PLLON", "bit_offset": 24, "bit_width": 1, "description": "PLL enable"},
            {"name": "CSSON", "bit_offset": 19, "bit_width": 1, "description": "Clock security system enable"},
            {"name": "HSEBYP", "bit_offset": 18, "bit_width": 1, "description": "External high-speed clock bypass"},
            {"name": "HSERDY", "bit_offset": 17, "bit_width": 1, "description": "External high-speed clock ready flag"},
            {"name": "HSEON", "bit_offset": 16, "bit_width": 1, "description": "HSE clock enable"},
            {"name": "HSICAL", "bit_offset": 8, "bit_width": 8, "description": "Internal high-speed clock calibration"},
            {"name": "HSITRIM", "bit_offset": 3, "bit_width": 5, "description": "Internal high-speed clock trimming"},
            {"name": "HSIRDY", "bit_offset": 1, "bit_width": 1, "description": "Internal high-speed clock ready flag"},
            {"name": "HSION", "bit_offset": 0, "bit_width": 1, "description": "Internal high-speed clock enable"},
        ],
        "CFGR": [
            {"name": "MCO", "bit_offset": 24, "bit_width": 3, "description": "Microcontroller clock output selection"},
            {"name": "USBPRE", "bit_offset": 22, "bit_width": 1, "description": "USB prescaler: 0=PLL/1.5, 1=PLL/1"},
            {"name": "PLLMUL", "bit_offset": 18, "bit_width": 4, "description": "PLL multiplication factor (2..16)"},
            {"name": "PLLXTPRE", "bit_offset": 17, "bit_width": 1, "description": "HSE divider for PLL entry: 0=HSE, 1=HSE/2"},
            {"name": "PLLSRC", "bit_offset": 16, "bit_width": 1, "description": "PLL entry clock source: 0=HSI/2, 1=HSE"},
            {"name": "ADCPRE", "bit_offset": 14, "bit_width": 2, "description": "ADC prescaler: PCLK2 divided by 2, 4, 6, 8"},
            {"name": "PPRE2", "bit_offset": 11, "bit_width": 3, "description": "APB high-speed prescaler (APB2)"},
            {"name": "PPRE1", "bit_offset": 8, "bit_width": 3, "description": "APB low-speed prescaler (APB1)"},
            {"name": "HPRE", "bit_offset": 4, "bit_width": 4, "description": "AHB prescaler"},
            {"name": "SWS", "bit_offset": 2, "bit_width": 2, "description": "System clock switch status: 00=HSI, 01=HSE, 10=PLL"},
            {"name": "SW", "bit_offset": 0, "bit_width": 2, "description": "System clock switch: 00=HSI, 01=HSE, 10=PLL"},
        ],
        "APB2ENR": [
            {"name": "USART1EN", "bit_offset": 14, "bit_width": 1, "description": "USART1 clock enable"},
            {"name": "SPI1EN", "bit_offset": 12, "bit_width": 1, "description": "SPI1 clock enable"},
            {"name": "TIM1EN", "bit_offset": 11, "bit_width": 1, "description": "TIM1 timer clock enable"},
            {"name": "ADC2EN", "bit_offset": 10, "bit_width": 1, "description": "ADC2 interface clock enable"},
            {"name": "ADC1EN", "bit_offset": 9, "bit_width": 1, "description": "ADC1 interface clock enable"},
            {"name": "IOPDEN", "bit_offset": 5, "bit_width": 1, "description": "I/O port D clock enable"},
            {"name": "IOPCEN", "bit_offset": 4, "bit_width": 1, "description": "I/O port C clock enable"},
            {"name": "IOPBEN", "bit_offset": 3, "bit_width": 1, "description": "I/O port B clock enable"},
            {"name": "IOPAEN", "bit_offset": 2, "bit_width": 1, "description": "I/O port A clock enable"},
            {"name": "AFIOEN", "bit_offset": 0, "bit_width": 1, "description": "Alternate Function I/O clock enable"},
        ],
        "APB1ENR": [
            {"name": "DACEN", "bit_offset": 29, "bit_width": 1, "description": "DAC interface clock enable"},
            {"name": "PWREN", "bit_offset": 28, "bit_width": 1, "description": "Power interface clock enable"},
            {"name": "BKPEN", "bit_offset": 27, "bit_width": 1, "description": "Backup interface clock enable"},
            {"name": "CAN1EN", "bit_offset": 25, "bit_width": 1, "description": "CAN1 clock enable"},
            {"name": "USBEN", "bit_offset": 23, "bit_width": 1, "description": "USB clock enable"},
            {"name": "I2C2EN", "bit_offset": 22, "bit_width": 1, "description": "I2C2 clock enable"},
            {"name": "I2C1EN", "bit_offset": 21, "bit_width": 1, "description": "I2C1 clock enable"},
            {"name": "USART3EN", "bit_offset": 18, "bit_width": 1, "description": "USART3 clock enable"},
            {"name": "USART2EN", "bit_offset": 17, "bit_width": 1, "description": "USART2 clock enable"},
            {"name": "SPI2EN", "bit_offset": 14, "bit_width": 1, "description": "SPI2 clock enable"},
            {"name": "TIM4EN", "bit_offset": 2, "bit_width": 1, "description": "TIM4 clock enable"},
            {"name": "TIM3EN", "bit_offset": 1, "bit_width": 1, "description": "TIM3 clock enable"},
            {"name": "TIM2EN", "bit_offset": 0, "bit_width": 1, "description": "TIM2 clock enable"},
        ],
        "AHBENR": [
            {"name": "CRCEN", "bit_offset": 6, "bit_width": 1, "description": "CRC calculation unit clock enable"},
            {"name": "FLITFEN", "bit_offset": 4, "bit_width": 1, "description": "FLITF clock enable"},
            {"name": "SRAMEN", "bit_offset": 2, "bit_width": 1, "description": "SRAM interface clock enable"},
            {"name": "DMA2EN", "bit_offset": 1, "bit_width": 1, "description": "DMA2 clock enable"},
            {"name": "DMA1EN", "bit_offset": 0, "bit_width": 1, "description": "DMA1 clock enable"},
        ],
    },
    "TIM1": {
        "CR1": [
            {"name": "CKD", "bit_offset": 8, "bit_width": 2, "description": "Clock division: 00=tDTS=tCK_INT, 01=2x, 10=4x"},
            {"name": "ARPE", "bit_offset": 7, "bit_width": 1, "description": "Auto-reload preload enable"},
            {"name": "CMS", "bit_offset": 5, "bit_width": 2, "description": "Center-aligned mode selection"},
            {"name": "DIR", "bit_offset": 4, "bit_width": 1, "description": "Direction: 0=Upcounter, 1=Downcounter"},
            {"name": "OPM", "bit_offset": 3, "bit_width": 1, "description": "One-pulse mode"},
            {"name": "URS", "bit_offset": 2, "bit_width": 1, "description": "Update request source"},
            {"name": "UDIS", "bit_offset": 1, "bit_width": 1, "description": "Update disable"},
            {"name": "CEN", "bit_offset": 0, "bit_width": 1, "description": "Counter enable: 1=Timer running, 0=Stopped"},
        ],
        "SR": [
            {"name": "BIF", "bit_offset": 7, "bit_width": 1, "description": "Break interrupt flag"},
            {"name": "TIF", "bit_offset": 6, "bit_width": 1, "description": "Trigger interrupt flag"},
            {"name": "COMIF", "bit_offset": 5, "bit_width": 1, "description": "COM interrupt flag"},
            {"name": "CC4IF", "bit_offset": 4, "bit_width": 1, "description": "Capture/Compare 4 interrupt flag"},
            {"name": "CC3IF", "bit_offset": 3, "bit_width": 1, "description": "Capture/Compare 3 interrupt flag"},
            {"name": "CC2IF", "bit_offset": 2, "bit_width": 1, "description": "Capture/Compare 2 interrupt flag"},
            {"name": "CC1IF", "bit_offset": 1, "bit_width": 1, "description": "Capture/Compare 1 interrupt flag"},
            {"name": "UIF", "bit_offset": 0, "bit_width": 1, "description": "Update interrupt flag"},
        ],
        "CCER": [
            {"name": "CC4P", "bit_offset": 13, "bit_width": 1, "description": "Capture/Compare 4 output polarity"},
            {"name": "CC4E", "bit_offset": 12, "bit_width": 1, "description": "Capture/Compare 4 output enable"},
            {"name": "CC3P", "bit_offset": 9, "bit_width": 1, "description": "Capture/Compare 3 output polarity"},
            {"name": "CC3E", "bit_offset": 8, "bit_width": 1, "description": "Capture/Compare 3 output enable"},
            {"name": "CC2P", "bit_offset": 5, "bit_width": 1, "description": "Capture/Compare 2 output polarity"},
            {"name": "CC2E", "bit_offset": 4, "bit_width": 1, "description": "Capture/Compare 2 output enable"},
            {"name": "CC1P", "bit_offset": 1, "bit_width": 1, "description": "Capture/Compare 1 output polarity: 0=High, 1=Low"},
            {"name": "CC1E", "bit_offset": 0, "bit_width": 1, "description": "Capture/Compare 1 output enable (PA8 PWM pin active)"},
        ],
        "BDTR": [
            {"name": "MOE", "bit_offset": 15, "bit_width": 1, "description": "Main output enable: 1=Outputs enabled, 0=Disabled"},
            {"name": "AOE", "bit_offset": 14, "bit_width": 1, "description": "Automatic output enable"},
            {"name": "BKP", "bit_offset": 13, "bit_width": 1, "description": "Break polarity"},
            {"name": "BKE", "bit_offset": 12, "bit_width": 1, "description": "Break enable"},
            {"name": "DTG", "bit_offset": 0, "bit_width": 8, "description": "Dead-time generator setup"},
        ],
        "CNT": [{"name": "CNT", "bit_offset": 0, "bit_width": 16, "description": "Live 16-bit counter value"}],
        "PSC": [{"name": "PSC", "bit_offset": 0, "bit_width": 16, "description": "Prescaler value (divides clock by PSC+1)"}],
        "ARR": [{"name": "ARR", "bit_offset": 0, "bit_width": 16, "description": "Auto-reload period value"}],
        "CCR1": [{"name": "CCR1", "bit_offset": 0, "bit_width": 16, "description": "Capture/compare 1 pulse width value"}],
    },
    "USART1": {
        "SR": [
            {"name": "CTS", "bit_offset": 9, "bit_width": 1, "description": "CTS line flag"},
            {"name": "LBD", "bit_offset": 8, "bit_width": 1, "description": "LIN break detected"},
            {"name": "TXE", "bit_offset": 7, "bit_width": 1, "description": "Transmit data register empty"},
            {"name": "TC", "bit_offset": 6, "bit_width": 1, "description": "Transmission complete"},
            {"name": "RXNE", "bit_offset": 5, "bit_width": 1, "description": "Read data register not empty"},
            {"name": "IDLE", "bit_offset": 4, "bit_width": 1, "description": "IDLE line detected"},
            {"name": "ORE", "bit_offset": 3, "bit_width": 1, "description": "Overrun error"},
            {"name": "NE", "bit_offset": 2, "bit_width": 1, "description": "Noise error flag"},
            {"name": "FE", "bit_offset": 1, "bit_width": 1, "description": "Framing error"},
            {"name": "PE", "bit_offset": 0, "bit_width": 1, "description": "Parity error"},
        ],
        "DR": [{"name": "DR", "bit_offset": 0, "bit_width": 9, "description": "8/9-bit Data value to send or received"}],
        "BRR": [
            {"name": "DIV_Mantissa", "bit_offset": 4, "bit_width": 12, "description": "Baud rate generator mantissa"},
            {"name": "DIV_Fraction", "bit_offset": 0, "bit_width": 4, "description": "Baud rate generator fraction"},
        ],
        "CR1": [
            {"name": "UE", "bit_offset": 13, "bit_width": 1, "description": "USART enable (1=Module ON)"},
            {"name": "M", "bit_offset": 12, "bit_width": 1, "description": "Word length: 0=8 Data bits, 1=9 Data bits"},
            {"name": "WAKE", "bit_offset": 11, "bit_width": 1, "description": "Wakeup method"},
            {"name": "PCE", "bit_offset": 10, "bit_width": 1, "description": "Parity control enable"},
            {"name": "PS", "bit_offset": 9, "bit_width": 1, "description": "Parity selection: 0=Even, 1=Odd"},
            {"name": "PEIE", "bit_offset": 8, "bit_width": 1, "description": "PE interrupt enable"},
            {"name": "TXEIE", "bit_offset": 7, "bit_width": 1, "description": "TXE interrupt enable"},
            {"name": "TCIE", "bit_offset": 6, "bit_width": 1, "description": "Transmission complete interrupt enable"},
            {"name": "RXNEIE", "bit_offset": 5, "bit_width": 1, "description": "RXNE interrupt enable"},
            {"name": "IDLEIE", "bit_offset": 4, "bit_width": 1, "description": "IDLE interrupt enable"},
            {"name": "TE", "bit_offset": 3, "bit_width": 1, "description": "Transmitter enable"},
            {"name": "RE", "bit_offset": 2, "bit_width": 1, "description": "Receiver enable"},
        ],
    },
    "SPI1": {
        "CR1": [
            {"name": "BIDIMODE", "bit_offset": 15, "bit_width": 1, "description": "Bidirectional data mode enable"},
            {"name": "BIDIOE", "bit_offset": 14, "bit_width": 1, "description": "Output enable in bidirectional mode"},
            {"name": "CRCEN", "bit_offset": 13, "bit_width": 1, "description": "Hardware CRC calculation enable"},
            {"name": "DFF", "bit_offset": 11, "bit_width": 1, "description": "Data frame format: 0=8-bit, 1=16-bit"},
            {"name": "RXONLY", "bit_offset": 10, "bit_width": 1, "description": "Receive only mode"},
            {"name": "SSM", "bit_offset": 9, "bit_width": 1, "description": "Software slave management"},
            {"name": "SSI", "bit_offset": 8, "bit_width": 1, "description": "Internal slave select"},
            {"name": "LSBFIRST", "bit_offset": 7, "bit_width": 1, "description": "Frame format: 0=MSB first, 1=LSB first"},
            {"name": "SPE", "bit_offset": 6, "bit_width": 1, "description": "SPI peripheral enable: 1=Enabled"},
            {"name": "BR", "bit_offset": 3, "bit_width": 3, "description": "Baud rate prescaler: 000=fPCLK/2, 001=fPCLK/4 ..."},
            {"name": "MSTR", "bit_offset": 2, "bit_width": 1, "description": "Master selection: 1=Master, 0=Slave"},
            {"name": "CPOL", "bit_offset": 1, "bit_width": 1, "description": "Clock polarity: 0=CK low when idle, 1=CK high"},
            {"name": "CPHA", "bit_offset": 0, "bit_width": 1, "description": "Clock phase: 0=1st transition, 1=2nd transition"},
        ],
        "SR": [
            {"name": "BSY", "bit_offset": 7, "bit_width": 1, "description": "Busy flag"},
            {"name": "OVR", "bit_offset": 6, "bit_width": 1, "description": "Overrun flag"},
            {"name": "MODF", "bit_offset": 5, "bit_width": 1, "description": "Mode fault flag"},
            {"name": "CRCERR", "bit_offset": 4, "bit_width": 1, "description": "CRC error flag"},
            {"name": "TXE", "bit_offset": 1, "bit_width": 1, "description": "Transmit buffer empty"},
            {"name": "RXNE", "bit_offset": 0, "bit_width": 1, "description": "Receive buffer not empty"},
        ],
    },
    "I2C1": {
        "CR1": [
            {"name": "SWRST", "bit_offset": 15, "bit_width": 1, "description": "Software reset"},
            {"name": "ACK", "bit_offset": 10, "bit_width": 1, "description": "Acknowledge enable"},
            {"name": "STOP", "bit_offset": 9, "bit_width": 1, "description": "Stop generation"},
            {"name": "START", "bit_offset": 8, "bit_width": 1, "description": "Start generation"},
            {"name": "NOSTRETCH", "bit_offset": 7, "bit_width": 1, "description": "Clock stretching disable (slave)"},
            {"name": "PE", "bit_offset": 0, "bit_width": 1, "description": "Peripheral enable: 1=I2C ON, 0=Disabled"},
        ],
        "SR1": [
            {"name": "SMBALERT", "bit_offset": 15, "bit_width": 1, "description": "SMBus alert"},
            {"name": "TIMEOUT", "bit_offset": 14, "bit_width": 1, "description": "Timeout or Tlow error"},
            {"name": "AF", "bit_offset": 10, "bit_width": 1, "description": "Acknowledge failure"},
            {"name": "ARLO", "bit_offset": 9, "bit_width": 1, "description": "Arbitration lost"},
            {"name": "BERR", "bit_offset": 8, "bit_width": 1, "description": "Bus error"},
            {"name": "TxE", "bit_offset": 7, "bit_width": 1, "description": "Data register empty (transmitters)"},
            {"name": "RxNE", "bit_offset": 6, "bit_width": 1, "description": "Data register not empty (receivers)"},
            {"name": "STOPF", "bit_offset": 4, "bit_width": 1, "description": "Stop detection (slave)"},
            {"name": "BTF", "bit_offset": 2, "bit_width": 1, "description": "Byte transfer finished"},
            {"name": "ADDR", "bit_offset": 1, "bit_width": 1, "description": "Address matched flag"},
            {"name": "SB", "bit_offset": 0, "bit_width": 1, "description": "Start bit sent flag"},
        ],
        "SR2": [
            {"name": "TRA", "bit_offset": 2, "bit_width": 1, "description": "Transmitter/receiver: 1=Transmitter, 0=Receiver"},
            {"name": "BUSY", "bit_offset": 1, "bit_width": 1, "description": "Bus busy: 1=Communication ongoing on bus"},
            {"name": "MSL", "bit_offset": 0, "bit_width": 1, "description": "Master/slave: 1=Master mode, 0=Slave mode"},
        ],
    },
    "ADC1": {
        "SR": [
            {"name": "STRT", "bit_offset": 4, "bit_width": 1, "description": "Regular channel start flag"},
            {"name": "JSTRT", "bit_offset": 3, "bit_width": 1, "description": "Injected channel start flag"},
            {"name": "JEOC", "bit_offset": 2, "bit_width": 1, "description": "Injected channel end of conversion"},
            {"name": "EOC", "bit_offset": 1, "bit_width": 1, "description": "End of conversion flag"},
            {"name": "AWD", "bit_offset": 0, "bit_width": 1, "description": "Analog watchdog event flag"},
        ],
        "CR2": [
            {"name": "TSVREFE", "bit_offset": 23, "bit_width": 1, "description": "Temperature sensor & VREFINT enable"},
            {"name": "SWSTART", "bit_offset": 22, "bit_width": 1, "description": "Start conversion of regular channels"},
            {"name": "EXTTRIG", "bit_offset": 20, "bit_width": 1, "description": "External trigger conversion mode enable"},
            {"name": "ALIGN", "bit_offset": 11, "bit_width": 1, "description": "Data alignment: 0=Right alignment, 1=Left"},
            {"name": "DMA", "bit_offset": 8, "bit_width": 1, "description": "Direct memory access mode enable"},
            {"name": "CAL", "bit_offset": 2, "bit_width": 1, "description": "A/D Calibration enable"},
            {"name": "RSTCAL", "bit_offset": 1, "bit_width": 1, "description": "Reset calibration"},
            {"name": "ADON", "bit_offset": 0, "bit_width": 1, "description": "A/D converter ON / start conversion"},
        ],
        "DR": [
            {"name": "DATA", "bit_offset": 0, "bit_width": 16, "description": "Converted 12-bit raw analog digital sample"}
        ],
    },
    "DAC1": {
        "CR": [
            {"name": "DMAEN1", "bit_offset": 12, "bit_width": 1, "description": "DAC channel 1 DMA enable"},
            {"name": "BOFF1", "bit_offset": 1, "bit_width": 1, "description": "DAC channel 1 output buffer disable"},
            {"name": "EN1", "bit_offset": 0, "bit_width": 1, "description": "DAC channel 1 enable (PA4 pin)"},
        ],
        "DOR1": [
            {"name": "DACC1DOR", "bit_offset": 0, "bit_width": 12, "description": "DAC channel 1 live analog output value"}
        ],
    },
    "CAN1": {
        "MCR": [
            {"name": "RESET", "bit_offset": 15, "bit_width": 1, "description": "Software master reset"},
            {"name": "ABOM", "bit_offset": 6, "bit_width": 1, "description": "Automatic bus-off management"},
            {"name": "AWUM", "bit_offset": 5, "bit_width": 1, "description": "Automatic wakeup mode"},
            {"name": "NART", "bit_offset": 4, "bit_width": 1, "description": "No automatic retransmission"},
            {"name": "TXFP", "bit_offset": 2, "bit_width": 1, "description": "Transmit FIFO priority"},
            {"name": "SLEEP", "bit_offset": 1, "bit_width": 1, "description": "Sleep mode request"},
            {"name": "INRQ", "bit_offset": 0, "bit_width": 1, "description": "Initialization request"},
        ],
        "MSR": [
            {"name": "RX", "bit_offset": 11, "bit_width": 1, "description": "CAN RX signal status"},
            {"name": "TXM", "bit_offset": 8, "bit_width": 1, "description": "Transmit mode"},
            {"name": "SLAK", "bit_offset": 1, "bit_width": 1, "description": "Sleep acknowledge"},
            {"name": "INAK", "bit_offset": 0, "bit_width": 1, "description": "Initialization acknowledge"},
        ],
    },
    "AFIO": {
        "MAPR": [
            {"name": "SWJ_CFG", "bit_offset": 24, "bit_width": 3, "description": "Serial wire JTAG configuration (SWD/JTAG)"},
            {"name": "CAN_REMAP", "bit_offset": 13, "bit_width": 2, "description": "CAN alternate function remapping"},
            {"name": "TIM4_REMAP", "bit_offset": 12, "bit_width": 1, "description": "TIM4 remapping"},
            {"name": "TIM3_REMAP", "bit_offset": 10, "bit_width": 2, "description": "TIM3 remapping"},
            {"name": "TIM2_REMAP", "bit_offset": 8, "bit_width": 2, "description": "TIM2 remapping"},
            {"name": "TIM1_REMAP", "bit_offset": 6, "bit_width": 2, "description": "TIM1 remapping"},
            {"name": "USART3_REMAP", "bit_offset": 4, "bit_width": 2, "description": "USART3 remapping"},
            {"name": "USART2_REMAP", "bit_offset": 3, "bit_width": 1, "description": "USART2 remapping"},
            {"name": "USART1_REMAP", "bit_offset": 2, "bit_width": 1, "description": "USART1 remapping (0=PA9/PA10, 1=PB6/PB7)"},
            {"name": "I2C1_REMAP", "bit_offset": 1, "bit_width": 1, "description": "I2C1 remapping (0=PB6/PB7, 1=PB8/PB9)"},
            {"name": "SPI1_REMAP", "bit_offset": 0, "bit_width": 1, "description": "SPI1 remapping (0=PA5/6/7, 1=PB3/4/5)"},
        ],
    },
    "GPIOA": {
        "CRL": _gpio_cr_fields(high=False),
        "CRH": _gpio_cr_fields(high=True),
        "IDR": _gpio_io_fields("PA"),
        "ODR": _gpio_io_fields("PA"),
    },
    "GPIOB": {
        "CRL": _gpio_cr_fields(high=False),
        "CRH": _gpio_cr_fields(high=True),
        "IDR": _gpio_io_fields("PB"),
        "ODR": _gpio_io_fields("PB"),
    },
    "GPIOC": {
        "CRL": _gpio_cr_fields(high=False),
        "CRH": _gpio_cr_fields(high=True),
        "IDR": _gpio_io_fields("PC"),
        "ODR": _gpio_io_fields("PC"),
    },
}

# Duplicate peripheral aliases (e.g. USART2, USART3 share USART1 schemas)
STM32F1_BITFIELDS["USART2"] = STM32F1_BITFIELDS["USART1"]
STM32F1_BITFIELDS["USART3"] = STM32F1_BITFIELDS["USART1"]
STM32F1_BITFIELDS["SPI2"] = STM32F1_BITFIELDS["SPI1"]
STM32F1_BITFIELDS["I2C2"] = STM32F1_BITFIELDS["I2C1"]
STM32F1_BITFIELDS["TIM2"] = STM32F1_BITFIELDS["TIM1"]
STM32F1_BITFIELDS["TIM3"] = STM32F1_BITFIELDS["TIM1"]
STM32F1_BITFIELDS["TIM4"] = STM32F1_BITFIELDS["TIM1"]


def decode_register_bitfields(peripheral: str, register_name: str, raw_val: int) -> List[Dict[str, Any]]:
    """Decode 32-bit register value into individual bitfield objects with human descriptions."""
    p_upper = peripheral.upper()
    r_upper = register_name.upper()
    fields_def = STM32F1_BITFIELDS.get(p_upper, {}).get(r_upper, [])
    
    if not fields_def:
        # Fallback generic bitfield extraction (e.g. 4-bit nibbles for unknown registers)
        return [
            {
                "name": f"BITS[{i*4+3}:{i*4}]",
                "bit_offset": i * 4,
                "bit_width": 4,
                "value": (raw_val >> (i * 4)) & 0xF,
                "hex": f"0x{(raw_val >> (i * 4)) & 0xF:X}",
                "description": f"Bits {i*4+3} to {i*4} nibble"
            }
            for i in range(8)
            if ((raw_val >> (i * 4)) & 0xF) > 0 or i == 0
        ]
        
    details = []
    for f in fields_def:
        mask = (1 << f["bit_width"]) - 1
        fval = (raw_val >> f["bit_offset"]) & mask
        details.append({
            "name": f["name"],
            "bit_offset": f["bit_offset"],
            "bit_width": f["bit_width"],
            "value": fval,
            "hex": f"0x{fval:X}",
            "description": f.get("description", "")
        })
    return details

