# Universal SoC/MCU Board Detection & AI-Driven BSP Validation Architecture

---

## 1. Executive Summary & Repository Deep-Dive

The **BSP-Validation-Agent** is an industrial-grade, multi-agent AI framework engineered to automate embedded firmware and Board Support Package (BSP) driver validation across microcontroller (MCU) and system-on-chip (SoC) platforms. 

The system bridges hardware debug probes, serial communication channels, cross-compilation toolchains, LLM-powered test intelligence, and real-time telemetry analytics into a unified testing dashboard.

```
                                  ┌─────────────────────────────────────────────────────────┐
                                  │            MCU Validation Dashboard (React)             │
                                  │         http://localhost:5173 (Vite + Tailwind/CSS)     │
                                  └─────────────────────────┬───────────────────────────────┘
                                                            │
                                  ┌─────────────────────────┴───────────────────────────────┐
                                  │           Master Orchestrator / Flasher Agent           │
                                  │                 Port 8012 (FastAPI)                     │
                                  └────┬──────────────┬──────────────┬────────────────┬─────┘
                                       │              │              │                │
            ┌──────────────────────────┴┐   ┌─────────┴─────────┐   ┌┴───────────────┐│ ┌───────────────────────────┐
            │   Universal HW Detector   │   │  Test Generator   │   │ Auto-Compiler  ││ │     Universal Flasher     │
            │  (SWD / USB / ROM / COM)  │   │  (LLM + Rules)    │   │ (GCC / Synth)  ││ │ (PyOCD/esptool/avrdude/JLink)│
            └─────────────┬─────────────┘   └───────────────────┘   └────────────────┘│ └─────────────┬─────────────┘
                          │                                                           │               │
  ════════════════════════╪═══════════════════════════════════════════════════════════╪═══════════════╪══════════════════════
  PHYSICAL HARDWARE BUS   │  SWD IDCODE / ROM Handshake / USB VID:PID / VCP Serial   │ Target Flash  │
  ════════════════════════╪═══════════════════════════════════════════════════════════╪═══════════════╪══════════════════════
                          ▼                                                           ▼               ▼
            ┌───────────────────────────────────────────────────────────────────────────────────────────────┐
            │                    Target Microcontroller / SoC Under Test (DUT)                             │
            │   (STM32, ESP32, RP2040, nRF52, ATmega, NXP i.MX, TI CC26xx, Renesas RA, RISC-V CH32V)      │
            └─────────────────────────────────────────┬─────────────────────────────────────────────────────┘
                                                      │ Real-time Telemetry Stream
                                                      ▼
  ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
  │                                    12 Specialized Peripheral AI Agents (FastAPI)                                        │
  ├──────────────────┬──────────────────┬──────────────────┬──────────────────┬──────────────────┬──────────────────────────┤
  │ UART Agent (8000)│ SPI Agent (8001) │ I2C Agent (8002) │ CAN Agent (8003) │ GPIO Agent (8004)│ Ethernet Agent (8005)    │
  ├──────────────────┼──────────────────┼──────────────────┼──────────────────┼──────────────────┼──────────────────────────┤
  │ USB Agent (8006) │ PCIe Agent (8007)│ eMMC Agent (8008)│ HDMI Agent (8009)│ eDP Agent (8010) │ TFT Agent (8011)         │
  └──────────────────┴──────────────────┴──────────────────┴──────────────────┴──────────────────┴──────────────────────────┘
```

---

## 2. Exhaustive Project Structure & File Map

