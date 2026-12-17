# STEP 4 — Linux / Zephyr / FreeRTOS BSP Prompts

**Files to CREATE** in each agent backend prompts folder.

No Python code changes needed — just create new .txt prompt files.

---

## Files to Create

```
uart-ai-agent/backend/prompts/analyze_bsp_linux.txt
uart-ai-agent/backend/prompts/analyze_bsp_zephyr.txt
uart-ai-agent/backend/prompts/analyze_bsp_freertos.txt
i2c-ai-agent/backend/prompts/analyze_bsp_linux.txt
i2c-ai-agent/backend/prompts/analyze_bsp_zephyr.txt
spi-ai-agent/backend/prompts/analyze_bsp_linux.txt
spi-ai-agent/backend/prompts/analyze_bsp_zephyr.txt
gpio-ai-agent/backend/prompts/analyze_bsp_linux.txt
gpio-ai-agent/backend/prompts/analyze_bsp_zephyr.txt
```

---

## analyze_bsp_linux.txt Content (UART example)

```
You are an expert Linux kernel driver engineer analyzing BSP source code
for a UART peripheral running on Linux (Raspberry Pi, i.MX, AM335x, etc.).

Given the following Linux driver files, DTS bindings, and sysfs/procfs
excerpts, extract an exhaustive list of atomic, testable UART features.

## Input

Driver Files:
{driver_files}

Config Files:
{config_files}

Device Tree:
{device_tree}

## Linux UART Feature Extraction Scope

1. TTY / Serial Core Layer
   - uart_driver registration (uart_register_driver)
   - uart_port configuration (uartclk, fifosize, regshift)
   - tty_driver ops (open, close, write, write_room)
   - termios settings (baud rate, parity, stop bits, flow control)

2. DTS / Platform Device Bindings
   - clock-frequency, current-speed DTS properties
   - DMA channel assignment (dmas, dma-names)
   - pinctrl-0 / pinctrl-names binding
   - interrupts cell binding

3. DMA Operations
   - dmaengine_prep_slave_sg() for TX/RX
   - dma_async_issue_pending()
   - DMA cookie completion polling

4. Power Management
   - dev_pm_ops suspend/resume callbacks
   - clk_disable_unprepare on suspend
   - uart_suspend_port / uart_resume_port

5. RS485 / RS422 Mode
   - serial_rs485 struct configuration
   - DE/RE GPIO pin control timing
   - half-duplex turnaround delay

6. Error Handling
   - TTY_BREAK, TTY_FRAME, TTY_PARITY, TTY_OVERRUN flags
   - uart_handle_break()
   - UART_LSR register error bits

## Output

Return only a valid JSON object with this exact schema:

{{
  "features": [
    {{
      "id": "FEAT-001",
      "name": "Feature name",
      "category": "initialization|data_transfer|error_handling|power_management|configuration|dma|advanced_modes",
      "description": "Exact description of what this feature does",
      "registers_involved": ["uart_driver", "uart_port", "termios"],
      "risk_level": "low|medium|high|critical",
      "testable": true
    }}
  ]
}}

Rules:
- Extract AT LEAST 30 distinct features.
- EXTRACT, DO NOT INVENT. Only features present in provided code.
- Return pure JSON only. No markdown. No explanation.
```

---

## analyze_bsp_zephyr.txt Content (UART example)

```
You are an expert Zephyr RTOS driver engineer analyzing BSP source code
for a UART peripheral.

Given the following Zephyr driver files, Kconfig options, and DTS uart
node excerpts, extract testable features.

## Input

Driver Files:
{driver_files}

Config Files:
{config_files}

Device Tree:
{device_tree}

## Zephyr UART Feature Extraction Scope

1. Driver API Implementation
   - uart_driver_api function pointer table
   - poll_in / poll_out implementations
   - fifo_fill / fifo_read implementations
   - irq_tx_enable / irq_rx_enable

2. DTS Node Properties
   - current-speed (baud rate)
   - parity (none/odd/even)
   - stop-bits (1/2)
   - data-bits (5/6/7/8/9)
   - hw-flow-control
   - dmas / dma-names

3. Kconfig Options
   - CONFIG_UART_INTERRUPT_DRIVEN
   - CONFIG_UART_ASYNC_API
   - CONFIG_UART_LINE_CTRL
   - CONFIG_UART_DRV_CMD

4. Async UART API
   - uart_rx_enable / uart_rx_disable
   - uart_tx / uart_tx_abort
   - uart_callback_set

5. Shell Backend
   - CONFIG_SHELL_BACKEND_SERIAL
   - shell_uart driver binding

6. Power Management
   - pm_device_action_cb_t
   - PM_DEVICE_ACTION_SUSPEND/RESUME

## Output

{{
  "features": [
    {{
      "id": "FEAT-001",
      "name": "Feature name",
      "category": "initialization|data_transfer|error_handling|power_management|configuration|dma|advanced_modes",
      "description": "Exact description",
      "registers_involved": ["uart_driver_api", "DTS_node", "Kconfig"],
      "risk_level": "low|medium|high|critical",
      "testable": true
    }}
  ]
}}

Rules:
- Extract AT LEAST 30 distinct features.
- Return pure JSON only.
```

---

## analyze_bsp_freertos.txt Content (UART example)

```
You are an expert FreeRTOS / ESP-IDF embedded engineer analyzing BSP
source code for a UART peripheral running under FreeRTOS.

## Input

Driver Files:
{driver_files}

Config Files:
{config_files}

Device Tree:
{device_tree}

## FreeRTOS UART Feature Extraction Scope

1. Driver Initialization
   - uart_param_config() / uart_driver_install()
   - Ring buffer size (rx/tx buffer)
   - UART port number selection

2. Task-Safe Operations
   - uart_write_bytes() from multiple tasks
   - Queue-based RX (uart_read_bytes with pdMS_TO_TICKS)
   - xQueueReceive from UART event queue

3. DMA Configuration
   - UART_MODE_RS485_HALF_DUPLEX
   - DMA channel in uart_driver_install

4. Event Handling
   - UART_DATA event processing
   - UART_FIFO_OVF recovery
   - UART_FRAME_ERR / UART_PARITY_ERR handling

5. Flow Control
   - UART_HW_FLOWCTRL_CTS_RTS
   - Software flow control (uart_set_sw_flow_ctrl)

## Output

{{
  "features": [
    {{
      "id": "FEAT-001",
      "name": "Feature name",
      "category": "initialization|data_transfer|error_handling|power_management|configuration|dma|advanced_modes",
      "description": "Exact description",
      "registers_involved": ["uart_config_t", "uart_event_type_t"],
      "risk_level": "low|medium|high|critical",
      "testable": true
    }}
  ]
}}
```

---

## Prompt Selection Logic in LLM Service

Add this to each agent llm_service.py:

```python
PROMPT_MAP = {
    "bare-metal":   "analyze_bsp.txt",
    "freertos":     "analyze_bsp_freertos.txt",
    "zephyr":       "analyze_bsp_zephyr.txt",
    "linux":        "analyze_bsp_linux.txt",
    "micropython":  "analyze_bsp.txt",   # fallback for now
    "rt-thread":    "analyze_bsp.txt",   # fallback for now
}

runtime = request_data.get("runtimeEnvironment", "bare-metal")
prompt_filename = PROMPT_MAP.get(runtime, "analyze_bsp.txt")
prompt_path = os.path.join(PROMPTS_DIR, prompt_filename)
```
