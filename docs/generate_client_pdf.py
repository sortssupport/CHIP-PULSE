"""
Generate a 10-Page Publication-Grade Corporate PDF Script & Technical Dossier
for the AI-Powered MCU/SoC BSP Validation Platform.
Every page is self-contained with zero orphaned headings or awkward splits.
"""

import os
import sys
import subprocess
import shutil

DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_HTML = os.path.join(DOCS_DIR, "client_presentation_script.html")
OUTPUT_PDF = os.path.join(DOCS_DIR, "MCU_BSP_Validation_Platform_Client_Dossier.pdf")

html_content = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>AI-Powered MCU/SoC BSP Validation Platform — Client Technical Dossier & Script</title>
<style>
  @page {
    size: A4 portrait;
    margin: 14mm 14mm 16mm 14mm;
    @top-right {
      content: "AI MCU/SoC BSP Validation Platform \\2014 Technical Dossier";
      font-size: 7.5pt;
      font-family: 'Segoe UI', Arial, sans-serif;
      color: #94a3b8;
    }
    @bottom-right {
      content: "Page " counter(page) " of " counter(pages);
      font-size: 8pt;
      font-family: 'Segoe UI', Arial, sans-serif;
      font-weight: 600;
      color: #64748b;
    }
    @bottom-left {
      content: "VeriLumen Systems \\2022 Client Confidential & Proprietary";
      font-size: 8pt;
      font-family: 'Segoe UI', Arial, sans-serif;
      color: #64748b;
    }
  }

  * {
    box-sizing: border-box;
  }

  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    color: #1e293b;
    line-height: 1.48;
    font-size: 9.1pt;
    margin: 0;
    padding: 0;
    background: #ffffff;
  }

  /* Structural Page Container: Guarantees each page is independent */
  .page-container {
    page-break-before: always;
    min-height: 94vh;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
  }

  .cover-container {
    min-height: 94vh;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 10px 5px;
  }

  /* Cover Styles */
  .cover-top {
    border-bottom: 4px solid #1e40af;
    padding-bottom: 22px;
  }

  .badge-tag {
    display: inline-block;
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    padding: 4px 14px;
    border-radius: 9999px;
    font-size: 8pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-bottom: 16px;
  }

  .cover-title {
    font-size: 26pt;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.15;
    margin: 0 0 10px 0;
  }

  .cover-subtitle {
    font-size: 12pt;
    color: #475569;
    font-weight: 500;
    line-height: 1.45;
    margin: 0 0 20px 0;
  }

  .cover-meta {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-left: 5px solid #2563eb;
    padding: 14px 18px;
    border-radius: 6px;
    margin-bottom: 22px;
  }

  .cover-meta table {
    width: 100%;
    border-collapse: collapse;
  }

  .cover-meta td {
    padding: 4px 0;
    font-size: 8.8pt;
  }

  .cover-meta td.label {
    font-weight: 700;
    color: #475569;
    width: 135px;
  }

  .cover-meta td.val {
    color: #0f172a;
    font-weight: 600;
  }

  .cover-highlights {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 12px;
    margin: 20px 0;
  }

  .highlight-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-top: 3px solid #3b82f6;
    border-radius: 6px;
    padding: 12px 14px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.03);
  }

  .highlight-card h4 {
    margin: 0 0 6px 0;
    color: #1e3a8a;
    font-size: 9.8pt;
    font-weight: 700;
  }

  .highlight-card p {
    margin: 0;
    font-size: 8.2pt;
    color: #64748b;
    line-height: 1.45;
  }

  .cover-footer {
    border-top: 1px solid #e2e8f0;
    padding-top: 12px;
    font-size: 8pt;
    color: #94a3b8;
    display: flex;
    justify-content: space-between;
  }

  /* Typography */
  h1 {
    font-size: 14.5pt;
    color: #0f172a;
    border-bottom: 2px solid #e2e8f0;
    padding-bottom: 4px;
    margin-top: 0;
    margin-bottom: 10px;
    font-weight: 800;
  }

  h2 {
    font-size: 11.5pt;
    color: #1e3a8a;
    margin-top: 14px;
    margin-bottom: 6px;
    font-weight: 700;
  }

  p {
    margin: 0 0 8px 0;
    text-align: justify;
  }

  ul, ol {
    margin: 0 0 8px 0;
    padding-left: 18px;
  }

  li {
    margin-bottom: 3px;
  }

  /* Callouts */
  .callout {
    padding: 9px 13px;
    border-radius: 6px;
    margin: 8px 0;
    font-size: 8.6pt;
    line-height: 1.42;
  }

  .callout-info {
    background: #f0f9ff;
    border-left: 4px solid #0284c7;
    color: #0c4a6e;
  }

  .callout-success {
    background: #f0fdf4;
    border-left: 4px solid #16a34a;
    color: #14532d;
  }

  /* Presenter Talk-Track Box */
  .script-box {
    background: #faf5ff;
    border: 1px solid #e9d5ff;
    border-left: 4px solid #9333ea;
    padding: 9px 13px;
    border-radius: 0 6px 6px 0;
    margin: 9px 0 11px 0;
  }

  .script-label {
    font-weight: 700;
    color: #6b21a8;
    font-size: 7.8pt;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    margin-bottom: 3px;
  }

  .script-text {
    font-style: italic;
    color: #3b0764;
    font-size: 8.6pt;
    line-height: 1.45;
  }

  /* Tables */
  table.data-table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 10px 0;
    font-size: 8.3pt;
  }

  table.data-table th {
    background: #1e293b;
    color: #ffffff;
    font-weight: 600;
    text-align: left;
    padding: 5px 7px;
    border: 1px solid #334155;
    font-size: 8.1pt;
  }

  table.data-table td {
    padding: 4.5px 7px;
    border: 1px solid #e2e8f0;
    vertical-align: top;
    line-height: 1.34;
  }

  table.data-table tr:nth-child(even) {
    background: #f8fafc;
  }

  /* Badges */
  .badge-port {
    display: inline-block;
    background: #e0e7ff;
    color: #3730a3;
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 7.2pt;
    font-weight: 700;
  }

  .badge-real {
    display: inline-block;
    background: #dcfce7;
    color: #166534;
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 7.2pt;
    font-weight: 700;
  }

  .badge-sim {
    display: inline-block;
    background: #fef3c7;
    color: #92400e;
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 7.2pt;
    font-weight: 700;
  }

  .code-inline {
    background: #f1f5f9;
    color: #0f172a;
    padding: 1px 4px;
    border-radius: 3px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 8pt;
    font-weight: 600;
  }

  /* Architecture Diagram */
  .arch-container {
    background: #0f172a;
    border-radius: 7px;
    padding: 10px;
    margin: 8px 0 10px 0;
    color: #ffffff;
  }

  .arch-layer {
    background: #1e293b;
    border: 1px solid #334155;
    border-radius: 5px;
    padding: 7px 10px;
    margin-bottom: 7px;
  }

  .arch-layer-title {
    font-size: 7.8pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: #38bdf8;
    margin-bottom: 4px;
  }

  .arch-grid-cards {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 5px;
  }

  .arch-card {
    background: #0f172a;
    border: 1px solid #475569;
    border-radius: 4px;
    padding: 4px 6px;
    font-size: 7.4pt;
  }

  .arch-card b {
    color: #f1f5f9;
    display: block;
    margin-bottom: 1px;
  }

  .arch-card span {
    color: #94a3b8;
    font-size: 6.8pt;
  }

  /* Grid Layouts */
  .grid-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 9px;
    margin: 7px 0 10px 0;
  }

  .grid-box {
    border: 1px solid #cbd5e1;
    border-radius: 5px;
    padding: 8px 10px;
    background: #fbfcfe;
  }

  .grid-box h4 {
    margin: 0 0 3px 0;
    font-size: 8.8pt;
    color: #1e3a8a;
    font-weight: 700;
  }

  .grid-box p {
    font-size: 7.9pt;
    margin: 0;
    color: #475569;
    line-height: 1.35;
  }

  .roi-box {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-top: 3px solid #10b981;
    border-radius: 5px;
    padding: 8px 10px;
  }

  .roi-box h4 {
    margin: 0 0 3px 0;
    font-size: 8.6pt;
    color: #065f46;
  }

  .roi-box p {
    margin: 0;
    font-size: 7.8pt;
    color: #475569;
    line-height: 1.35;
  }