| Component | Path | Port | Core Responsibilities |
|---|---|---|---|
| **Flasher & Discovery Agent** | `flasher-ai-agent/backend/` | `8012` | Live USB/SWD board identification, dynamic C test suite compilation, flash programming via PyOCD / esptool / avrdude / J-Link. |
| **UART AI Agent** | `uart-ai-agent/backend/` | `8000` | Baud rate auto-discovery, framing/parity error injection, loopback validation, RTT telemetry streaming, prompt engineering. |
| **SPI AI Agent** | `spi-ai-agent/backend/` | `8001` | Full-duplex SPI DMA validation, clock phase/polarity verification, chip-select timing analysis. |
| **I2C AI Agent** | `i2c-ai-agent/backend/` | `8002` | Bus scanning (7-bit / 10-bit), clock stretching timeout detection, NACK recovery analysis. |
| **CAN AI Agent** | `can-ai-agent/backend/` | `8003` | CAN 2.0A/B & CAN-FD frame verification, arbitration loss detection, bus-off recovery tracking. |
| **GPIO AI Agent** | `gpio-ai-agent/backend/` | `8004` | Pinmux verification, pull-up/pull-down leakage analysis, ISR edge latency profiling. |
| **Ethernet AI Agent** | `ethernet-ai-agent/backend/`| `8005` | RMII/MII PHY link negotiation, packet CRC drops, DMA ring descriptor exhaustion tests. |
| **USB AI Agent** | `usb-ai-agent/backend/` | `8006` | USB CDC/HID/MSC enumeration, endpoint descriptor parsing, packet stall handling. |
| **PCIe AI Agent** | `pcie-ai-agent/backend/` | `8007` | PCIe Gen1/2/3 link training (LTSSM), AER (Advanced Error Reporting), MSI-X interrupt checks. |
| **eMMC Agent** | `emmc-ai-agent/backend/` | `8008` | SD/eMMC 4-bit/8-bit bus width negotiation, block read/write throughput, wear leveling telemetry. |
| **HDMI / eDP / TFT Agents**| `*-ai-agent/backend/` | `8009-8011` | Display timing, frame-buffer underruns, pixel clock PLL validation. |
| **Dashboard UI** | `mcu-validation-dashboard/` | `5173` | React 18 frontend with interactive real-time telemetry graphs, agent control modals, live logs. |
| **Master Orchestrator** | `start_all_agents.py` | — | Multi-process supervisor launching all 13 backends concurrently in `--mode simulation` or `--mode real`. |

---

## 3. Current Board Detection Architecture & Code Review

### 3.1 `flasher-ai-agent/backend/board_detector.py`
The board detector executes a 3-tier detection pipeline:
1. **Serial Port Enumeration (`serial.tools.list_ports.comports`)**:
   - Parses COM ports and matches USB Vendor ID (VID) and Product ID (PID) against `USB_KNOWN_MAP`.
   - Recognizes ST-Link V2/V2-1/V3 (`0x0483:0x3748/374B/374E`), CH340 (`0x1A86:0x7523`), CP2102 (`0x10C4:0xEA60`), FTDI (`0x0403:0x6001`), ESP32-S3 USB-JTAG (`0x303A:0x1001`), RP2040 Pico (`0x2E8A:0x0005`), and J-Link (`0x1366:0x0101`).
2. **SWD Hardware Register Interrogation (`_identify_mcu_via_swd`)**:
   - Uses `pyocd` to connect directly to the SWD AP (Access Port) without requiring target-specific pack initialization.
   - Sets MEM-AP CSW (`0x00`) to 32-bit transfer size (`0x23000052`).
   - Reads `DBGMCU_IDCODE` at memory address `0xE0042000` through TAR (`0x04`) and DRW (`0x0C`).
   - Extracts `DEV_ID = idcode & 0xFFF` and looks up the exact chip model in `STM32_DEV_ID_MAP` (e.g. `0x413` -> `STM32F407VG`, `0x419` -> `STM32F429ZI`, `0x450` -> `STM32H74x`).
   - Interrogates Flash Size Registers (`0x1FFFF7E0`, `0x1FFF7A22`, `0x1FFF75E0`) to retrieve exact embedded flash capacity in KB.
3. **Windows PnP USB Device Enumeration (`Get-PnpDevice -PresentOnly`)**:
   - Queries Windows Management Instrumentation (WMI) / PowerShell for debug probes that do not instantiate a virtual COM port (e.g. standalone ST-Link V2 on SWD-only pin headers).

### 3.2 `uart-ai-agent/backend/serial_discovery.py`
For devices communicating over UART bridges:
- **Heuristic Baud Discovery (`score_baud`)**: Probes baud rates (`9600` to `921600`) and evaluates:
  - Printable ASCII byte ratio (50% weight).
  - Boot banner regex matching against `mcu_profiles.json` (30% weight).
  - Framing error / UTF-8 replacement character penalty (20% weight).
- **Active Probing (`active_probe`)**: Toggles DTR/RTS lines to trigger an MCU reset/wake event and transmits `\r\n` to capture bootloader/shell banners.

---

## 4. Universal SoC & MCU World Detection Knowledge Base

To detect **any** SoC/MCU in existence—even when connected via generic USB-to-UART bridges or bare SWD/JTAG pins—the framework requires a **Multi-Modal Detection Strategy**:

