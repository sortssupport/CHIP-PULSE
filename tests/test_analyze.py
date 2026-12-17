import asyncio
import sys

sys.path.append(r'f:\office\main_project\backend\agents\uart-ai-agent\backend')
from llm_service import LLMService

async def main():
    svc = LLMService()
    # force use qwen2.5:7b since we know user has it
    svc.set_model("qwen2.5:7b")
    
    print("Checking health...")
    await svc.check_health()
    print(f"Available: {svc.available}")
    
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
#define PARITY_EVEN 1
#define PARITY_ODD 2
#define STOP_BITS_1 0
#define STOP_BITS_2 1
#define FLOW_CTRL_NONE 0
#define FLOW_CTRL_HW 1
"""
    mock_dts = """
uart0: serial@101f1000 { 
    status = "okay"; 
    current-speed = <115200>;
    interrupts = <1 2>;
    dmas = <&dma0 1>, <&dma0 2>;
    dma-names = "rx", "tx";
};
"""
    print("Sending analyze_bsp request...")
    res = await svc.analyze_bsp(mock_c_code, mock_h_code, mock_dts)
    print("Response:", res)

if __name__ == "__main__":
    asyncio.run(main())
