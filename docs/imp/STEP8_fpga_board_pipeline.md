# STEP 8 — FPGA Board Support

**Board Types:** Xilinx/AMD, Intel/Altera, Lattice FPGA boards
**Examples:** Xilinx Zynq-7000, ZynqMP, Artix-7, Intel Cyclone V, Lattice ECP5

---

## Two FPGA Modes to Support

Mode A: FPGA with Soft CPU (MicroBlaze, NIOS II) -> behaves like bare-metal MCU
Mode B: Zynq / ZynqMP (Hard ARM + FPGA fabric) -> Linux on ARM side

---

## Detection Method

```python
def detect_fpga_device(self) -> dict:
    """Detect FPGA boards via USB JTAG cable VID:PID."""
    FPGA_PROBE_MAP = {
        ("0403", "6010"): "Xilinx Platform Cable USB (FT2232H)",
        ("0403", "6011"): "Xilinx Platform Cable USB II",
        ("04B4", "8613"): "Digilent JTAG-HS2 / HS3",
        ("0547", "1002"): "Digilent USB-JTAG (Arty/Basys/Nexys)",
        ("09FB", "6001"): "Intel/Altera USB Blaster",
        ("09FB", "6810"): "Intel USB Blaster II",
        ("0403", "6014"): "Lattice USB JTAG (ispDownload)",
    }
    import serial.tools.list_ports
    for port in serial.tools.list_ports.comports():
        vid = f"{port.vid:04X}" if port.vid else ""
        pid = f"{port.pid:04X}" if port.pid else ""
        if (vid, pid) in FPGA_PROBE_MAP:
            return {
                "targetMcu": "FPGA",
                "boardName": FPGA_PROBE_MAP[(vid, pid)],
                "runtimeEnvironment": "fpga",
                "flashMethod": "vivado" if "Xilinx" in FPGA_PROBE_MAP[(vid, pid)] else "quartus"
            }
    return {}
```

---

## Flash Method (Bitstream Programming)

```python
def flash_fpga_vivado(self, bitstream_path: str, board_info: dict) -> dict:
    """Program FPGA via Vivado TCL script (Xilinx)."""
    tcl_script = f"""
open_hw_manager
connect_hw_server
open_hw_target
set_property PROGRAM.FILE {{{bitstream_path}}} [current_hw_device]
program_hw_devices [current_hw_device]
close_hw_manager
"""
    tcl_path = "temp_program.tcl"
    with open(tcl_path, "w") as f:
        f.write(tcl_script)

    result = subprocess.run(
        ["vivado", "-mode", "batch", "-source", tcl_path],
        capture_output=True, text=True, timeout=120
    )
    return {"status": "success" if result.returncode == 0 else "error",
            "output": result.stdout}

def flash_fpga_quartus(self, bitstream_path: str, board_info: dict) -> dict:
    """Program FPGA via Quartus Programmer (Intel/Altera)."""
    result = subprocess.run([
        "quartus_pgm", "-m", "jtag", "-o",
        f"p;{bitstream_path}@1"
    ], capture_output=True, text=True, timeout=120)
    return {"status": "success" if result.returncode == 0 else "error",
            "output": result.stdout}
```

---

## Test Approach for Zynq (ARM + FPGA)

For Zynq boards, the ARM PS side runs Linux -> use SSH (same as STEP 2):
- ARM PS: SSH deploy Python test scripts
- PL fabric: Read/write AXI-mapped registers from Linux userspace

```python
# Linux userspace AXI register access (Zynq PL side)
def test_axi_peripheral(self):
    import mmap, os
    AXI_BASE = 0x43C00000  # example AXI GPIO base
    fd = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
    mem = mmap.mmap(fd, 4096, offset=AXI_BASE)
    mem[0:4] = (0x000000FF).to_bytes(4, "little")  # write
    val = int.from_bytes(mem[0:4], "little")
    print(f"[TELEMETRY] AXI_GPIO_TEST: val=0x{val:08X}")
    mem.close()
    os.close(fd)
```

---

## BSP Prompt for FPGA

Create: `gpio-ai-agent/backend/prompts/analyze_bsp_fpga.txt`

```
You are an expert FPGA IP core and embedded systems engineer.

Analyze the following FPGA IP core files (Vivado IP catalog XML,
Verilog/VHDL RTL sources, AXI4-Lite register maps, device tree overlays)
and extract testable features for the following IP cores:
GPIO, UART (AXI UART Lite), SPI (AXI Quad SPI), I2C (AXI IIC)

Focus on:
1. AXI4-Lite register map (base address, offsets, bit fields)
2. IP core configuration parameters (FIFO depth, clock freq, data width)
3. Interrupt controller connections (GIC / MicroBlaze INTC)
4. DMA engine (AXI DMA scatter-gather descriptors)
5. Constraint files (XDC pin assignments)
6. PetaLinux device tree overlay bindings

Return JSON in same schema as analyze_bsp.txt.
```

---

## Tools Required

```bash
# Xilinx/AMD
vivado -version          # Vivado Design Suite

# Intel/Altera
quartus_pgm --version    # Quartus Programmer

# OpenOCD for Lattice
openocd -f interface/ftdi/lattice_latticemico32.cfg

# Python for Zynq userspace
pip install pydevmem      # /dev/mem AXI access wrapper
```