```
                                  ┌──────────────────────────────────────────────┐
                                  │   Target Connected to Host PC (USB/SWD/UART) │
                                  └──────────────────────┬───────────────────────┘
                                                         │
         ┌───────────────────────────────┬───────────────┴───────────────┬──────────────────────────────┐
         ▼                               ▼                               ▼                              ▼
┌──────────────────┐           ┌──────────────────┐            ┌──────────────────┐           ┌──────────────────┐
│ 1. USB Descriptor│           │ 2. SWD/JTAG Probe│            │ 3. ROM Bootloader│           │ 4. Serial Banner │
│ & DFU Interrogate│           │ (CoreSight/AP)   │            │ Protocol Sync    │           │ & Telemetry RE   │
└────────┬─────────┘           └────────┬─────────┘            └────────┬─────────┘           └────────┬─────────┘
         │                              │                               │                              │
         │ VID:PID, iManufacturer,      │ CPUID, DBGMCU_IDCODE,         │ STM32 0x7F / 0x02,           │ Boot banner regex,
         │ iProduct, iSerial (RP2040,   │ FICR.INFO.PART, DSU.DID,      │ ESP32 0x08 0x00,             │ prompt patterns,
         │ DFU, CMSIS-DAP, J-Link)      │ WCH CH32V ID, RISC-V CSRs    │ AVR STK500 Signatures        │ FreeRTOS / Zephyr
         └──────────────────────────────┼───────────────────────────────┼──────────────────────────────┘
                                        ▼                               ▼
                               ┌──────────────────────────────────────────────────┐
                               │   Unified SoC Identification Engine & Resolver   │
                               │  Exact Part Number + Clock + Flash + SRAM + IPs  │
                               └──────────────────────────────────────────────────┘
```

---

### 4.1 STM32 & ARM Cortex-M Architecture

#### A. CoreSight SWD / JTAG Registers
All ARM Cortex-M devices (M0, M0+, M3, M4, M7, M23, M33, M55, M85) have standard CoreSight System Control Space (SCS) registers accessible via AHB-AP:

| Register Name | Address | Description | Bit Fields / Decoding |
|---|---|---|---|
| **CPUID** | `0xE000ED00` | ARM Core Identification | `[31:24]` Implementer (`0x41` = ARM)<br>`[23:20]` Variant<br>`[19:16]` Architecture (`0xC` = ARMv6-M, `0xF` = ARMv7-M, etc.)<br>`[15:4]` PartNo (`0xC20` = Cortex-M0, `0xC60` = Cortex-M0+, `0xC23` = Cortex-M3, `0xC24` = Cortex-M4, `0xC27` = Cortex-M7, `0xD21` = Cortex-M33) |
| **STM32 DBGMCU_IDCODE** | `0xE0042000` | ST Device ID & Revision | `[11:0]` `DEV_ID` (Unique ST silicon identifier)<br>`[31:16]` `REV_ID` (Silicon revision) |
| **STM32 Unique Device ID (UID)** | `0x1FFF7A10` (F4)<br>`0x1FFFF7E8` (F1)<br>`0x1FFF7590` (L4) | 96-bit Wafer / Lot / Coord ID | 12-byte hardware serial number |
| **STM32 Flash Size Register** | `0x1FFF7A22` (F4)<br>`0x1FFFF7E0` (F1)<br>`0x1FFF75E0` (L4) | Flash Memory Capacity in KB | 16-bit unsigned integer representing exact KB Flash |

#### B. STM32 System Memory ROM Bootloader Protocol (UART / USB DFU)
When `BOOT0 = 1`, the built-in ST ROM bootloader initializes on UART1/UART2/USB:
1. **Auto-Baud Handshake**: Host sends `0x7F`. STM32 responds with `0x79` (ACK).
2. **Get ID Command**: Host sends `0x02 0xFD`.
   - Response: `0x79` (ACK) + byte count `0x01` + 2-byte PID (e.g. `0x04 0x13` for STM32F407) + `0x79` (ACK).
3. **Get Version & Allowed Commands**: Host sends `0x00 0xFF`. Returns bootloader version (e.g. `0x31` = v3.1) and supported commands (Erase, Write, Readout Protect).

---

### 4.2 Espressif Ecosystem (ESP32, ESP32-S2/S3/C3/C6/H2, ESP8266)