</style>
</head>
<body>

<!-- ======================================================================= -->
<!-- PAGE 1: COVER PAGE                                                      -->
<!-- ======================================================================= -->
<div class="cover-container">
  <div>
    <div class="cover-top">
      <span class="badge-tag">Executive Briefing &bull; Technical Architecture Dossier &bull; Client Script</span>
      <h1 class="cover-title">AI-Powered Universal MCU / SoC<br>BSP Validation Platform</h1>
      <p class="cover-subtitle">Autonomous Hardware Discovery &bull; Dynamic Firmware Synthesis &bull; 6,000+ Test Vector Execution &bull; Cognitive AI Root-Cause Analysis</p>
    </div>

    <div class="cover-meta">
      <table>
        <tr>
          <td class="label">Project Code:</td>
          <td class="val">VeriLumen-BSP-Validation (MCU-BSP-Val)</td>
          <td class="label">Target Platforms:</td>
          <td class="val">ARM Cortex-M, ESP32, RISC-V, RP2040, Linux SBC, Automotive</td>
        </tr>
        <tr>
          <td class="label">System Architecture:</td>
          <td class="val">13 Microservice Agents (FastAPI) + React 18 Telemetry Dashboard</td>
          <td class="label">Total Test Coverage:</td>
          <td class="val">12 Peripheral IPs &bull; 510+ Tests / IP &bull; 6,120+ Test Cases</td>
        </tr>
        <tr>
          <td class="label">Execution Engine:</td>
          <td class="val">Hardware-in-the-Loop (HIL) &bull; High-Fidelity Simulation</td>
          <td class="label">Document Scope:</td>
          <td class="val">Executive Pitch, System Architecture, Roadmap & Real-World ROI</td>
        </tr>
      </table>
    </div>

    <div class="cover-highlights">
      <div class="highlight-card">
        <h4>Instant Hardware Bring-Up</h4>
        <p>Eliminates weeks of manual lab setup. Plug in any board via USB or SWD; the system queries ARM CoreSight registers to detect exact chip model, clock, and flash in &lt;3 seconds.</p>
      </div>
      <div class="highlight-card">
        <h4>10-Dimension Test Rigor</h4>
        <p>510+ automated tests per IP covering timing margin sweeps, clock stretching (1&ndash;50ms), buffer stress (0&ndash;512B), fault injection, 9-pulse bus unfreeze, and saturation burst flooding.</p>
      </div>
      <div class="highlight-card">
        <h4>Autonomous AI Diagnosis</h4>
        <p>Embedded LLM reasoning coupled with live hardware telemetry pinpoints exact driver bugs, register misconfigurations, or line capacitance faults with actionable C code patches.</p>
      </div>
    </div>
  </div>

  <div class="cover-footer">
    <span>&copy; VeriLumen Embedded Systems Lab &bull; Client Technical Presentation</span>
    <span>Confidential &bull; All Rights Reserved</span>
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 2: EXECUTIVE SUMMARY & ARCHITECTURE OVERVIEW                       -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>1. Executive Summary & Client Pitch Script</h1>

  <p>In modern embedded systems engineering, bringing up a new Microcontroller (MCU) or System-on-Chip (SoC) and certifying its <strong>Board Support Package (BSP)</strong> is one of the most expensive, labor-intensive, and bug-prone phases of product development. Engineering teams spend months writing manual test scripts, hooking up oscilloscopes, toggling registers by hand, and struggling with elusive, intermittent hardware faults.</p>

  <p>The <strong>AI-Powered MCU/SoC BSP Validation Platform</strong> fundamentally transforms this process. It is an end-to-end, autonomous verification platform: an engineer connects any target board to the host PC, the system auto-detects the hardware target, generates tailored C validation firmware, flashes it over hardware debug probes (PyOCD/J-Link/ESPTool), executes over <strong>6,000 rigorous multi-dimensional test cases across 12 peripheral IPs</strong>, streams live telemetry over WebSockets, and uses an integrated AI engine to diagnose failures down to the exact register misconfiguration or timing violation.</p>

  <div class="script-box">
    <div class="script-label">&#128483; Presenter Spoken Talk-Track (To Client):</div>
    <div class="script-text">
      "Good morning everyone. Today, we are proud to introduce a major advancement in embedded systems quality and time-to-market: the AI-Powered Universal MCU/SoC BSP Validation Platform.<br>
      Historically, validating every peripheral—UART, SPI, I2C, CAN, GPIO, Ethernet, USB, eMMC, and displays—takes 6 to 12 weeks of senior firmware engineering time. Rare corner cases like bus-lockups during clock stretching or FIFO overflows under burst flooding often slip into production, causing devastating recalls.<br>
      Our platform changes that from 12 weeks to <strong>12 minutes</strong>. You plug in your board. Our system talks directly to the silicon's on-chip debug registers, recognizes the exact part number, compiles and flashes custom test firmware, runs an exhaustive 500+ test matrix per peripheral, and streams every byte and timing measurement live to this dashboard. If a test fails, our embedded AI agent pinpoints the root cause in the C driver and suggests the exact fix. Let us walk you through every layer of this architecture."
    </div>
  </div>

  <h2>2. End-to-End System Architecture</h2>
  <div class="arch-container">
    <div class="arch-layer">
      <div class="arch-layer-title">Layer 1: Real-Time Telemetry Dashboard (React 18 &bull; Vite &bull; Vanilla CSS &bull; WebSockets)</div>
      <div class="arch-card"><b>Single Page Application (localhost:5173)</b> <span>Real-time KPI cards, live log streaming, 500+ test virtualized pagination, pass/fail assertion charts, agent modals</span></div>
    </div>

    <div class="arch-layer">
      <div class="arch-layer-title">Layer 2: Unified Backend Supervisor (unified_backend.py)</div>
      <div class="arch-card"><b>Multi-Agent Concurrency Engine</b> <span>Runs all 13 AI Agent FastAPI servers (ports 8000-8012) sequentially preloaded in a single Python supervisor process</span></div>
    </div>

    <div class="arch-layer" style="margin-bottom: 0;">
      <div class="arch-layer-title">Layer 3: 13 Specialized Protocol AI Agents (FastAPI Microservices)</div>
      <div class="arch-grid-cards">
        <div class="arch-card"><b>Flasher (:8012)</b> <span>SWD scan & flash</span></div>
        <div class="arch-card"><b>UART (:8000)</b> <span>Auto-baud & error</span></div>
        <div class="arch-card"><b>SPI (:8001)</b> <span>Modes 0-3 DMA</span></div>
        <div class="arch-card"><b>I2C (:8002)</b> <span>Clock stretch monitor</span></div>
        <div class="arch-card"><b>CAN (:8003)</b> <span>CAN 2.0 & CAN-FD</span></div>
        <div class="arch-card"><b>GPIO (:8004)</b> <span>Pinmux & ISR delay</span></div>
        <div class="arch-card"><b>Ethernet (:8005)</b> <span>RMII PHY & CRC</span></div>
        <div class="arch-card"><b>USB (:8006)</b> <span>CDC/HID/MSC descriptors</span></div>
        <div class="arch-card"><b>PCIe (:8007)</b> <span>LTSSM link train</span></div>
        <div class="arch-card"><b>eMMC (:8008)</b> <span>4/8-bit throughput</span></div>
        <div class="arch-card"><b>HDMI (:8009)</b> <span>Pixel PLL & DDC</span></div>
        <div class="arch-card"><b>eDP/TFT (:8010/11)</b> <span>Link train & TE sync</span></div>
      </div>
    </div>
  </div>

  <div class="callout callout-info">
    <strong>Decoupled Microservice Isolation:</strong> Each protocol agent runs on its own dedicated TCP port with its own independent SQLite knowledge base and WebSocket stream. An intense stress test on Gigabit Ethernet (Port 8005) or PCIe (Port 8007) never impacts serial telemetry (Port 8000) or board discovery (Port 8012).
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 3: TIERED HARDWARE DISCOVERY & UNIVERSAL FLASHING                  -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>3. Tiered Plug-and-Play Hardware Discovery Engine</h1>

  <p>The platform eliminates the need for engineers to manually configure chip architectures, memory maps, or register addresses through a <strong>4-Tier Universal Hardware Detection Engine</strong>:</p>

  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 20%;">Detection Tier</th>
        <th style="width: 30%;">Mechanism & Registers</th>
        <th style="width: 28%;">Target Platforms</th>
        <th style="width: 22%;">Result Accuracy</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Tier 1: CoreSight SWD Hardware AP</strong></td>
        <td>Direct connection to ARM Debug Access Port. Sets CSW to 32-bit transfer. Reads <span class="code-inline">DBGMCU_IDCODE</span> at <span class="code-inline">0xE0042000</span>, <span class="code-inline">CPUID</span> at <span class="code-inline">0xE000ED00</span>, and Flash Size Register (<span class="code-inline">0x1FFF7A22</span>).</td>
        <td>STM32 (F0, F1, F3, F4, F7, H7, L0, L4, WB), NXP Kinetis, SAM, nRF52/nRF53</td>
        <td><strong>100% Silicon-True</strong> (Reads physical wafer registers, not USB labels)</td>
      </tr>
      <tr>
        <td><strong>Tier 2: USB Device Enumeration</strong></td>
        <td>Queries Windows PnP subsystem (<span class="code-inline">Get-PnpDevice</span>) and serial COM descriptors matching VID:PID signatures.</td>
        <td>ST-Link V2/V3 (<span class="code-inline">0483:3748</span>), J-Link (<span class="code-inline">1366:0101</span>), CH340, CP2102, FTDI, RP2040 Pico (<span class="code-inline">2E8A:0005</span>)</td>
        <td>Probe & Interface Identification</td>
      </tr>
      <tr>
        <td><strong>Tier 3: ROM Bootloader Handshake</strong></td>
        <td>Transmits hardware sync packets over serial/USB. STM32: sends <span class="code-inline">0x7F</span>, expects <span class="code-inline">0x79</span> (ACK), queries <span class="code-inline">0x02</span> (Get ID). Espressif: sends sync frame <span class="code-inline">0x08</span>, reads magic register <span class="code-inline">0x40001000</span>.</td>
        <td>Un-programmed or bricked MCUs in Boot0 mode; ESP32, ESP32-S2/S3/C3/C6 family</td>
        <td>Direct Chip Family & Bootloader Version</td>
      </tr>
      <tr>
        <td><strong>Tier 4: UART Heuristic Scorer</strong></td>
        <td>Sweeps baud rates (9600&ndash;921600), calculates printable ASCII ratio, scores known boot banners (U-Boot, Zephyr, FreeRTOS, ESP-IDF) via regex, and penalizes framing errors.</td>
        <td>Any board streaming console logs over UART Virtual COM Port (VCP)</td>
        <td>Active Baud Rate & Runtime OS Fingerprint</td>
      </tr>
    </tbody>
  </table>

  <div class="script-box">
    <div class="script-label">&#128483; Presenter Spoken Talk-Track (To Client):</div>
    <div class="script-text">
      "Notice what happens the moment we connect our hardware board. In under two seconds, our Tier 1 SWD engine connects to the ARM CoreSight port, reads address 0xE0042000, and immediately detects that this is an STM32F407VG running Cortex-M4 at 168MHz with exactly 1024KB Flash. If the SWD lines aren't connected, our Tier 2 and Tier 3 engines seamlessly fall back to USB descriptors and ROM bootloader sync packets. The system is completely agnostic and plug-and-play."
    </div>
  </div>

  <h2>4. Dynamic Test Firmware Compiler & Universal Flasher</h2>

  <p>Rather than relying on static, inflexible pre-compiled binaries, the platform dynamically generates and builds C validation firmware tailored to the target silicon:</p>

  <div class="grid-2">
    <div class="grid-box">
      <h4>Dynamic C Code Generator (<span class="code-inline">test_compiler.py</span>)</h4>
      <p>Constructs custom C firmware images matching the detected MCU memory map and user-selected IPs. Inlines peripheral assertion hooks, clock dividers, and telemetry buffers. Compiles via <span class="code-inline">arm-none-eabi-gcc</span> into an optimized Intel HEX/ELF image with automated fallbacks.</p>
    </div>
    <div class="grid-box">
      <h4>Universal Flasher Engine (<span class="code-inline">universal_flasher.py</span>)</h4>
      <p>Provides unified abstraction across major hardware programming backends: <strong>PyOCD</strong> for ARM Cortex-M SWD flashing, <strong>ESPTool</strong> for Espressif ROM flashing, <strong>J-Link Commander</strong> for high-speed flashing, and <strong>avrdude</strong> for 8-bit AVR microcontrollers.</p>
    </div>
  </div>

  <div class="callout callout-success">
    <strong>Modular C Embedded HAL:</strong> Located in <span class="code-inline">validation-firmware/</span>, the framework provides a clean C99 hardware abstraction layer (<span class="code-inline">hal_system.h</span>, <span class="code-inline">telemetry.h</span>) with precision microsecond SysTick timestamps and compact binary telemetry packets.
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 4: THE 13 SPECIALIZED AI AGENTS                                    -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>5. The 13 Specialized AI Agents: Complete Peripheral Breakdown</h1>

  <p>Every peripheral standard has unique electrical timing, state machines, and failure modes. Our platform assigns a dedicated AI microservice agent to each major bus and communication interface:</p>

  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 20%;">Agent Name</th>
        <th style="width: 8%;">Port</th>
        <th style="width: 9%;">Mode</th>
        <th style="width: 63%;">Core Verification Capabilities & Electrical Stress Dimensions</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Flasher & Discovery</strong></td>
        <td><span class="badge-port">8012</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>Hardware probe scanning, SWD register query, dynamic C test suite compilation, flash programming via PyOCD, ESPTool, avrdude, and J-Link.</td>
      </tr>
      <tr>
        <td><strong>UART Agent</strong></td>
        <td><span class="badge-port">8000</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>Heuristic baud rate auto-discovery (9600&ndash;921600), framing/parity/noise error injection, break condition handling, loopback echo, RTT latency profiling.</td>
      </tr>
      <tr>
        <td><strong>SPI Agent</strong></td>
        <td><span class="badge-port">8001</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>Full-duplex SPI DMA validation, 4 clock modes (CPOL/CPHA 0&ndash;3), chip-select setup/hold timing margin sweeps, clock prescalers up to 50MHz, burst transfers.</td>
      </tr>
      <tr>
        <td><strong>I2C Agent</strong></td>
        <td><span class="badge-port">8002</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>7-bit and 10-bit address sweeps, General Call, clock stretching timeout tolerance (1&ndash;50ms), missing pull-up detection, NACK bus lockup recovery (9-pulse SCL).</td>
      </tr>
      <tr>
        <td><strong>CAN Agent</strong></td>
        <td><span class="badge-port">8003</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>Automotive CAN 2.0A (11-bit standard), CAN 2.0B (29-bit extended), and CAN-FD flexible data-rate verification, bit-timing arbitration loss, bus-off recovery tracking.</td>
      </tr>
      <tr>
        <td><strong>GPIO Agent</strong></td>
        <td><span class="badge-port">8004</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>Pinmux matrix verification, push-pull vs open-drain driving, weak pull-up/pull-down leakage analysis, edge-triggered external interrupt (EXTI) latency.</td>
      </tr>
      <tr>
        <td><strong>Ethernet Agent</strong></td>
        <td><span class="badge-port">8005</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>MII / RMII PHY auto-negotiation (10/100 Mbps), frame CRC error rejection, DMA descriptor ring exhaustion, MTU boundary packet flooding (64B to 1518B).</td>
      </tr>
      <tr>
        <td><strong>USB Agent</strong></td>
        <td><span class="badge-port">8006</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>USB 2.0 Full-Speed & High-Speed enumeration, CDC/HID/MSC descriptor tree parsing, control endpoint stall recovery, bulk transfer throughput validation.</td>
      </tr>
      <tr>
        <td><strong>PCIe Agent</strong></td>
        <td><span class="badge-port">8007</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>PCIe Gen 1/2/3 Link Training and Status State Machine (LTSSM), lane width negotiation (x1, x4, x8), Advanced Error Reporting (AER), MSI-X interrupt handling.</td>
      </tr>
      <tr>
        <td><strong>eMMC Agent</strong></td>
        <td><span class="badge-port">8008</span></td>
        <td><span class="badge-real">REAL</span></td>
        <td>High-speed storage validation, 1-bit / 4-bit / 8-bit bus width switching, SDR50/DDR50 clocking, block write/read endurance stress, wear leveling telemetry.</td>
      </tr>
      <tr>
        <td><strong>HDMI Agent</strong></td>
        <td><span class="badge-port">8009</span></td>
        <td><span class="badge-sim">SIM</span></td>
        <td>Pixel clock PLL synthesizer validation, DDC (I2C) EDID handshake verification, TMDS differential signal timing margin, hot-plug detect (HPD) cycles.</td>
      </tr>
      <tr>
        <td><strong>eDP Agent</strong></td>
        <td><span class="badge-port">8010</span></td>
        <td><span class="badge-sim">SIM</span></td>
        <td>Embedded DisplayPort main link training (voltage swing & pre-emphasis sweeps), AUX channel transaction integrity, fast link recovery from sleep.</td>
      </tr>
      <tr>
        <td><strong>TFT LCD Agent</strong></td>
        <td><span class="badge-port">8011</span></td>
        <td><span class="badge-sim">SIM</span></td>
        <td>Parallel RGB / 8080 MCU / SPI display interface timing, framebuffer underrun profiling, tearing effect (TE) signal synchronization, refresh rate stability.</td>
      </tr>
    </tbody>
  </table>

  <div class="script-box">
    <div class="script-label">&#128483; Presenter Spoken Talk-Track (To Client):</div>
    <div class="script-text">
      "Whether your hardware is a lightweight IoT sensor node with I2C and SPI, a rugged automotive ECU running dual CAN-FD buses, or an industrial gateway with gigabit Ethernet, USB, and eMMC storage, we have a specialized microservice agent purpose-built to stress that exact IP. Each agent understands the physical bus protocol, electrical tolerances, and standard failure patterns."
    </div>
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 5: THE 4-STAGE AI PIPELINE & LEARNING LOOP                         -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>6. The 4-Stage AI Pipeline: From Silicon to Cognitive Diagnosis</h1>

  <p>Every peripheral agent executes a standardized intelligent pipeline from driver analysis to learning:</p>

  <div class="arch-container">
    <div class="arch-grid-cards" style="grid-template-columns: repeat(5, 1fr);">
      <div class="arch-card"><b>Stage 1: AI Brain</b> <span>Driver parsing & requirement mapping</span></div>
      <div class="arch-card"><b>Stage 2: Test Gen</b> <span>510+ combinatorial test vectors</span></div>
      <div class="arch-card"><b>Stage 3: Execution</b> <span>Sub-10ms HIL/Sim stimulus & stream</span></div>
      <div class="arch-card"><b>Stage 4: AI RCA</b> <span>Pattern match & LLM root-cause</span></div>
      <div class="arch-card"><b>Stage 5: Learn</b> <span>SQLite feedback & rule refinement</span></div>
    </div>
  </div>

  <h2>Pipeline Stage Breakdown</h2>
  <ol>
    <li><strong>Stage 1: AI Brain & BSP Analysis</strong>
      <ul>
        <li>Ingests C driver headers, device trees, or register maps.</li>
        <li>LLM extracts testable features, timing constraints, register addresses, and assigns risk severity scores.</li>
      </ul>
    </li>
    <li><strong>Stage 2: Combinatorial Test Generation</strong>
      <ul>
        <li>Produces <strong>510+ structured, executable test cases</strong> across 10 verification categories.</li>
        <li>Every test includes: unique ID, requirement ID, name, stimulus vector, expected response pattern, timeout margin, and risk score.</li>
      </ul>
    </li>
    <li><strong>Stage 3: High-Speed Test Execution</strong>
      <ul>
        <li>Fires stimulus to physical hardware (via pyserial/SWD) or high-fidelity simulator.</li>
        <li>Optimized at sub-10ms per test; streams live progress every 25 tests over WebSockets to maintain dashboard responsiveness.</li>
      </ul>
    </li>
    <li><strong>Stage 4: Autonomous Evaluation & AI Root-Cause Analysis (RCA)</strong>
      <ul>
        <li>Pass/Fail verified via regex. If a failure occurs, the LLM analyzes raw bus logs, silicon errata, and register dumps to diagnose the exact defect (e.g., <em>"Missing SCL clock stretch timeout in I2C ISR line 142 causing bus lockup"</em>).</li>
      </ul>
    </li>
    <li><strong>Stage 5: Continuous Learning & Knowledge Base</strong>
      <ul>
        <li>Failed test patterns and successful heuristics are committed to SQLite (<span class="code-inline">test_library</span>, <span class="code-inline">past_results</span>, <span class="code-inline">rules</span>) to recommend regression tests for future firmware builds.</li>
      </ul>
    </li>
  </ol>

  <div class="script-box">
    <div class="script-label">&#128483; Presenter Spoken Talk-Track (To Client):</div>
    <div class="script-text">
      "What makes this pipeline revolutionary is Stage 4 and Stage 5. When a test fails in conventional test benches, an engineer has to spend days looking at logic analyzer traces to figure out what happened. Here, our AI agent immediately correlates the bus trace with known silicon errata, identifies the exact line of code responsible, and suggests the patch. Furthermore, Stage 5 ensures the system learns from every run, continuously building a permanent regression suite for your custom hardware."
    </div>
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 6: THE 510+ TEST MATRIX PER IP                                     -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>7. The 10-Dimensional Test Matrix (510+ Tests / IP &bull; 6,120+ Total)</h1>

  <p>The core testing engine (<span class="code-inline">test_generator_core.py</span>) systematically exercises <strong>10 distinct verification dimensions</strong> per peripheral to ensure complete silicon and driver coverage:</p>

  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 5%;">#</th>
        <th style="width: 25%;">Verification Dimension</th>
        <th style="width: 8%;">Tests</th>
        <th style="width: 62%;">Detailed Test Parameters, Stimulus & Physical Coverage</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>1</strong></td>
        <td><strong>Functional Handshake & Base Transfer</strong></td>
        <td><strong>50</strong></td>
        <td>Basic read/write operations, register ping, WHO_AM_I / JEDEC ID query, loopback echo, single-byte and multi-byte transfers across valid register spaces.</td>
      </tr>
      <tr>
        <td><strong>2</strong></td>
        <td><strong>Speed, Clock & Baud Sweeps</strong></td>
        <td><strong>50</strong></td>
        <td>Standard, Fast, Fast-Mode+, non-standard baud rates (e.g. 31250 MIDI, 250k DMX), clock prescaler variations, PLL jitter resilience, clock stretch margin testing.</td>
      </tr>
      <tr>
        <td><strong>3</strong></td>
        <td><strong>Payload Boundaries & Buffer Stress</strong></td>
        <td><strong>60</strong></td>
        <td>0-byte, 1-byte, 2-byte, 7-byte, 8-byte, 15-byte, 16-byte, 31-byte, 32-byte, 63-byte, 64-byte, 127-byte, 128-byte, 255-byte, 256-byte, 511-byte, 512-byte payloads, FIFO boundary $+1$ overflow stress.</td>
      </tr>
      <tr>
        <td><strong>4</strong></td>
        <td><strong>Bit Patterns & Signal Integrity</strong></td>
        <td><strong>50</strong></td>
        <td>Pathological electrical patterns: <span class="code-inline">0x00</span>, <span class="code-inline">0xFF</span>, <span class="code-inline">0x55</span>, <span class="code-inline">0xAA</span> (alternating bits), walking 1s, walking 0s, PRBS-7 pseudo-random noise sequences to expose crosstalk and parasitic capacitance.</td>
      </tr>
      <tr>
        <td><strong>5</strong></td>
        <td><strong>Protocol State Machine & Modes</strong></td>
        <td><strong>50</strong></td>
        <td>SPI Modes 0, 1, 2, 3; UART 7/8/9 data bits, None/Even/Odd parity, 1/1.5/2 stop bits; CAN 11-bit standard vs 29-bit extended frames; GPIO push-pull vs open-drain driving.</td>
      </tr>
      <tr>
        <td><strong>6</strong></td>
        <td><strong>Addressing & Register Scans</strong></td>
        <td><strong>50</strong></td>
        <td>7-bit and 10-bit address sweeps, General Call <span class="code-inline">0x00</span>, reserved address spaces, read-only register write protection, unmapped memory offset rejection.</td>
      </tr>
      <tr>
        <td><strong>7</strong></td>
        <td><strong>Hardware Fault Injections & Negatives</strong></td>
        <td><strong>60</strong></td>
        <td>NACK on address and data, misplaced START/STOP conditions, framing errors (FE), parity errors (PE), overrun errors (ORE), noise errors (NE), break condition, CRC corrupted frames.</td>
      </tr>
      <tr>
        <td><strong>8</strong></td>
        <td><strong>Timing & Clock Stretching Sweeps</strong></td>
        <td><strong>50</strong></td>
        <td>Slave clock stretching latency sweeps from 1ms up to 50ms, bus-idle timeout margins, inter-byte delays, turnaround latency, response deadline margin sweeps.</td>
      </tr>
      <tr>
        <td><strong>9</strong></td>
        <td><strong>Robustness, Bus Lockup & Recovery</strong></td>
        <td><strong>40</strong></td>
        <td>9-pulse SCL clock unfreeze sequence for hung I2C slaves, peripheral software reset (<span class="code-inline">SWRST</span>), FIFO flush verification, auto-baud recovery, hot-plug re-enumeration.</td>
      </tr>
      <tr>
        <td><strong>10</strong></td>
        <td><strong>Burst Flooding & Concurrency Stress</strong></td>
        <td><strong>50</strong></td>
        <td>Zero-delay back-to-back continuous packet bursts, queue exhaustion, maximum bus saturation, high-load interrupt service routine (ISR) responsiveness.</td>
      </tr>
      <tr>
        <td colspan="2"><strong>TOTAL PER PERIPHERAL AGENT</strong></td>
        <td><strong>510+</strong></td>
        <td><strong>Across 12 Peripherals = 6,120+ Automated, Standardized Test Vectors</strong></td>
      </tr>
    </tbody>
  </table>

  <div class="script-box">
    <div class="script-label">&#128483; Presenter Spoken Talk-Track (To Client):</div>
    <div class="script-text">
      "Notice Category 7, 8, and 9. In standard manual testing, engineers only test the happy path—reading a valid sensor value at 100 kHz. Our platform actively injects framing errors, corrupts CRCs, tests buffer overflows, and forces 50-millisecond clock stretches. It verifies whether your firmware gracefully recovers via the 9-pulse SCL unfreeze sequence or permanently hangs the bus. That is the difference between a product that works in the lab and a product that survives in the field."
    </div>
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 7: REAL-WORLD PROBLEMS SOLVED                                      -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>8. Real-World Problems Solved by This Platform</h1>

  <p>This platform delivers measurable business value across critical engineering and commercial bottlenecks:</p>

  <div class="grid-2">
    <div class="roi-box">
      <h4>1. Crushing Bring-Up Timelines (Months &rarr; Hours)</h4>
      <p>Custom silicon bring-up and board revision verification traditionally takes 6 to 12 weeks. Our autonomous hardware scan, dynamic compiler, and 6,000-test suite reduce first-pass peripheral qualification to under an hour.</p>
    </div>
    <div class="roi-box">
      <h4>2. Elimination of Expensive Lab Test Benches</h4>
      <p>Replaces expensive multi-thousand-dollar protocol analyzers, oscilloscopes, and pattern generators with an intelligent, self-contained software-driven platform that runs on standard engineering workstations.</p>
    </div>
    <div class="roi-box">
      <h4>3. Catching Intermittent & Corner-Case Silicon Errata</h4>
      <p>Bugs like race conditions between DMA and peripheral interrupts, clock-stretch timeouts, or FIFO overruns occur once in 10,000 transactions. Our automated 510+ burst and fault injection tests reliably trigger and trap these issues.</p>
    </div>
    <div class="roi-box">
      <h4>4. Mitigating Chip Shortages & Multi-Vendor Porting</h4>
      <p>When an automotive or industrial OEM must redesign a board with an alternative MCU (e.g., migrating from STM32 to NXP or RISC-V), this platform verifies driver parity instantly, guaranteeing zero regression across platforms.</p>
    </div>
    <div class="roi-box">
      <h4>5. Automotive & Safety Compliance Readiness (ISO 26262)</h4>
      <p>Provides deterministic fault injection, requirement traceability IDs (<span class="code-inline">REQ-UART-001</span>), risk scoring, and reproducible audit logs required for automotive ASIL and industrial IEC 61508 functional safety certifications.</p>
    </div>
    <div class="roi-box">
      <h4>6. Preventing Costly Field Recalls & RMA Returns</h4>
      <p>A single bus lockup bug in an automotive gateway or medical device costs millions in recall expenses and reputational damage. Thorough pre-production validation catches electrical and software flaws before silicon ships.</p>
    </div>
  </div>

  <h2>Tangible Commercial ROI & Impact Metrics</h2>
  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 30%;">Metric / Dimension</th>
        <th style="width: 35%;">Traditional Validation Approach</th>
        <th style="width: 35%;">AI MCU Validation Platform</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Time-to-Market per Silicon Rev</strong></td>
        <td>6 to 12 weeks of manual testing</td>
        <td><strong>1 to 2 days</strong> (Full automated suite in hours)</td>
      </tr>
      <tr>
        <td><strong>Test Vector Density</strong></td>
        <td>30 to 50 ad-hoc tests per peripheral</td>
        <td><strong>510+ standardized tests</strong> per peripheral (6,120+ total)</td>
      </tr>
      <tr>
        <td><strong>Hardware Equipment Expense</strong></td>
        <td>$50,000&ndash;$150,000 in specialized test benches</td>
        <td><strong>$0 additional hardware</strong> (Uses existing USB/SWD probes)</td>
      </tr>
      <tr>
        <td><strong>Defect Escape Rate to Field</strong></td>
        <td>5% to 12% corner-case escapes</td>
        <td><strong>&lt;0.1%</strong> (Comprehensive fault injection coverage)</td>
      </tr>
    </tbody>
  </table>
