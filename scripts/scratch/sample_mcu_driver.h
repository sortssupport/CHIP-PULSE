
    #define STM32F407xx
    #define USART1_TX_PIN GPIO_PIN_9
    #define USART1_RX_PIN GPIO_PIN_10
    #define SPI1_SCK_PIN  GPIO_PIN_5
    #define SPI1_MISO_PIN GPIO_PIN_6
    #define SPI1_MOSI_PIN GPIO_PIN_7
    #define I2C1_SCL_PIN  GPIO_PIN_6
    #define I2C1_SDA_PIN  GPIO_PIN_7

    void init_hardware() {
        uart_init(115200);
        spi_init(10000000);
        i2c_init(400000);
    }
    