#### A. ROM Bootloader Handshake via Serial / USB-JTAG
Espressif chips have a standardized ROM bootloader serial protocol at `115200` baud:
1. **Sync Packet**: Host sends `0x08 0x00 0x00 0x00` followed by 32 bytes of `0x55 0x55...` and a 16-byte delimiter.
2. **Read Register Command (`0x0A`)**:
   - Address `0x40001000` (ESP8266 / ESP32 Magic Value)
   - Address `0x6001A000` (ESP32-C3 / S3 System Registers)
   - Address `0x60007000` (eFuse Controller)

| Silicon Target | Magic Value / Chip Detect | Package / eFuse Registers |
|---|---|---|
| **ESP8266** | `0xFFF0C101` | Single Core Tensilica L106 @ 80/160MHz |
| **ESP32 (Original)** | `0x00F01D83` | Dual Core Xtensa LX6 @ 240MHz, BLE 4.2, Wi-Fi 4 |
| **ESP32-S2** | `0x000007C6` | Single Core Xtensa LX7 @ 240MHz, USB OTG |
| **ESP32-S3** | `0x00000009` | Dual Core Xtensa LX7 + Vector Inst @ 240MHz, USB-JTAG |
| **ESP32-C3** | `0x6921506F` | Single Core 32-bit RISC-V (RV32IMC) @ 160MHz |
| **ESP32-C6** | `0x0DA1806F` | RISC-V @ 160MHz + Wi-Fi 6 (802.11ax) + Zigbee / Thread |
| **ESP32-H2** | `0xCA26806F` | RISC-V @ 96MHz + IEEE 802.15.4 (Thread/Matter) + BLE 5.3 |

#### B. USB Identifiers
- **ESP32-S3 / C3 / C6 Native USB**: VID `0x303A`, PID `0x1001` (ESP USB-JTAG/Serial debug unit).
- **CP2102 / CH340 / FTDI DevKits**: Identified via ROM boot banner `rst:0x1 (POWERON_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)`.

---

### 4.3 Raspberry Pi Silicon (RP2040, RP2350) & SBCs

#### A. RP2040 / RP2350 Microcontrollers
1. **BOOTSEL UF2 Mass Storage Mode**:
   - USB VID: `0x2E8A`, PID: `0x0003`.
   - Mounts as USB MSC storage drive containing virtual file `INFO_UF2.TXT`:
     ```
     UF2 Bootloader v3.0
     Model: Raspberry Pi RP2040
     Board-ID: RPI-RP2
     ```
2. **Native USB CDC Serial / Picoprobe**:
   - USB VID: `0x2E8A`, PID: `0x0004` (Picoprobe SWD interface), `0x0005` (USB CDC serial).
3. **SWD Hardware Identification**:
   - RP2040 CPUID: `0x410CC601` (Dual ARM Cortex-M0+ @ 133MHz).
   - RP2040 `CHIP_INFO` register at `0x40000000`: `CHIP_ID = (reg >> 0) & 0xFFFF` (`0x0000` = RP2040-B0/B1).
   - RP2350 CPUID: `0x410CD200` (Dual ARM Cortex-M33 or Dual Hazard3 RISC-V @ 150MHz).

#### B. Raspberry Pi Single Board Computers (Pi 3B+, 4B, 5, CM4, Zero 2W)
1. **Serial Console Boot Banner**: Reads kernel banner from UART TX (`115200` baud on GPIO 14/15).
2. **Device Tree / ProcFS Interrogation**:
   - Model String: `/proc/device-tree/model` (e.g. `"Raspberry Pi 4 Model B Rev 1.4"`).
   - Hardware Revision Code via Mailbox / `/proc/cpuinfo`:
     - `0xa03111` -> Raspberry Pi 4B (1GB, Sony UK)
     - `0xb03112` -> Raspberry Pi 4B (2GB)
     - `0xc03114` -> Raspberry Pi 4B (4GB)
     - `0xd03115` -> Raspberry Pi 4B (8GB)
     - `0xc04170` -> Raspberry Pi 5 (4GB)
     - `0xd04170` -> Raspberry Pi 5 (8GB)

---

### 4.4 Microchip / Atmel Ecosystem (AVR, SAM)

