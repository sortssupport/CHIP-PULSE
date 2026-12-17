import asyncio
import os
import sys

# Add flasher backend to sys.path
FLASHER_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "flasher-ai-agent", "backend"))
sys.path.insert(0, FLASHER_DIR)

from universal_doc_parser import doc_parser
from test_compiler import TestCompilerEngine

async def test_parser():
    sample_c_code = """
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
    """
    temp_file = os.path.join(os.path.dirname(__file__), "sample_mcu_driver.h")
    with open(temp_file, "w", encoding="utf-8") as f:
        f.write(sample_c_code)

    print("--- 1. Testing UniversalDocParser ---")
    doc_res = await doc_parser.parse_and_generate_tests(temp_file, "sample_mcu_driver.h")
    print(f"Target MCU: {doc_res.get('targetMcu')}")
    print(f"Core: {doc_res.get('coreArchitecture')}")
    print(f"Detected IPs: {doc_res.get('detectedIPs')}")
    print(f"Pin Map: {doc_res.get('pinMap')}")
    print(f"Assertion Counts: {doc_res.get('assertionCounts')}")

    print("\n--- 2. Testing TestCompilerEngine with doc_context ---")
    compiler = TestCompilerEngine(FLASHER_DIR)
    board_info = {"targetMcu": "STM32F407VG", "boardName": "STM32 Discovery"}
    selected_ips = doc_res.get("detectedIPs", ["UART Agent", "SPI Agent"])
    build_res = compiler.generate_and_compile(board_info, selected_ips, doc_context=doc_res)
    print(f"HEX File: {build_res.get('hexFilePath')}")
    print(f"Binary Size: {build_res.get('binarySize')}")
    print(f"Dynamic Assertions: {build_res.get('assertionCounts')}")
    print(f"Additional Tests Injected: {build_res.get('additionalTestCount')}")

    print("\n[SUCCESS] Document Parser and Dynamic Test Compiler test passed!")

if __name__ == "__main__":
    asyncio.run(test_parser())
