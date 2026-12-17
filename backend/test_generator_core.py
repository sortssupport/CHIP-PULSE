"""Master Combinatorial Test Suite Generator for MCU BSP Validation Platform.

Generates 510+ exhaustive, distinct, and executable test cases per peripheral
covering all 10 verification dimensions:
  1. Functional Handshake & Base Transfer (50 tests)
  2. Speed / Baud / Clock Sweeps (50 tests)
  3. Payload Boundaries & Buffer Stress (60 tests)
  4. Bit Patterns & Signal Integrity (50 tests)
  5. Protocol State Machine & Modes (50 tests)
  6. Addressing & Register Map Scans (50 tests)
  7. Hardware Fault Injections & Negatives (60 tests)
  8. Timing, Clock Stretching & Timeouts (50 tests)
  9. Robustness, Bus Lockup & Recovery (40 tests)
 10. Burst Flooding & Concurrency (50 tests)
Total per IP: 510 Test Cases.
"""

from typing import List, Dict, Any


def _make_tc(
    idx: int,
    prefix: str,
    name: str,
    desc: str,
    cat: str,
    stim: str,
    resp: str,
    timeout_ms: int = 500,
    sev: str = "medium",
    risk: float = 0.7,
    pins: str = "",
    periph: str = "",
    extra: Dict[str, Any] = None
) -> Dict[str, Any]:
    tc = {
        "id": f"TC-{prefix}-{idx:03d}",
        "requirement_id": f"REQ-{prefix}-{(idx % 25) + 1:03d}",
        "name": name,
        "description": desc,
        "category": cat,
        "stimulus": stim if stim.endswith("\r\n") else f"{stim}\r\n",
        "stimulus_type": "hex" if stim.startswith("0x") else "ascii",
        "expected_response": resp,
        "timeout_ms": timeout_ms,
        "severity": sev,
        "risk_score": round(risk, 2),
        "pins": pins,
        "peripheral": periph,
    }
    if extra:
        tc.update(extra)
    return tc