#### A. AVR (ATmega328P, ATmega2560, ATmega32U4, ATtiny)
1. **Optiboot / STK500 Protocol (via Serial / DTR Reset pulse)**:
   - Host sends `0x30 0x20` (`STK_GET_SIGN_ON`). Bootloader responds `0x14 0x10 0x10 0x14 0x10`.
   - Host sends `0x75 0x20` (`STK_READ_SIGN`). Returns 3-byte signature:
     - `0x1E 0x95 0x0F` -> **ATmega328P** (Arduino Uno, Nano)
     - `0x1E 0x98 0x01` -> **ATmega2560** (Arduino Mega 2560)
     - `0x1E 0x95 0x87` -> **ATmega32U4** (Arduino Leonardo, Pro Micro)
     - `0x1E 0x93 0x0B` -> **ATtiny85**

#### B. SAM Series (SAMD21, SAME54, SAM4S)
- **SWD Device Service Unit (DSU)**: Register `DID` at `0x41002018`:
  - `[31:28]` PROCESSOR (`0x0` = Cortex-M0+, `0x1` = Cortex-M4)
  - `[27:23]` FAMILY (`0x00` = SAMD20, `0x01` = SAMD21, `0x02` = SAMR21, `0x06` = SAME54)
  - `[21:16]` SERIES
  - `[15:12]` DIE
  - `[11:8]` REVISION

---

### 4.5 Nordic Semiconductor (nRF51, nRF52, nRF53, nRF91)

Accessible over SWD via Factory Information Configuration Registers (FICR) at base `0x10000000`:

| Register | Offset | Value / Bitfield Meaning |
|---|---|---|
| **INFO.PART** | `0x10000100` | `0x52832` -> **nRF52832** (Cortex-M4F @ 64MHz)<br>`0x52840` -> **nRF52840** (Cortex-M4F, USB, 802.15.4)<br>`0x52833` -> **nRF52833** (Cortex-M4F, USB)<br>`0x5340` -> **nRF5340** (Dual Cortex-M33) |
| **INFO.VARIANT** | `0x10000104` | ASCII 4-byte string: `QFAA`, `QFAB`, `AAC0` (Packaging & silicon build) |
| **INFO.PACKAGE** | `0x10000108` | `0x2000` = QFN48, `0x2001` = WLCSP |
| **INFO.RAM** | `0x1000010C` | Capacity in KB (e.g. `0x00000100` = 256KB RAM) |
| **INFO.FLASH** | `0x10000110` | Capacity in KB (e.g. `0x00000400` = 1024KB Flash) |

---

### 4.6 NXP Semiconductors (LPC, i.MX RT, Kinetis, S32K)

- **CoreSight SIM_SDID (System Device Identification)** at `0x40048024` for Kinetis / S32K.
- **i.MX RT Crossover MCUs (RT1020, RT1050, RT1060, RT1170)**:
  - Interrogated via NXP ROM Bootloader **sdphost / blhost** commands over USB HID (VID `0x1FC9`, PID `0x0135` / `0x013E`).
  - Command: `blhost -u 0x1fc9,0x0135 get-property 1` -> Returns Chip UUID, Core Clock (600MHz), Internal ROM version.

---

### 4.7 Texas Instruments (MSP430, CC26xx SimpleLink, C2000)

- **MSP430**: BSL (Bootstrap Loader) UART entry sequence (pulsing DTR/RTS) followed by `0x80 0x10` command -> Returns Device ID word (e.g. `0x3881` = MSP430F5529).
- **CC2640 / CC2652 / CC1352 (SimpleLink Wireless)**:
  - JTAG TAP controller responds to ICEPick router `0x0B000000`.
  - ROM Bootloader backdoor enabled on DIO pins (holding pin low on reset invokes serial bootloader at `115200`).

---

### 4.8 RISC-V Ecosystem (WCH CH32V, Bouffalo Lab, GigaDevice GD32V)

- **WCH CH32V003 / CH32V203 / CH32V307 (QingKe RISC-V Cores)**:
  - Detected via WCH-Link debug probe (VID `0x1A86`, PID `0x8010`).
  - Reads CSR (Control and Status Register) `0xFCD` (WCH Vendor Device ID) and `misa` (`0x301` = RV32EC / RV32IMAC).
- **Bouffalo Lab (BL602 / BL702 / BL808 RISC-V + Wi-Fi/BLE)**:
  - Native ROM Bootloader UART sync handshake: Sends `0x55` at `2000000` or `115200` baud. Returns `0x4F 0x4B` (`OK`).
  - Command `0x10` reads BootROM version and Chip ID (`0x0001` = BL602).

---

### 4.9 Universal Debug Probes & Protocol Matrix

