import asyncio
import sys

sys.path.append(r'f:\office\main_project\backend\agents\uart-ai-agent\backend')
from llm_service import LLMService

async def main():
    svc = LLMService()
    
    mock_c_code = """
void uart_init(uint32_t baudrate) { /* configure pins, baud, parity, stop bits */ }
void uart_tx(char c) { /* wait for TXE, send byte */ }
char uart_rx(void) { /* wait for RXNE, read byte */ }
void uart_enable_interrupts(void) { /* enable TXEIE, RXNEIE, PEIE, ERRIE */ }
void uart_isr(void) {
    // handle TX empty
    // handle RX not empty
    // handle overrun error (ORE)
    // handle noise error (NE)
    // handle framing error (FE)
    // handle parity error (PE)
}
void uart_enable_dma(void) { /* configure DMA channels for TX/RX */ }
void uart_set_hw_flow_control(bool rts, bool cts) { /* enable CTS/RTS */ }
void uart_set_power_mode(int mode) { /* low power / sleep mode wake up */ }
void uart_change_baud(uint32_t new_baud) { /* runtime baud rate switch */ }
"""
    mock_h_code = """
#define BAUD_RATE 115200
#define PARITY_NONE 0
"""
    mock_dts = """
uart0: serial@101f1000 { status = "okay"; };
"""
    res = await svc.analyze_bsp(mock_c_code, mock_h_code, mock_dts)
    print("Response:", res)
    if "error" in res:
        print("Raw error:", res)

if __name__ == "__main__":
    asyncio.run(main())