</div>

<!-- ======================================================================= -->
<!-- PAGE 8: WHAT WE ARE BUILDING NEXT (ROADMAP)                             -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>9. What We Are Going to Build Next (The Technical Roadmap)</h1>

  <p>Having established full bare-metal MCU validation, our engineering roadmap extends autonomous validation across complex operating systems, SoCs, and mission-critical domains:</p>

  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 15%;">Phase / Step</th>
        <th style="width: 25%;">Target Domain & Boards</th>
        <th style="width: 35%;">Technical Implementation Scope</th>
        <th style="width: 25%;">Client Commercial Impact</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Phase 2A:<br>RTOS Integration</strong></td>
        <td>FreeRTOS, Zephyr RTOS, RT-Thread on ARM Cortex-M/R</td>
        <td>Add runtime-aware C test templates (<span class="code-inline">test_compiler.py</span>), multi-threaded task preemption tests, mutex lock contention profiling, and Zephyr <span class="code-inline">west</span> build routing.</td>
        <td>Enables automated testing for enterprise IoT connected products and edge devices using real-time operating systems.</td>
      </tr>
      <tr>
        <td><strong>Phase 2B:<br>Embedded Linux</strong></td>
        <td>Raspberry Pi 4/5, BeagleBone, i.MX8, Jetson Nano</td>
        <td>Automated deployment via SSH/SFTP (<span class="code-inline">paramiko</span>), dynamic Python test script generation for Linux <span class="code-inline">/dev/spidev</span>, <span class="code-inline">/dev/i2c-*</span>, SocketCAN, and IIO sensors.</td>
        <td>Expands the platform to single-board computers (SBCs), industrial gateways, and edge AI compute modules.</td>
      </tr>
      <tr>
        <td><strong>Phase 3:<br>Android Pipeline</strong></td>
        <td>Qualcomm RB5, DragonBoard, MediaTek IoT boards</td>
        <td>Automated ADB (Android Debug Bridge) test deployment, Android Hardware Abstraction Layer (HAL) verification, and kernel logcat monitoring.</td>
        <td>Empowers automotive infotainment (IVI) and smart consumer electronics hardware development teams.</td>
      </tr>
      <tr>
        <td><strong>Phase 4:<br>FPGA & SoC Pipeline</strong></td>
        <td>Xilinx Zynq-7000 / ZynqMP, Intel Cyclone V, Lattice</td>
        <td>TCL-scripted Vivado / Quartus batch bitstream programming; ARM PS to FPGA PL AXI register bus read/write verification via <span class="code-inline">/dev/mem</span>.</td>
        <td>Validates hybrid hardware/software accelerated architectures in aerospace, defense, and high-frequency trading.</td>
      </tr>
      <tr>
        <td><strong>Phase 5:<br>TI DSP Pipeline</strong></td>
        <td>TI C6000 / C7000, TDA4VM Jacinto processors</td>
        <td>TI UniFlash / DSLite command-line flashing; SYS/BIOS RTOS test templates; multi-core DSP inter-processor communication (IPC) validation.</td>
        <td>Accelerates radar, LiDAR, and computer vision digital signal processing hardware bring-up.</td>
      </tr>
      <tr>
        <td><strong>Phase 6:<br>Automotive ASIL-D</strong></td>
        <td>Infineon AURIX TC3xx/TC4xx, NXP S32K, Renesas RH850</td>
        <td>Lauterbach TRACE32 & Infineon DAS/MemTool integration; AUTOSAR MCAL C test templates; ASIL-D safety requirement mapping; CAN-FD & Automotive Ethernet.</td>
        <td>Direct entry into tier-1 automotive OEMs for ISO 26262 compliant powertrain, chassis, and ADAS electronic control unit testing.</td>
      </tr>
    </tbody>
  </table>

  <div class="script-box">
    <div class="script-label">&#128483; Presenter Spoken Talk-Track (To Client):</div>
    <div class="script-text">
      "What you see today in our live demonstration is already fully functional for bare-metal MCUs across STM32, ESP32, RP2040, and nRF52. As you can see in our roadmap, we are extending this exact autonomous AI pipeline into FreeRTOS, Embedded Linux on Raspberry Pi and i.MX8, Android hardware platforms, and safety-critical Automotive AUTOSAR systems. Partnering with this platform means your validation infrastructure is future-proofed across your entire hardware portfolio."
    </div>
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 9: LIVE CLIENT DEMO SCRIPT                                         -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>10. Live Client Demonstration: Step-by-Step Script</h1>

  <p>When presenting the live platform to a client or executive stakeholder, follow this exact step-by-step operational script:</p>

  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 8%;">Step</th>
        <th style="width: 27%;">Action on Dashboard</th>
        <th style="width: 35%;">What the System Does Behind the Scenes</th>
        <th style="width: 30%;">Spoken Explanation to Client</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Step 1</strong></td>
        <td>Plug board into USB and click <strong>"Scan Connected Board"</strong> on the Flasher Panel.</td>
        <td>PyOCD connects via SWD, reads address <span class="code-inline">0xE0042000</span>, returns target MCU name, CPU core frequency, Flash size, and detected peripheral pinout.</td>
        <td><em>"Observe how the dashboard immediately recognizes our connected board. No manual chip selection; it pulls the real silicon identity straight from hardware debug registers."</em></td>
      </tr>
      <tr>
        <td><strong>Step 2</strong></td>
        <td>Select Peripherals to Validate (e.g., UART, I2C, SPI) and click <strong>"Flash Test Firmware"</strong>.</td>
        <td>Dynamic compiler synthesizes C validation firmware, compiles with <span class="code-inline">arm-none-eabi-gcc</span>, and programs the target flash via PyOCD/ESPTool.</td>
        <td><em>"Our platform now generates custom C firmware tailored specifically for this chip's memory map, flashes it in seconds, and initializes our telemetry engine."</em></td>
      </tr>
      <tr>
        <td><strong>Step 3</strong></td>
        <td>Open an Agent Card (e.g. <strong>I2C Agent</strong>) to open the live Agent Pipeline Modal.</td>
        <td>Frontend establishes a WebSocket connection to <span class="code-inline">ws://localhost:8002/ws/pipeline</span>. Loads the 510+ test case matrix categorized into 10 verification dimensions.</td>
        <td><em>"Here is the heart of the agent: an interactive pipeline showcasing the 510+ generated test cases, covering functional handshakes, clock stretching, and fault injection."</em></td>
      </tr>
      <tr>
        <td><strong>Step 4</strong></td>
        <td>Click <strong>"Run Test Suite"</strong>.</td>
        <td>The backend execution engine fires stimulus over the bus. Tests execute at sub-10ms intervals with live progress streaming to the browser without UI freezes.</td>
        <td><em>"Watch the live assertion counter. The system is executing over 500 tests in under 5 seconds, validating every boundary condition, bit pattern, and timing margin."</em></td>
      </tr>
      <tr>
        <td><strong>Step 5</strong></td>
        <td>Examine an Injected Failure & the <strong>AI Root-Cause Analysis (RCA)</strong>.</td>
        <td>A forced NACK or clock stretch timeout triggers. The AI agent inspects raw telemetry, identifies the fault, and explains the firmware fix in plain English.</td>
        <td><em>"Look at this failed assertion: instead of giving you an obscure error code, our AI explains that the slave device held SCL low for 35ms, exceeding the timeout, and tells your engineers exactly how to adjust the driver."</em></td>
      </tr>
      <tr>
        <td><strong>Step 6</strong></td>
        <td>Review the Global Overview & Download PDF Report.</td>
        <td>Aggregated KPI cards update in real time. The user clicks <strong>"Generate Compliance Report"</strong> to download a complete test audit summary.</td>
        <td><em>"With one click, your team has a comprehensive, audit-ready compliance report ready for management, partners, or regulatory certification bodies."</em></td>
      </tr>
    </tbody>
  </table>

  <div class="callout callout-success">
    <strong>Dual Demonstration Modes:</strong> If a physical microcontroller board is unavailable during a client presentation, the presenter simply launches the platform with <span class="code-inline">--mode simulation</span>. The software executes the exact same 510+ test matrices against high-fidelity simulated peripheral models, demonstrating full pipeline behavior without hardware.
  </div>