| Probe / Bridge | USB VID:PID | Detection Interface | Capabilities | Supported MCUs |
|---|---|---|---|---|
| **ST-Link V2 / V2-1 / V3** | `0x0483:0x3748`<br>`0x0483:0x374B`<br>`0x0483:0x374E` | USB WinUSB / SCSI + VCP | SWD, JTAG, SWO, VCP Serial, Mass Storage Drag-and-Drop | All STM32, generic ARM Cortex-M |
| **SEGGER J-Link (Base/Plus/EDU)** | `0x1366:0x0101`<br>`0x1366:0x1015` | JLinkARM.dll / USB Bulk | SWD, JTAG, SWO, RTT (Real-Time Transfer up to 2MB/s) | ARM Cortex-M/R/A, RISC-V, Renesas, PIC32 |
| **CMSIS-DAP / DAPLink** | `0x0D28:0x0204`<br>`0x1FC9:0x0143` | USB HID / WebUSB + VCP | Standard ARM Debug Access Port protocol | NXP, Nordic, Microchip SAM, RP2040 |
| **ESP-Prog / ESP USB-JTAG** | `0x303A:0x1001`<br>`0x0403:0x6010` | OpenOCD / USB-JTAG | 2-wire JTAG, CDC Serial | ESP32-S3, ESP32-C3, ESP32-C6 |
| **Raspberry Pi Picoprobe** | `0x2E8A:0x0004` | CMSIS-DAP over USB | 2-wire SWD + VCP UART | RP2040, RP2350, STM32, Cortex-M |
| **FTDI (FT232R, FT2232H, FT4232H)** | `0x0403:0x6001`<br>`0x0403:0x6010`<br>`0x0403:0x6011` | D2XX / VCP / MPSSE | High-speed UART, SPI, I2C, JTAG bit-banging | Any SoC with UART or JTAG |
| **WCH (CH340, CH341, CH9102)** | `0x1A86:0x7523`<br>`0x1A86:0x5523` | VCP Serial | UART communication, auto-reset pulse | Arduino, ESP8266, ESP32, STM32 UART ISP |
| **Silicon Labs (CP2102, CP2104)** | `0x10C4:0xEA60` | VCP Serial | UART communication up to 3Mbps | NodeMCU, ESP32, SiLabs EFM32 |

---

## 5. End-to-End Automated BSP Validation Pipeline

The complete pipeline is structured in 6 sequential phases:

```
                                      ┌──────────────────────────────────────────────┐
                                      │   Phase 1: Universal Auto-Discovery & ID     │
                                      │  (Multi-Modal SWD / ROM / USB / Serial)      │
                                      └──────────────────────┬───────────────────────┘
                                                             │
                                                             ▼
                                      ┌──────────────────────────────────────────────┐
                                      │   Phase 2: AI Test Generation & IP Synthesis │
                                      │  (LLM Prompting + Peripheral Driver Mapping) │
                                      └──────────────────────┬───────────────────────┘
                                                             │
                                                             ▼
                                      ┌──────────────────────────────────────────────┐
                                      │   Phase 3: Multi-Target Cross-Compilation    │
                                      │  (GCC Toolchain / Synthetic IntelHEX Engine) │
                                      └──────────────────────┬───────────────────────┘
                                                             │
                                                             ▼
                                      ┌──────────────────────────────────────────────┐
                                      │   Phase 4: Universal Firmware Flash Dumping  │
                                      │  (PyOCD / esptool / avrdude / J-Link CLI)    │
                                      └──────────────────────┬───────────────────────┘
                                                             │
                                                             ▼
                                      ┌──────────────────────────────────────────────┐
                                      │   Phase 5: Real-Time Telemetry Interception  │
                                      │  (Serial VCP / SEGGER RTT / Framing Monitors)│
                                      └──────────────────────┬───────────────────────┘
                                                             │
                                                             ▼
                                      ┌──────────────────────────────────────────────┐
                                      │   Phase 6: AI Anomaly Analysis & Compliance  │
                                      │  (Rule Engine + LLM Root-Cause Diagnostics)  │
                                      └──────────────────────────────────────────────┘
```

---

### Phase 1: Universal Auto-Discovery & Identification
1. **Host Scan**: Host triggers `scan_connected_board(mode="real")`.
2. **Probe Interrogation**:
   - Executes PyOCD SWD AP register scan -> Reads `0xE0042000` (DBGMCU_IDCODE) and `0xE000ED00` (CPUID).
   - If SWD fails, executes ESPTool ROM sync -> Reads ESP chip magic value and eFuse registers.
   - If ROM sync fails, executes AVR Optiboot signature query (`0x75 0x20`).
   - If all probes fail, interrogates serial boot banner with dynamic baud rate scoring.
