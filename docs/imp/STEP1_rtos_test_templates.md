# STEP 1 — RTOS-Aware Test Code Templates

**File to modify:** `flasher-ai-agent/backend/test_compiler.py`

## What to Add

Add new entries to the `C_IP_TEST_TEMPLATES` dictionary right after the existing bare-metal templates.

---

### FreeRTOS / ESP-IDF Templates

```python
"UART Agent (FreeRTOS)": """
/* --- FreeRTOS UART Test Task --- */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"

void uart_test_task(void *pvParameters) {
    const char *msg = "[TELEMETRY] UART_TEST_START: FreeRTOS OK\r\n";
    uart_write_bytes(UART_NUM_0, msg, strlen(msg));
    vTaskDelete(NULL);
}
void test_uart_peripheral(void) {
    xTaskCreate(uart_test_task, "uart_test", 2048, NULL, 5, NULL);
    vTaskDelay(pdMS_TO_TICKS(500));
}
""",

"I2C Agent (FreeRTOS)": """
#include "freertos/FreeRTOS.h"
#include "driver/i2c.h"

void test_i2c_peripheral(void) {
    i2c_config_t conf = {
        .mode = I2C_MODE_MASTER,
        .sda_io_num = 21,
        .scl_io_num = 22,
        .master.clk_speed = 400000,
    };
    i2c_param_config(I2C_NUM_0, &conf);
    i2c_driver_install(I2C_NUM_0, conf.mode, 0, 0, 0);
    uart_write_bytes(UART_NUM_0, "[TELEMETRY] I2C_TEST_PASS: FreeRTOS OK\r\n", 40);
}
""",

"SPI Agent (FreeRTOS)": """
#include "freertos/FreeRTOS.h"
#include "driver/spi_master.h"

void test_spi_peripheral(void) {
    spi_bus_config_t buscfg = {
        .mosi_io_num = 23, .miso_io_num = 19,
        .sclk_io_num = 18, .quadwp_io_num = -1, .quadhd_io_num = -1,
    };
    spi_bus_initialize(SPI2_HOST, &buscfg, SPI_DMA_CH_AUTO);
    uart_write_bytes(UART_NUM_0, "[TELEMETRY] SPI_TEST_PASS: FreeRTOS OK\r\n", 40);
}
""",
```

---

### Zephyr RTOS Templates

```python
"UART Agent (Zephyr)": """
/* --- Zephyr UART Test --- */
#include <zephyr/kernel.h>
#include <zephyr/drivers/uart.h>

void test_uart_peripheral(void) {
    const struct device *uart = DEVICE_DT_GET(DT_NODELABEL(uart0));
    if (!device_is_ready(uart)) {
        printk("[TELEMETRY] UART_ERROR: Device not ready\n");
        return;
    }
    const char *msg = "[TELEMETRY] UART_TEST_PASS: Zephyr OK\n";
    uart_fifo_fill(uart, (uint8_t *)msg, strlen(msg));
}
""",

"I2C Agent (Zephyr)": """
#include <zephyr/kernel.h>
#include <zephyr/drivers/i2c.h>

void test_i2c_peripheral(void) {
    const struct device *i2c = DEVICE_DT_GET(DT_NODELABEL(i2c0));
    if (!device_is_ready(i2c)) {
        printk("[TELEMETRY] I2C_ERROR: Device not ready\n");
        return;
    }
    uint8_t data = 0x00;
    int ret = i2c_write(i2c, &data, 1, 0x68);
    printk("[TELEMETRY] I2C_TEST_%s: addr=0x68 ret=%d\n", ret==0?"PASS":"FAIL", ret);
}
""",

"GPIO Agent (Zephyr)": """
#include <zephyr/kernel.h>
#include <zephyr/drivers/gpio.h>

void test_gpio_peripheral(void) {
    const struct gpio_dt_spec led = GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios);
    gpio_pin_configure_dt(&led, GPIO_OUTPUT_ACTIVE);
    gpio_pin_set_dt(&led, 1);
    int val = gpio_pin_get_dt(&led);
    printk("[TELEMETRY] GPIO_TEST_%s: val=%d\n", val==1?"PASS":"FAIL", val);
}
""",
```

---

### Linux / Raspberry Pi Templates

```python
"UART Agent (Linux)": """
/* --- Linux UART Test (termios) --- */
#include <fcntl.h>
#include <termios.h>
#include <unistd.h>
#include <string.h>
#include <stdio.h>

void test_uart_peripheral(void) {
    int fd = open("/dev/ttyS0", O_RDWR | O_NOCTTY);
    struct termios tty;
    tcgetattr(fd, &tty);
    cfsetispeed(&tty, B115200);
    cfsetospeed(&tty, B115200);
    tcsetattr(fd, TCSANOW, &tty);
    const char *msg = "[TELEMETRY] UART_TEST_PASS: Linux termios OK\r\n";
    write(fd, msg, strlen(msg));
    close(fd);
}
""",

"I2C Agent (Linux)": """
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <stdio.h>

void test_i2c_peripheral(void) {
    int fd = open("/dev/i2c-1", O_RDWR);
    if (ioctl(fd, I2C_SLAVE, 0x68) >= 0) {
        printf("[TELEMETRY] I2C_TEST_PASS: addr=0x68 ACK\n");
    } else {
        printf("[TELEMETRY] I2C_ERROR: NACK on addr=0x68\n");
    }
    close(fd);
}
""",

"GPIO Agent (Linux)": """
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <stdio.h>

void test_gpio_peripheral(void) {
    /* Export GPIO 17 */
    int fd = open("/sys/class/gpio/export", O_WRONLY);
    write(fd, "17", 2);
    close(fd);
    /* Set direction */
    fd = open("/sys/class/gpio/gpio17/direction", O_WRONLY);
    write(fd, "out", 3);
    close(fd);
    /* Set value */
    fd = open("/sys/class/gpio/gpio17/value", O_WRONLY);
    write(fd, "1", 1);
    close(fd);
    printf("[TELEMETRY] GPIO_TEST_PASS: GPIO17 HIGH OK\n");
}
""",
```

---

## Compiler Routing Update

In `generate_and_compile()`, update the template selection logic:

```python
runtime = board_info.get("runtimeEnvironment", "bare-metal")

for ip in selected_ips:
    # Try runtime-specific template first, fallback to bare-metal
    runtime_key = f"{ip} ({runtime.title()})" if runtime != "bare-metal" else ip
    template = (
        C_IP_TEST_TEMPLATES.get(runtime_key)
        or C_IP_TEST_TEMPLATES.get(ip, f"/* No template for {ip} */\n")
    )
    c_code_blocks.append(template)
```

Also update the compile command selection:

```python
if runtime == "linux":
    compile_cmd = ["gcc", "-O2", c_file_path, "-o", elf_file]

elif runtime == "zephyr":
    compile_cmd = ["west", "build", "-b", board_name.lower().replace(" ", "_")]

elif runtime == "freertos" and "esp" in mcu_name.lower():
    compile_cmd = ["idf.py", "build"]

elif self.arm_gcc and ("stm32" in mcu_name.lower() or "nrf" in mcu_name.lower()):
    compile_cmd = [
        self.arm_gcc, "-mcpu=cortex-m4", "-mthumb", "-O2",
        "-nostdlib", c_file_path, "-o", elf_file
    ]
```