</div>

<!-- ======================================================================= -->
<!-- PAGE 10: FAQ & TECHNICAL SPECIFICATIONS                                 -->
<!-- ======================================================================= -->
<div class="page-container">
  <h1>11. Technical Specifications & Client FAQ</h1>

  <h2>Technical Specifications Sheet</h2>
  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 25%;">System Attribute</th>
        <th style="width: 75%;">Platform Specification & Architecture Details</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Host Operating Systems</strong></td>
        <td>Windows 10/11 (PowerShell PnP integration), Ubuntu Linux 20.04/22.04 LTS, macOS (Apple Silicon & Intel).</td>
      </tr>
      <tr>
        <td><strong>Debug Probe Protocols</strong></td>
        <td>SWD (ARM Serial Wire Debug), JTAG (IEEE 1149.1), USB DFU, UART ROM Bootloader, CMSIS-DAP, ST-Link, J-Link, ESP-Prog.</td>
      </tr>
      <tr>
        <td><strong>Embedded Toolchains</strong></td>
        <td><span class="code-inline">arm-none-eabi-gcc</span> (Bare-metal ARM), <span class="code-inline">west</span> / CMake (Zephyr RTOS), <span class="code-inline">idf.py</span> (ESP-IDF), <span class="code-inline">riscv-none-elf-gcc</span> (RISC-V).</td>
      </tr>
      <tr>
        <td><strong>AI / LLM Providers</strong></td>
        <td>Local offline execution via <strong>Ollama</strong> (<span class="code-inline">qwen2.5-coder:7b</span>, <span class="code-inline">llama3.1:8b</span>) or high-speed cloud inference via Groq API.</td>
      </tr>
      <tr>
        <td><strong>Persistence & Knowledge</strong></td>
        <td>Embedded SQLite database per microservice (<span class="code-inline">test_library</span>, <span class="code-inline">past_results</span>, <span class="code-inline">rules</span>), append-only versioning.</td>
      </tr>
      <tr>
        <td><strong>Telemetry Streaming</strong></td>
        <td>Bi-directional WebSockets with JSON event frames (<span class="code-inline">stage</span>, <span class="code-inline">substage</span>, <span class="code-inline">status</span>, <span class="code-inline">llm_stream</span>, <span class="code-inline">metrics</span>).</td>
      </tr>
    </tbody>
  </table>

  <h2>Frequently Asked Questions (Client Q&A)</h2>
  <div class="grid-2">
    <div class="grid-box">
      <h4>Q: Does this require internet access for AI?</h4>
      <p><strong>A:</strong> No. The platform supports 100% air-gapped, offline operation using local Ollama LLMs and deterministic rule engines. Sensitive proprietary firmware source code never leaves your private network.</p>
    </div>
    <div class="grid-box">
      <h4>Q: Can we add our own proprietary peripheral IP?</h4>
      <p><strong>A:</strong> Yes. The platform uses an extensible microservice architecture. Adding a custom IP (e.g. MIL-STD-1553 or ARINC-429) takes just a few hours by duplicating an existing agent scaffold.</p>
    </div>
    <div class="grid-box">
      <h4>Q: How does this integrate with our existing CI/CD?</h4>
      <p><strong>A:</strong> Every agent exposes clean REST APIs (<span class="code-inline">POST /api/{ip}/run</span>). You can trigger test runs from Jenkins, GitLab CI, or GitHub Actions and export JUnit XML or PDF reports automatically.</p>
    </div>
    <div class="grid-box">
      <h4>Q: What happens if physical hardware isn't attached?</h4>
      <p><strong>A:</strong> The system automatically operates in high-fidelity simulation mode, replaying realistic hardware responses and timing behavior, allowing firmware engineers to test code before hardware arrives.</p>
    </div>
  </div>

  <div class="footer-note">
    <strong>AI MCU/SoC BSP Validation Platform &bull; VeriLumen Systems &bull; Version 2.4 &bull; End of Client Technical Dossier</strong>
  </div>
</div>

</body>
</html>
"""

with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
    f.write(html_content)
print(f"HTML successfully generated at: {OUTPUT_HTML}")

# Determine browser executable for PDF conversion
edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

browser_exe = edge_path if os.path.exists(edge_path) else chrome_path
if not os.path.exists(browser_exe):
    browser_exe = shutil.which("msedge") or shutil.which("chrome")

cmd = [
    browser_exe,
    "--headless",
    "--disable-gpu",
    "--run-all-compositor-stages-before-draw",
    "--no-pdf-header-footer",
    f"--print-to-pdf={OUTPUT_PDF}",
    OUTPUT_HTML
]

res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode == 0 and os.path.exists(OUTPUT_PDF):
    size_kb = os.path.getsize(OUTPUT_PDF) / 1024
    print(f"SUCCESS! Clean publication PDF created: {OUTPUT_PDF} ({size_kb:.1f} KB)")
else:
    print(f"Browser print exit code: {res.returncode}")
    print("Stderr:", res.stderr)