3. **Hardware Profile Resolution**: Emits canonical JSON containing:
   - `targetMcu`: Exact part number (e.g. `STM32F407VG`, `ESP32-S3`, `RP2040`).
   - `coreArchitecture`: Architecture & clock (e.g. `ARM Cortex-M4 @ 168MHz`).
   - `flashSize` & `sramSize`: Memory map specs.
   - `detectedIPs`: Active peripherals (UART, SPI, I2C, CAN, GPIO, USB, Ethernet, eMMC).
   - `pinMap`: Pin configurations for each test agent.

---

### Phase 2: AI Test Case Generation & Peripheral Driver Code Synthesis
1. The AI Agent inspects the user-provided BSP driver source files (`.c` / `.h`) or loads baseline IP requirements.
2. Invokes LLM Prompt Templates (`analyze_bsp.txt`, `generate_test_cases.txt`, `prioritize_tests.txt`) via Groq / OpenAI / Ollama:
   - **Boundary Tests**: Maximum baud rate transitions, DMA ring-buffer boundary wraps.
   - **Error Handling**: Parity error injection, framing error recovery, I2C bus lockup recovery (clock pulsing 9 SCL cycles), SPI slave desync.
   - **Stress Tests**: Sustained high-throughput telemetry spam to measure buffer overrun rates.
3. Outputs structured JSON test suites containing stimuli, timeout constraints, expected regular expressions, and pass/fail criteria.

---

### Phase 3: Multi-Target Cross-Compilation
1. The `TestCompilerEngine` synthesizes target-specific C test firmware containing:
   - System clock initialization and vector table.
   - Non-blocking telemetry output stubs (`UART_SendString`, `SEGGER_RTT_Write`, or `USB_CDC_Send`).
   - Granular test functions for each selected IP agent (`test_uart_peripheral`, `test_spi_peripheral`, etc.).
2. Cross-compilation router invokes the appropriate toolchain:
   - **ARM Cortex-M**: `arm-none-eabi-gcc -mcpu=cortex-m4 -mthumb -O2 -nostdlib` -> `arm-none-eabi-objcopy -O ihex`.
   - **RISC-V**: `riscv-none-elf-gcc -march=rv32imac -mabi=ilp32`.
   - **ESP32**: `idf.py build` or precompiled test payload injection.
   - **AVR**: `avr-gcc -mmcu=atmega328p -O2` -> `avr-objcopy -O ihex`.
   - **Fallback Mode**: Generates a synthetic IntelHEX binary payload containing valid vector table, entry address, and embedded telemetry records.

---

### Phase 4: Universal Firmware Flash Dumping
1. Invokes the appropriate flashing tool based on detected probe and silicon:
   - **ARM via PyOCD / OpenOCD**:
     ```python
     with ConnectHelper.session_with_chosen_target() as session:
         programmer = FileProgrammer(session)
         programmer.program("test_firmware.hex")
         session.board.target.reset()
     ```
   - **ESP32 via esptool**:
     ```bash
     esptool.py --port COM4 --baud 460800 write_flash 0x10000 test_firmware.bin
     ```
   - **AVR via avrdude**:
     ```bash
     avrdude -c arduino -p m328p -P COM3 -b 115200 -U flash:w:test_firmware.hex:i
     ```
   - **J-Link via JLinkExe / pylink**:
     ```bash
     JLink.exe -device STM32F407VG -if SWD -speed 4000 -autoconnect 1 -CommanderScript flash.jlink
     ```
   - **RP2040 via picotool**:
     ```bash
     picotool load test_firmware.uf2 -f
     ```

---

### Phase 5: Real-Time Telemetry Acquisition & Protocol Stream Monitoring
1. After hardware reset, the target MCU runs `main()` and initiates telemetry transmission.
2. The agent monitors the serial communication channel (`pyserial` or SEGGER RTT):
   - Captures raw telemetry strings (e.g. `[TELEMETRY] UART_TEST_PASS: All Bytes Verified`).
   - Measures Round-Trip Time (RTT) latency in milliseconds.
   - Tracks hardware error metrics: UART Framing Errors, Parity Errors, I2C NACK counts, SPI CRC mismatches, CAN bus-off flags.
3. Broadcasts telemetry logs and metric time-series to the dashboard via SSE (Server-Sent Events) or WebSockets.