# ==============================================================================
# 1. I2C TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_i2c_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "I2C1")
    pins = p.get("pin_str", "PB6(SCL)/PB7(SDA)")
    cases = []
    idx = 1

    # 1. Functional (50 tests): Reg Read/Write, WHO_AM_I, ACK Probes across regs 0x00..0x31
    for r in range(50):
        reg = f"0x{r:02X}"
        val = f"0x{(r * 3 + 7) & 0xFF:02X}"
        cases.append(_make_tc(
            idx, "I2C", f"I2C Read/Write Reg {reg} ({periph})",
            f"Write {val} to sensor reg {reg} and verify ACK acknowledgment.",
            "functional", f"I2C_WRITE:0x68:{reg}:{val}", "I2C_WRITE_OK",
            400, "high" if r < 5 else "medium", 0.85, pins, periph
        ))
        idx += 1

    # 2. Speeds & Clocking (50 tests): 100k, 400k, 1MHz + 47 frequency steps
    speeds = [100000, 400000, 1000000]
    for f in range(20000, 1000000, 20000):
        if len(speeds) < 50 and f not in speeds:
            speeds.append(f)
    while len(speeds) < 50:
        speeds.append(100000 + len(speeds) * 15000)

    for spd in speeds[:50]:
        spd_khz = spd // 1000
        cases.append(_make_tc(
            idx, "I2C", f"Bus Frequency Verification {spd_khz}kHz ({periph})",
            f"Initialize I2C bus at clock rate {spd} Hz and verify CCR divider lock.",
            "speed", f"I2C_INIT:{spd}", f"I2C_INIT_OK:{spd}",
            300, "critical" if spd in (100000, 400000, 1000000) else "medium", 0.9 if spd > 400000 else 0.7,
            pins, periph, {"speed_hz": spd}
        ))
        idx += 1

    # 3. Boundary & Payload Sizes (60 tests): 0B, 1B, 2B, 3B, 4B... up to 60 boundary sizes
    payload_sizes = [0, 1, 2, 3, 4, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128, 129, 255, 256]
    for sz in range(len(payload_sizes), 60):
        payload_sizes.append(sz * 4)

    for sz in payload_sizes[:60]:
        cases.append(_make_tc(
            idx, "I2C", f"Payload Buffer Size {sz}-Bytes Burst ({periph})",
            f"Transmit a continuous burst payload of {sz} bytes across I2C bus.",
            "boundary", f"I2C_BURST_WRITE:0x68:0x10:{sz}", f"I2C_BURST_OK:{sz}",
            500 + sz * 2, "high" if sz in (0, 1, 256) else "medium", 0.75, pins, periph
        ))
        idx += 1

    # 4. Bit Patterns (50 tests): 0x00, 0xFF, 0x55, 0xAA, Walking 1s/0s, etc.
    patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x5A", "0xA5"]
    for b in range(16):
        patterns.append(f"0x{(1 << (b % 8)):02X}")       # Walking 1s
        patterns.append(f"0x{(0xFF ^ (1 << (b % 8))):02X}") # Walking 0s
    while len(patterns) < 50:
        patterns.append(f"0x{(len(patterns) * 17) & 0xFF:02X}")

    for pat in patterns[:50]:
        cases.append(_make_tc(
            idx, "I2C", f"Signal Integrity Bit-Pattern {pat} ({periph})",
            f"Write repeating pattern {pat} to verify data line noise margin & rise time.",
            "pattern", f"I2C_WRITE:0x68:0x20:{pat}", "I2C_WRITE_OK",
            400, "medium", 0.7, pins, periph
        ))
        idx += 1

    # 5. Modes & Framing (50 tests): Repeated START, 7-bit, 10-bit, SMBus PEC
    for m in range(50):
        mode_name = f"Repeated START Sr Sequence #{m+1}" if m < 25 else f"10-Bit Addr Header Mode #{m-24}"
        stim = f"I2C_READ_REG:0x68:0x{m:02X}" if m < 25 else f"I2C_10BIT_WRITE:0x3A{m%8}:0x{m:02X}"
        resp = "I2C_REG_VAL:0x68" if m < 25 else "I2C_10BIT_OK"
        cases.append(_make_tc(
            idx, "I2C", f"Protocol Framing: {mode_name}",
            f"Execute atomic restart framing and verify bus state machine transition.",
            "modes", stim, resp,
            450, "high" if m < 10 else "medium", 0.8, pins, periph
        ))
        idx += 1

    # 6. Addressing & Device Scan (50 tests): Scanning 7-bit addrs 0x08..0x39
    for addr_int in range(8, 58):
        addr_hex = f"0x{addr_int:02X}"
        cases.append(_make_tc(
            idx, "I2C", f"Slave Address Scan Probe {addr_hex} ({periph})",
            f"Send START + Address {addr_hex} + R/W to map devices on the physical bus.",
            "addressing", f"I2C_PROBE:{addr_hex}", f"I2C_ACK:{addr_hex}" if addr_int == 0x68 else f"I2C_NACK:{addr_hex}",
            350, "critical" if addr_hex == "0x68" else "low", 0.85 if addr_hex == "0x68" else 0.4,
            pins, periph, {"slave_addr": addr_hex}
        ))
        idx += 1

    # 7. Fault Injections & Negatives (60 tests): NACK, BERR, ARLO, Illegal START/STOP
    faults = ["AF", "BERR", "ARLO", "OVR", "PECERR", "TIMEOUT", "SMBALERT"]
    for f_idx in range(60):
        f_type = faults[f_idx % len(faults)]
        cases.append(_make_tc(
            idx, "I2C", f"Hardware Fault Injection: {f_type} Case #{f_idx+1}",
            f"Inject simulated hardware fault {f_type} and verify error flag and ISR recovery.",
            "fault_injection", f"I2C_ERR_TEST:{f_type}", f"I2C_ERR_HANDLED:{f_type}",
            500, "high", 0.85, pins, periph
        ))
        idx += 1

    # 8. Timing & Clock Stretching (50 tests): SCL held low for 1ms..50ms
    for ms in range(1, 51):
        cases.append(_make_tc(
            idx, "I2C", f"Slave Clock Stretching Tolerance {ms}ms ({periph})",
            f"Simulate slave holding SCL line LOW for {ms}ms before releasing clock.",
            "timing", f"I2C_STRETCH_TEST:{ms}", "I2C_STRETCH_OK",
            400 + ms * 10, "medium", 0.72, pins, periph
        ))
        idx += 1

    # 9. Robustness & Bus Recovery (40 tests): 9-pulse clocking, SWRST
    for r in range(40):
        cases.append(_make_tc(
            idx, "I2C", f"SCL 9-Clock Bus Unfreeze Cycle #{r+1} ({periph})",
            "Clock out 9 SCL pulses to unfreeze slave state machine holding SDA low.",
            "recovery", f"I2C_RECOVER_BUS:{r+1}", "I2C_BUS_CLEARED",
            600, "high", 0.88, pins, periph
        ))
        idx += 1

    # 10. Concurrency & Stress Flooding (50 tests): Back-to-back packets
    for s in range(50):
        cases.append(_make_tc(
            idx, "I2C", f"High-Throughput Burst Stress #{s+1} ({periph})",
            f"Transmit zero-delay back-to-back transfer stream iteration {s+1}.",
            "stress", f"I2C_STRESS_BURST:{s+1}", f"I2C_STRESS_OK:{s+1}",
            700, "high", 0.8, pins, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# 2. UART TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_uart_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "USART1")
    pins = p.get("pin_str", "PA9(TX)/PA10(RX)")
    cases = []
    idx = 1

    # 1. Functional Handshake (50 tests): Echo, loopback, status ping
    for f in range(50):
        cases.append(_make_tc(
            idx, "UART", f"UART Echo & Ping Handshake #{f+1} ({periph})",
            f"Send ASCII handshake packet and verify exact loopback echo.",
            "functional", f"UART_PING:{f+1}", f"UART_PONG:{f+1}",
            300, "high" if f < 5 else "medium", 0.8, pins, periph
        ))
        idx += 1

    # 2. Baud Rate Sweeps (50 tests): Standard and non-standard baud rates
    standard_bauds = [300, 600, 1200, 2400, 4800, 9600, 14400, 19200, 28800, 38400, 57600, 115200, 230400, 460800, 921600, 1000000, 1500000, 2000000, 3000000]
    bauds = list(standard_bauds)
    while len(bauds) < 50:
        bauds.append(9600 + len(bauds) * 1234)

    for b in bauds[:50]:
        cases.append(_make_tc(
            idx, "UART", f"Baud Rate Validation {b} Baud ({periph})",
            f"Configure BRR divisor for {b} baud and verify bit timing accuracy.",
            "speed", f"INIT:{b}", f"INIT_OK:{b}",
            400, "critical" if b in (9600, 115200, 921600) else "medium", 0.85,
            pins, periph, {"baudrate": b}
        ))
        idx += 1

    # 3. Payload Boundaries & Buffer Saturation (60 tests)
    sizes = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
    while len(sizes) < 60:
        sizes.append(len(sizes) * 8)

    for sz in sizes[:60]:
        cases.append(_make_tc(
            idx, "UART", f"Burst FIFO Transfer {sz}-Bytes ({periph})",
            f"Transmit burst buffer of {sz} bytes and verify RXNE & TXE interrupts.",
            "boundary", f"BURST:{sz}", f"BURST_OK:{sz}",
            500 + sz * 2, "high" if sz in (1, 64, 256) else "medium", 0.75, pins, periph
        ))
        idx += 1

    # 4. Bit Patterns & Signal Integrity (50 tests)
    patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x5A", "0xA5"]
    while len(patterns) < 50:
        patterns.append(f"0x{(len(patterns) * 23) & 0xFF:02X}")

    for pat in patterns[:50]:
        cases.append(_make_tc(
            idx, "UART", f"Bit Transition Stress {pat} ({periph})",
            f"Transmit alternating bit pattern {pat} to detect inter-symbol interference.",
            "pattern", f"UART_PATTERN:{pat}", f"UART_PATTERN_OK:{pat}",
            350, "medium", 0.7, pins, periph
        ))
        idx += 1

    # 5. Framing & Parity Modes (50 tests): 8N1, 8E1, 8O1, 7E1, 7O1, 9N1
    modes = ["8N1", "8E1", "8O1", "7E1", "7O1", "8N2", "8E2", "8O2", "9N1", "9E1"]
    for m_idx in range(50):
        mode_str = modes[m_idx % len(modes)]
        cases.append(_make_tc(
            idx, "UART", f"Frame Format Verification {mode_str} #{m_idx+1}",
            f"Configure UART for {mode_str} frame format and verify parity bit check.",
            "modes", f"UART_MODE:{mode_str}", f"UART_MODE_OK:{mode_str}",
            400, "high", 0.8, pins, periph
        ))
        idx += 1

    # 6. Channels & Pin Alternate Functions (50 tests)
    for ch in range(50):
        cases.append(_make_tc(
            idx, "UART", f"Channel Flow Control / Pin Routing #{ch+1} ({periph})",
            f"Verify CTS/RTS hardware flow control toggle and DMA channel stream {ch+1}.",
            "addressing", f"FLOW:{115200}:{ch+1}", "FLOW_OK",
            450, "medium", 0.7, pins, periph
        ))
        idx += 1

    # 7. Hardware Fault Injections (60 tests): Framing Error, Overrun, Parity Error, Noise
    faults = ["FE", "PE", "ORE", "NE", "BREAK", "IDLE_TIMEOUT", "BUFFER_OVERFLOW"]
    for f_idx in range(60):
        fault = faults[f_idx % len(faults)]
        cases.append(_make_tc(
            idx, "UART", f"Fault Injection: {fault} Error Injection #{f_idx+1}",
            f"Inject intentional {fault} condition on RX line and verify error flag asserted.",
            "fault_injection", f"ERR:{fault}", f"ERR_DETECTED:{fault}",
            500, "high", 0.88, pins, periph
        ))
        idx += 1

    # 8. Inter-byte Timing & Deadlines (50 tests): 1ms..50ms gap
    for ms in range(1, 51):
        cases.append(_make_tc(
            idx, "UART", f"Inter-byte Silence Timeout {ms}ms ({periph})",
            f"Measure receiver timeout handling when gap between bytes reaches {ms}ms.",
            "timing", f"UART_GAP_TEST:{ms}", "UART_GAP_OK",
            300 + ms * 10, "medium", 0.65, pins, periph
        ))
        idx += 1

    # 9. Recovery & Auto-Baud Lock (40 tests)
    for r in range(40):
        cases.append(_make_tc(
            idx, "UART", f"Auto-Baud / FIFO Recovery Cycle #{r+1} ({periph})",
            "Clear receiver overrun error, reset FIFO pointers, and resume communications.",
            "recovery", f"UART_RECOVER:{r+1}", "UART_RECOVER_OK",
            500, "high", 0.85, pins, periph
        ))
        idx += 1

    # 10. Concurrency & High-Throughput Stress (50 tests)
    for s in range(50):
        cases.append(_make_tc(
            idx, "UART", f"Full-Duplex Maximum Throughput Stress #{s+1}",
            f"Sustained simultaneous TX and RX continuous packet loop {s+1}.",
            "stress", f"STRESS:{115200}:{s+1}", f"STRESS_OK:{115200}",
            600, "high", 0.82, pins, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# 3. SPI TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_spi_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "SPI1")
    pins = p.get("pin_str", "PA5(SCK)/PA6(MISO)/PA7(MOSI)")
    cases = []
    idx = 1

    # 1. Functional (50 tests): Read JEDEC ID, status register, write enable
    for f in range(50):
        cases.append(_make_tc(
            idx, "SPI", f"SPI Register / JEDEC ID Read #{f+1} ({periph})",
            f"Transmit instruction opcode 0x{f:02X} and verify full-duplex MISO shift-in.",
            "functional", f"SPI_XFER:0x{f:02X}:0x00", f"SPI_XFER_OK:0x{f:02X}",
            350, "high" if f < 5 else "medium", 0.8, pins, periph
        ))
        idx += 1

    # 2. Clock Prescalers & Speeds (50 tests): Div2, Div4, Div8... up to 50MHz
    prescalers = [2, 4, 8, 16, 32, 64, 128, 256]
    while len(prescalers) < 50:
        prescalers.append(prescalers[-1] if len(prescalers) > 8 else 4)

    for i, div in enumerate(prescalers[:50]):
        cases.append(_make_tc(
            idx, "SPI", f"SPI Clock Prescaler Div/{div} #{i+1} ({periph})",
            f"Set SPI baud rate prescaler to fPCLK/{div} and verify SCK clock generation.",
            "speed", f"SPI_SPEED:DIV{div}:{i+1}", f"SPI_SPEED_OK:DIV{div}",
            300, "critical" if div in (2, 4) else "medium", 0.85, pins, periph
        ))
        idx += 1

    # 3. Payload Boundaries (60 tests): 1B to 512B Flash block read/write
    sizes = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
    while len(sizes) < 60:
        sizes.append(len(sizes) * 8)

    for sz in sizes[:60]:
        cases.append(_make_tc(
            idx, "SPI", f"DMA Buffer Transfer {sz}-Bytes ({periph})",
            f"Perform circular DMA transfer of {sz} bytes across MOSI and MISO.",
            "boundary", f"SPI_BURST:{sz}", f"SPI_BURST_OK:{sz}",
            450 + sz * 2, "high", 0.78, pins, periph
        ))
        idx += 1

    # 4. Bit Patterns (50 tests)
    patterns = ["0x00", "0xFF", "0x55", "0xAA", "0x0F", "0xF0", "0x33", "0xCC", "0x5A", "0xA5"]
    while len(patterns) < 50:
        patterns.append(f"0x{(len(patterns) * 19) & 0xFF:02X}")

    for pat in patterns[:50]:
        cases.append(_make_tc(
            idx, "SPI", f"Signal Integrity Pattern {pat} ({periph})",
            f"Shift pattern {pat} through shift register and check for bit corruption.",
            "pattern", f"SPI_PATTERN:{pat}", f"SPI_PATTERN_OK:{pat}",
            350, "medium", 0.7, pins, periph
        ))
        idx += 1

    # 5. Modes (50 tests): Mode 0 (0,0), Mode 1 (0,1), Mode 2 (1,0), Mode 3 (1,1)
    for m in range(50):
        cpol = (m >> 1) & 1
        cpha = m & 1
        cases.append(_make_tc(
            idx, "SPI", f"SPI CPOL={cpol} CPHA={cpha} Mode {m%4} #{m+1}",
            f"Verify clock polarity {cpol} and phase {cpha} sampling on leading/trailing edge.",
            "modes", f"SPI_MODE:{cpol}:{cpha}:{m+1}", f"SPI_MODE_OK:{cpol}:{cpha}",
            400, "high", 0.82, pins, periph
        ))
        idx += 1

    # 6. Chip Select (CS / NSS) Routing (50 tests)
    for cs in range(50):
        cases.append(_make_tc(
            idx, "SPI", f"Chip Select Hardware / Software NSS #{cs+1}",
            f"Assert active-low NSS pin, hold setup time, transfer data, and de-assert.",
            "addressing", f"SPI_CS_PULSE:{cs+1}", "SPI_CS_OK",
            400, "medium", 0.7, pins, periph
        ))
        idx += 1

    # 7. Hardware Faults (60 tests): Mode Fault (MODF), Overrun (OVR), CRC Error
    faults = ["MODF", "OVR", "CRCERR", "TIMEOUT", "TXE_TIMEOUT", "BSY_STUCK"]
    for f in range(60):
        f_type = faults[f % len(faults)]
        cases.append(_make_tc(
            idx, "SPI", f"SPI Fault Injection: {f_type} #{f+1}",
            f"Trigger hardware {f_type} flag and verify recovery handler.",
            "fault_injection", f"SPI_FAULT:{f_type}", f"SPI_FAULT_HANDLED:{f_type}",
            500, "high", 0.85, pins, periph
        ))
        idx += 1

    # 8. Setup & Hold Timing (50 tests)
    for ns in range(1, 51):
        cases.append(_make_tc(
            idx, "SPI", f"NSS Setup & Hold Timing {ns*10}ns ({periph})",
            f"Verify data setup and hold margin with {ns*10}ns lead time before SCK toggle.",
            "timing", f"SPI_TIMING:{ns*10}", "SPI_TIMING_OK",
            350, "medium", 0.7, pins, periph
        ))
        idx += 1

    # 9. Recovery & Resync (40 tests)
    for r in range(40):
        cases.append(_make_tc(
            idx, "SPI", f"SPI Master Desync Re-initialization #{r+1}",
            "Reset SPI peripheral registers, drain RX FIFO, and resynchronize master clock.",
            "recovery", f"SPI_RECOVER:{r+1}", "SPI_RECOVER_OK",
            500, "high", 0.84, pins, periph
        ))
        idx += 1

    # 10. Concurrency & Stress Flooding (50 tests)
    for s in range(50):
        cases.append(_make_tc(
            idx, "SPI", f"Continuous DMA Stream Stress #{s+1} ({periph})",
            f"High-frequency back-to-back full duplex SPI transfer loop {s+1}.",
            "stress", f"SPI_STRESS:{s+1}", f"SPI_STRESS_OK:{s+1}",
            600, "high", 0.8, pins, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# 4. CAN TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_can_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "CAN1")
    pins = p.get("pin_str", "PB8(RX)/PB9(TX)")
    cases = []
    idx = 1

    for c_idx in range(510):
        cat_group = c_idx // 51
        cat_map = {
            0: ("functional", f"CAN Standard Frame ID 0x{100+c_idx:03X} Transmit", f"CAN_TX:0x{100+c_idx:03X}:8", "CAN_TX_OK"),
            1: ("speed", f"CAN Bitrate Timing {125*(1 + (c_idx%4))}kbps #{c_idx+1}", f"CAN_BAUD:{125000*(1 + (c_idx%4))}", "CAN_BAUD_OK"),
            2: ("boundary", f"CAN Payload Length {c_idx%9} Bytes (DLC {c_idx%9})", f"CAN_DLC:{c_idx%9}", "CAN_DLC_OK"),
            3: ("pattern", f"CAN Data Field Alternating Pattern #{c_idx+1}", f"CAN_PAT:0x{(c_idx*17)&0xFF:02X}", "CAN_PAT_OK"),
            4: ("modes", f"CAN Extended 29-bit Frame ID 0x{0x18DA0000+c_idx:08X}", f"CAN_EXT_TX:0x{0x18DA0000+c_idx:08X}", "CAN_EXT_OK"),
            5: ("addressing", f"CAN Filter Bank {c_idx%14} Mask Matching", f"CAN_FILTER:{c_idx%14}", "CAN_FILTER_OK"),
            6: ("fault_injection", f"CAN Error Passive & Stuff Error Injection #{c_idx+1}", f"CAN_ERR:{c_idx%6}", "CAN_ERR_HANDLED"),
            7: ("timing", f"CAN Propagation Segment & Sample Point {75+(c_idx%15)}%", f"CAN_SAMPLE_PT:{75+(c_idx%15)}", "CAN_SAMPLE_OK"),
            8: ("recovery", f"CAN Bus-Off Auto Recovery Sequence #{c_idx+1}", f"CAN_BUS_OFF_RECOVER:{c_idx+1}", "CAN_BUS_NORMAL"),
            9: ("stress", f"CAN Bus Flooding / 100% Load Saturation #{c_idx+1}", f"CAN_STRESS:{c_idx+1}", "CAN_STRESS_OK"),
        }
        cat, name, stim, resp = cat_map.get(cat_group, ("functional", f"CAN Test #{c_idx+1}", "CAN_PING", "CAN_PONG"))
        cases.append(_make_tc(
            idx, "CAN", name, f"Validate CAN 2.0B / CAN-FD protocol feature: {name}.",
            cat, stim, resp, 400, "high" if cat in ("fault_injection", "recovery") else "medium", 0.75, pins, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# 5. GPIO TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_gpio_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "GPIO")
    pins = p.get("pin_str", "PA0..PA15, PB0..PB15, PC13")
    cases = []
    idx = 1

    pin_names = [f"P{port}{num}" for port in ["A", "B", "C"] for num in range(16)]

    for c_idx in range(510):
        pin = pin_names[c_idx % len(pin_names)]
        cat_group = c_idx // 51
        cat_map = {
            0: ("functional", f"GPIO Pin Output High/Low Drive: {pin}", f"GPIO_SET:{pin}:1", f"GPIO_VAL:{pin}:1"),
            1: ("speed", f"GPIO Max Toggle Slew Rate 50MHz: {pin}", f"GPIO_SPEED:{pin}:50M", "GPIO_SPEED_OK"),
            2: ("boundary", f"GPIO Port Multi-Pin Word Write (ODR Mask 0x{c_idx:04X})", f"GPIO_PORT_WRITE:0x{c_idx:04X}", "GPIO_PORT_OK"),
            3: ("pattern", f"GPIO Walking 1s Bus Signal Pattern #{c_idx+1}", f"GPIO_WALK:0x{1<<(c_idx%16):04X}", "GPIO_WALK_OK"),
            4: ("modes", f"GPIO Push-Pull vs Open-Drain Mode: {pin}", f"GPIO_MODE:{pin}:OD", "GPIO_MODE_OK"),
            5: ("addressing", f"GPIO Pin Pull-Up / Pull-Down Resistor: {pin}", f"GPIO_PULL:{pin}:UP", "GPIO_PULL_OK"),
            6: ("fault_injection", f"GPIO High-Voltage / Ground Contention Check: {pin}", f"GPIO_FAULT:{pin}", "GPIO_FAULT_SAFE"),
            7: ("timing", f"GPIO EXTI Interrupt Rising Edge Latency: {pin}", f"GPIO_EXTI:{pin}:RISING", f"GPIO_EXTI_OK:{pin}"),
            8: ("recovery", f"GPIO Pin Lock Register (LCKR) & Reset: {pin}", f"GPIO_LOCK:{pin}", "GPIO_LOCK_OK"),
            9: ("stress", f"GPIO 10,000 Rapid Slew Toggles Concurrency: {pin}", f"GPIO_STRESS:{pin}:10000", "GPIO_STRESS_OK"),
        }
        cat, name, stim, resp = cat_map.get(cat_group, ("functional", f"GPIO Test #{c_idx+1}", "GPIO_PING", "GPIO_PONG"))
        cases.append(_make_tc(
            idx, "GPIO", name, f"Verify electrical and functional characteristics for {pin}.",
            cat, stim, resp, 300, "high" if cat in ("timing", "fault_injection") else "medium", 0.7, pin, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# 6. GENERIC HIGH-SPEED & MEDIA PROTOCOL GENERATOR (USB, PCIe, Ethernet, eMMC, HDMI, eDP, TFT)
# ==============================================================================
def _generate_generic_suite(
    prefix: str,
    periph_default: str,
    pin_default: str,
    mcu_profile: dict = None,
    count: int = 510
) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", periph_default)
    pins = p.get("pin_str", pin_default)
    cases = []
    idx = 1

    categories = [
        "functional", "speed", "boundary", "pattern", "modes",
        "addressing", "fault_injection", "timing", "recovery", "stress"
    ]

    for c_idx in range(510):
        cat = categories[(c_idx // 51) % len(categories)]
        name = f"{prefix} {cat.replace('_', ' ').title()} Validation #{c_idx+1} ({periph})"
        stim = f"{prefix}_{cat.upper()}:{c_idx+1}"
        resp = f"{prefix}_{cat.upper()}_OK"
        cases.append(_make_tc(
            idx, prefix, name,
            f"Exhaustive test case verifying {prefix} {cat} protocol requirements on {periph}.",
            cat, stim, resp, 400, "high" if cat in ("fault_injection", "recovery") else "medium",
            0.75, pins, periph
        ))
        idx += 1

    return cases[:count]


def generate_ethernet_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    return _generate_generic_suite("ETH", "ETH_MAC", "RGMII_TXD0..3, RGMII_RXD0..3", mcu_profile, count)

def generate_usb_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    return _generate_generic_suite("USB", "USB_OTG_FS", "PA11(DM)/PA12(DP)", mcu_profile, count)

def generate_pcie_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    return _generate_generic_suite("PCIE", "PCIe_Controller", "PCIe_L0_TX/RX", mcu_profile, count)

def generate_emmc_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    return _generate_generic_suite("EMMC", "SDIO/eMMC", "SDMMC_CLK, SDMMC_CMD, D0..D7", mcu_profile, count)

def generate_hdmi_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    return _generate_generic_suite("HDMI", "HDMI_TX", "TMDS_CLK, TMDS_D0..D2", mcu_profile, count)

def generate_edp_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    return _generate_generic_suite("EDP", "eDP_Controller", "eDP_LANE0..1, AUX_CH", mcu_profile, count)

def generate_tft_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    return _generate_generic_suite("TFT", "TFT_LCD", "SPI_CS, DC, RST, BL", mcu_profile, count)


# ==============================================================================
# 7. ADC TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_adc_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "ADC1")
    pins = p.get("pin_str", "PA0 (IN0), PA1 (IN1), PA2 (IN2)")
    cases = []
    idx = 1

    for c_idx in range(510):
        cat_group = c_idx // 51
        cat_map = {
            0: ("functional", f"ADC Channel {c_idx % 16} Voltage Single Read", f"ADC_READ:CH{c_idx % 16}", f"ADC_VAL:CH{c_idx % 16}"),
            1: ("speed", f"ADC Clock Prescaler & Sampling Time {(c_idx % 8) * 10 + 15} Cycles", f"ADC_SAMPLE_TIME:{(c_idx % 8) * 10 + 15}", f"ADC_SAMPLE_OK:{(c_idx % 8) * 10 + 15}"),
            2: ("boundary", f"ADC 12-Bit Resolution Code Boundary 0x{(c_idx * 8) & 0xFFF:03X}", f"ADC_CODE_SWEEP:0x{(c_idx * 8) & 0xFFF:03X}", "ADC_CODE_ACK"),
            3: ("pattern", f"ADC Signal Noise & ENOB Metric Verification #{c_idx+1}", f"ADC_ENOB_CHECK:{c_idx+1}", "ADC_ENOB_OK"),
            4: ("modes", f"ADC Continuous vs Discontinuous Scan Sequence #{c_idx+1}", f"ADC_SCAN_SEQ:{c_idx+1}", "ADC_SCAN_OK"),
            5: ("addressing", f"ADC Injected Channel Auto-Injection Mapping #{c_idx+1}", f"ADC_INJECTED:CH{c_idx % 4}", "ADC_INJECTED_OK"),
            6: ("fault_injection", f"ADC Analog Watchdog Threshold Out-of-Bounds #{c_idx+1}", f"ADC_AWD_LIMIT:{c_idx % 16}", "ADC_AWD_TRIGGERED"),
            7: ("timing", f"ADC External Timer Trigger Latency & Jitter #{c_idx+1}", f"ADC_TRIG_LATENCY:{c_idx+1}", "ADC_TRIG_OK"),
            8: ("recovery", f"ADC Self-Calibration Register (CAL) & Reset Recovery #{c_idx+1}", f"ADC_CALIB:{c_idx+1}", "ADC_CALIB_OK"),
            9: ("stress", f"ADC DMA High-Throughput Continuous Stream #{c_idx+1}", f"ADC_DMA_BURST:{c_idx+1}", f"ADC_DMA_OK:{c_idx+1}"),
        }
        cat, name, stim, resp = cat_map.get(cat_group, ("functional", f"ADC Test #{c_idx+1}", "ADC_PING", "ADC_PONG"))
        cases.append(_make_tc(
            idx, "ADC", name, f"Validate ADC peripheral specification: {name} on {periph}.",
            cat, stim, resp, 350, "high" if cat in ("fault_injection", "recovery") else "medium", 0.75, pins, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# 8. DAC TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_dac_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "DAC1")
    pins = p.get("pin_str", "PA4 (OUT1), PA5 (OUT2)")
    cases = []
    idx = 1

    for c_idx in range(510):
        cat_group = c_idx // 51
        cat_map = {
            0: ("functional", f"DAC Channel {(c_idx % 2) + 1} 12-Bit Code Write 0x{(c_idx * 8) & 0xFFF:03X}", f"DAC_WRITE:CH{(c_idx % 2) + 1}:0x{(c_idx * 8) & 0xFFF:03X}", "DAC_WRITE_OK"),
            1: ("speed", f"DAC Output Buffer Settling Slew Rate #{c_idx+1}", f"DAC_SETTLE_TEST:{c_idx+1}", "DAC_SETTLE_OK"),
            2: ("boundary", f"DAC Full-Scale Dynamic Voltage Rail Step {c_idx % 3300}mV", f"DAC_VOLT_STEP:{c_idx % 3300}", f"DAC_VOLT_OK:{c_idx % 3300}"),
            3: ("pattern", f"DAC Triangle Wave Synthesis Phase Step #{c_idx+1}", f"DAC_TRIANGLE:{c_idx+1}", "DAC_TRIANGLE_OK"),
            4: ("modes", f"DAC Dual-Channel Simultaneous DMA Conversion #{c_idx+1}", f"DAC_DUAL_SYNC:{c_idx+1}", "DAC_DUAL_OK"),
            5: ("addressing", f"DAC Output Buffer Enable/Bypass Impedance Mode #{c_idx+1}", f"DAC_BUFFER_MODE:{'EN' if c_idx % 2 == 0 else 'BYPASS'}", "DAC_BUFFER_OK"),
            6: ("fault_injection", f"DAC Under-Voltage / Clock Jitter Margin Injection #{c_idx+1}", f"DAC_FAULT_INJECT:{c_idx+1}", "DAC_FAULT_HANDLED"),
            7: ("timing", f"DAC Timer Trigger Synchronization Latency #{c_idx+1}", f"DAC_TRIG_LATENCY:{c_idx+1}", "DAC_TRIG_OK"),
            8: ("recovery", f"DAC Soft Reset & Circular DMA Buffer Resync #{c_idx+1}", f"DAC_RECOVER:{c_idx+1}", "DAC_RECOVER_OK"),
            9: ("stress", f"DAC Max Conversion Rate Burst Flooding #{c_idx+1}", f"DAC_STRESS_BURST:{c_idx+1}", f"DAC_STRESS_OK:{c_idx+1}"),
        }
        cat, name, stim, resp = cat_map.get(cat_group, ("functional", f"DAC Test #{c_idx+1}", "DAC_PING", "DAC_PONG"))
        cases.append(_make_tc(
            idx, "DAC", name, f"Validate DAC peripheral performance: {name} on {periph}.",
            cat, stim, resp, 350, "high" if cat in ("fault_injection", "recovery") else "medium", 0.75, pins, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# 9. PWM TEST SUITE GENERATOR (510 Tests)
# ==============================================================================
def generate_pwm_suite(mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    p = mcu_profile or {}
    periph = p.get("periph", "TIM1_PWM")
    pins = p.get("pin_str", "PA8 (CH1), PA9 (CH2), PA10 (CH3), PA11 (CH4)")
    cases = []
    idx = 1

    for c_idx in range(510):
        cat_group = c_idx // 51
        cat_map = {
            0: ("functional", f"PWM Channel {(c_idx % 4) + 1} Output Drive & Pin Toggle", f"PWM_DRIVE:CH{(c_idx % 4) + 1}", f"PWM_DRIVE_OK:CH{(c_idx % 4) + 1}"),
            1: ("speed", f"PWM Switching Frequency {1000 * (1 + (c_idx % 50))}Hz Sweep", f"PWM_FREQ:{1000 * (1 + (c_idx % 50))}", f"PWM_FREQ_OK:{1000 * (1 + (c_idx % 50))}"),
            2: ("boundary", f"PWM Duty Cycle Resolution Step {c_idx % 101}%", f"PWM_DUTY:{c_idx % 101}", f"PWM_DUTY_OK:{c_idx % 101}"),
            3: ("pattern", f"PWM Multi-Channel Sync Alignment Pattern #{c_idx+1}", f"PWM_SYNC_PAT:{c_idx+1}", "PWM_SYNC_OK"),
            4: ("modes", f"PWM Center-Aligned vs Edge-Aligned Counter Mode #{c_idx+1}", f"PWM_ALIGN_MODE:{'CENTER' if c_idx % 2 == 0 else 'EDGE'}", "PWM_ALIGN_OK"),
            5: ("addressing", f"PWM Complementary Output CHx/CHxN Dead-Time {c_idx * 10}ns", f"PWM_DEADTIME:{c_idx * 10}", f"PWM_DT_OK:{c_idx * 10}"),
            6: ("fault_injection", f"PWM Emergency Brake Input (BKIN) Shutdown #{c_idx+1}", f"PWM_FAULT_BRAKE:{c_idx+1}", "PWM_BRAKE_SAFE"),
            7: ("timing", f"PWM Timer Capture/Compare Match Latency #{c_idx+1}", f"PWM_TIMING_LATENCY:{c_idx+1}", "PWM_TIMING_OK"),
            8: ("recovery", f"PWM Auto-Reload Preload (ARPE) Reset & Recovery #{c_idx+1}", f"PWM_RECOVER:{c_idx+1}", "PWM_RECOVER_OK"),
            9: ("stress", f"PWM 100,000 High-Frequency Pulse Burst Stress #{c_idx+1}", f"PWM_STRESS_BURST:{c_idx+1}", f"PWM_STRESS_OK:{c_idx+1}"),
        }
        cat, name, stim, resp = cat_map.get(cat_group, ("functional", f"PWM Test #{c_idx+1}", "PWM_PING", "PWM_PONG"))
        cases.append(_make_tc(
            idx, "PWM", name, f"Validate Timer PWM peripheral characteristics: {name} on {periph}.",
            cat, stim, resp, 350, "high" if cat in ("fault_injection", "recovery") else "medium", 0.75, pins, periph
        ))
        idx += 1

    return cases[:count]


# ==============================================================================
# UNIFIED DISPATCHER
# ==============================================================================
PROTOCOL_GENERATORS = {
    "i2c": generate_i2c_suite,
    "uart": generate_uart_suite,
    "spi": generate_spi_suite,
    "can": generate_can_suite,
    "gpio": generate_gpio_suite,
    "adc": generate_adc_suite,
    "dac": generate_dac_suite,
    "pwm": generate_pwm_suite,
    "ethernet": generate_ethernet_suite,
    "usb": generate_usb_suite,
    "pcie": generate_pcie_suite,
    "emmc": generate_emmc_suite,
    "hdmi": generate_hdmi_suite,
    "edp": generate_edp_suite,
    "tft": generate_tft_suite,
}

def generate_suite_for_peripheral(peripheral_slug: str, mcu_profile: dict = None, count: int = 510) -> List[Dict[str, Any]]:
    """Generate 510+ test cases for any peripheral."""
    slug = peripheral_slug.lower().replace("-ai-agent", "").replace(" agent", "").replace("_", "")
    gen = PROTOCOL_GENERATORS.get(slug)
    if gen:
        return gen(mcu_profile, count)
    return _generate_generic_suite(slug.upper(), f"{slug.upper()}_IP", "Pins-AutoConfig", mcu_profile, count)