---

### Phase 6: AI-Driven Anomaly Detection & BSP Compliance Certification
1. The **Rule Engine** parses telemetry metrics:
   - Evaluates latency thresholds (e.g. RTT > 150ms flags performance degradation).
   - Scans log buffers for fatal tokens (`HardFault_Handler`, `NACK`, `OVERRUN`, `TIMEOUT`).
2. The **LLM Service** evaluates ambiguous failures:
   - Correlates telemetry logs with BSP driver source code.
   - Diagnoses root causes (e.g. missing pull-up resistor on I2C lines, incorrect clock prescaler configuration in RCC register, unhandled DMA half-transfer interrupt).
   - Generates an actionable remediation patch formatted as a unified diff.
3. The dashboard displays the final test report with compliance pass rates, interactive telemetry waveforms, and AI diagnostic summaries.

---

## 6. Comprehensive Summary Table of Supported Silicon

| Family | Vendor | Target Core | SWD / ROM / Identification ID | Flashing Method | Key Validation Agents |
|---|---|---|---|---|---|
| **STM32F0/F1/F2/F3/F4/F7/H7/G0/G4/L0/L4/WB/U5** | STMicroelectronics | Cortex-M0/M0+/M3/M4/M7/M33 | `DBGMCU_IDCODE` (`0xE0042000`) & ROM `0x7F` | PyOCD / OpenOCD / ST-Link CLI / DFU | UART, SPI, I2C, CAN, GPIO, USB, Ethernet, eMMC |
| **ESP32 / ESP32-S2 / ESP32-S3** | Espressif | Xtensa Dual/Single-Core LX6/LX7 | ROM Register `0x40001000` (`0x00F01D83`, `0x00000009`) | esptool.py (460800 baud) | UART, SPI, I2C, GPIO, USB, CAN (TWAI) |
| **ESP32-C3 / ESP32-C6 / ESP32-H2** | Espressif | 32-bit RISC-V | ROM Register `0x6001A000` (`0x6921506F`) | esptool.py / USB-JTAG | UART, SPI, I2C, GPIO, USB |
| **RP2040 / RP2350** | Raspberry Pi | Dual Cortex-M0+ / Dual Cortex-M33 / Hazard3 | CPUID `0x410CC601` & UF2 `INFO_UF2.TXT` | picotool / UF2 Drag & Drop / PyOCD | UART, SPI, I2C, GPIO, USB |
| **Raspberry Pi 3/4/5 / CM4** | Raspberry Pi | ARM Cortex-A53/A72/A76 | `/proc/device-tree/model` & Mailbox Rev | Linux Kernel Driver / SSH / Serial | UART, SPI, I2C, GPIO, PCIe, HDMI, Ethernet, eMMC |
| **ATmega328P / 2560 / 32U4** | Microchip (Atmel) | 8-bit AVR RISC | STK500 Signature (`0x1E 0x95 0x0F`) | avrdude / Optiboot | UART, SPI, I2C, GPIO |
| **SAM D21 / E54 / 4S** | Microchip (Atmel) | Cortex-M0+ / Cortex-M4 | DSU DID Register (`0x41002018`) | PyOCD / OpenOCD / EDBG | UART, SPI, I2C, CAN, GPIO, USB, Ethernet |
| **nRF52832 / nRF52840 / nRF5340** | Nordic Semi | Cortex-M4F / Dual Cortex-M33 | `FICR.INFO.PART` (`0x10000100`) | PyOCD / nrfjprog / J-Link | UART, SPI, I2C, GPIO, USB, BLE HCI |
| **i.MX RT1020 / RT1050 / RT1060** | NXP | Cortex-M7 @ 600MHz | ROM SDP `0x1FC9:0x0135` & SIM_SDID | blhost / sdphost / J-Link | UART, SPI, I2C, CAN, GPIO, USB, Ethernet, eMMC |
| **MSP430F5529 / CC2652** | Texas Instruments | MSP430 / Cortex-M4F | BSL `0x80 0x10` & ICEPick TAP ID | UniFlash / DSLite / OpenOCD | UART, SPI, I2C, GPIO |
| **CH32V003 / CH32V203 / CH32V307** | WCH (Nanjing) | QingKe 32-bit RISC-V | WCH Vendor ID CSR (`0xFCD`) | WCH-Link / OpenOCD WCH | UART, SPI, I2C, CAN, GPIO, USB |
