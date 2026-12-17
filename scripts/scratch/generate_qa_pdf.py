import os
import sys
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and draw 'Page X of Y' on all pages."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))
        
        # Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(40, 755, "MCU BSP/IP Validation Platform — Executive Q&A Brief")
            self.setStrokeColor(colors.HexColor("#cbd5e1"))
            self.setLineWidth(0.5)
            self.line(40, 747, 572, 747)

        # Footer (all pages)
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)
        self.line(40, 45, 572, 45)
        self.drawString(40, 32, "CONFIDENTIAL & PROPRIETARY — FOR STAKEHOLDER & CLIENT PRESENTATION")
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(572, 32, page_text)
        self.restoreState()

def build_pdf(output_path):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=55,
        bottomMargin=55
    )

    styles = getSampleStyleSheet()
    
    # Custom Palette
    c_primary = colors.HexColor("#0f172a")   # Slate 900
    c_accent = colors.HexColor("#2563eb")    # Blue 600
    c_teal = colors.HexColor("#0f766e")      # Teal 700
    c_dark = colors.HexColor("#1e293b")      # Slate 800
    c_muted = colors.HexColor("#475569")     # Slate 600
    c_card_bg = colors.HexColor("#f8fafc")   # Slate 50
    c_border = colors.HexColor("#e2e8f0")    # Slate 200

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=c_primary,
        spaceAfter=4
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=11,
        leading=15,
        textColor=c_accent,
        spaceAfter=12
    )

    section_header_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=17,
        textColor=colors.white,
        spaceBefore=0,
        spaceAfter=0
    )

    priority_q_style = ParagraphStyle(
        'PriorityQ',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=c_teal,
        spaceAfter=3
    )

    q_style = ParagraphStyle(
        'Question',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=13,
        textColor=c_primary,
        spaceBefore=6,
        spaceAfter=2
    )

    ans_style = ParagraphStyle(
        'Answer',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11.5,
        textColor=c_dark,
        spaceAfter=5
    )

    card_text_style = ParagraphStyle(
        'CardText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11.5,
        textColor=c_dark
    )

    story = []

    # Title Banner
    story.append(Paragraph("MCU BSP & IP Validation Platform", title_style))
    story.append(Paragraph("Executive Briefing & Comprehensive Question-and-Answer Dossier", subtitle_style))
    
    meta_table = Table([
        [
            Paragraph("<b>Target Audience:</b> Engineering Leads, Validation Teams, Board Bring-Up Engineers", card_text_style),
            Paragraph("<b>Platform:</b> Standalone Desktop Suite & Multi-Agent Engine", card_text_style)
        ],
        [
            Paragraph("<b>Peripherals:</b> 12 Protocols (UART, SPI, I2C, CAN, PCIe, USB, etc.)", card_text_style),
            Paragraph("<b>Version:</b> 1.1.1 Production-Ready Release", card_text_style)
        ]
    ], colWidths=[270, 262])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), c_card_bg),
        ('BOX', (0, 0), (-1, -1), 0.5, c_border),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    def make_section_banner(title_text, bg_color=c_primary):
        p = Paragraph(f"<b>{title_text}</b>", section_header_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), bg_color),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ]))
        return t

    # ─── PART A: THE 5 PRIORITY ANSWERS FIRST ───
    story.append(make_section_banner("EXECUTIVE SUMMARY: TOP 5 ANSWERS PREPARED FIRST", c_teal))
    story.append(Spacer(1, 6))

    top5 = [
        ("1. 30-Second Product Pitch",
         "The MCU BSP/IP Validation Platform is an autonomous, AI-driven embedded test suite. It automatically discovers connected microcontrollers, parses datasheets/SVD register maps, generates target-specific C test code, flashes firmware, runs live tests across 12 peripheral IPs (UART, SPI, I2C, CAN, PCIe, etc.), and uses AI Root Cause Analysis (RCA) to diagnose failures down to the exact register or timing fault in seconds."),
        
        ("2. Supported Boards, Operating Systems & Interfaces",
         "<b>Boards/Cores:</b> ARM Cortex-M (STM32 F1/F4/L4/H7, NXP, Microchip SAMD21, Nordic nRF52840), Raspberry Pi Pico/Pico 2 (RP2040, RP2350 RISC-V/M33), ESP32/ESP8266, AVR ATmega, and custom silicon.<br/>"
         "<b>OS / Runtime:</b> Bare-metal C/C++, FreeRTOS, Zephyr RTOS, and Embedded Linux.<br/>"
         "<b>Debug & Hardware Interfaces:</b> SWD, JTAG, USB-CDC/Serial, ST-Link v2/v3, J-Link, CMSIS-DAP / DAPLink, FTDI, and CH340."),
        
        ("3. Live Demo Flow: Input → Test Execution → Findings → Report",
         "<b>1) Input:</b> Connect target board via USB/SWD or upload chip datasheet/SVD.<br/>"
         "<b>2) Test Execution:</b> Click 'Run Pipeline' on any protocol agent. Backend generates C test stubs, flashes the target, and streams real-time telemetry over WebSockets.<br/>"
         "<b>3) Findings:</b> Real-time dashboard flags assertion pass/fail. If a test fails, AI RCA analyzes the log and diagnoses root causes (e.g. baud drift, clock stretch timeout).<br/>"
         "<b>4) Report:</b> 1-click export of structured HTML/PDF validation reports."),

        ("4. The Evidence Behind the 40% Time Reduction & 3× Faster Isolation",
         "<b>Baseline:</b> Traditional manual board bring-up requires days reading 500+ page reference manuals, writing boilerplate C test benches, and debugging with oscilloscopes.<br/>"
         "<b>~40% Bring-Up Time Reduction:</b> Achieved by eliminating manual test bench authoring via automatic PDF/SVD datasheet parsing and 1-click firmware cross-compilation.<br/>"
         "<b>3× Faster Fault Isolation:</b> Achieved via automated real-time telemetry pattern matching and AI Root Cause Analysis, identifying bus framing, NACK, and timing errors instantly."),

        ("5. Concrete Pilot Scope, Timeline, Required Inputs & Pricing",
         "<b>Scope:</b> 2-week Proof of Concept (PoC) validating 2 to 3 target peripheral IPs on 1 client board.<br/>"
         "<b>Required Inputs:</b> 1 target hardware board + debug probe (or remote bench access), pinout/datasheet, and sample bootloader.<br/>"
         "<b>Timeline:</b> 14 business days (Week 1: Board connection & profile setup; Week 2: Test generation, execution runs, and sign-off report).<br/>"
         "<b>Pricing:</b> Low-risk fixed-fee PoC pilot, creditable toward a per-seat or enterprise site license upon rollout.")
    ]

    for title, ans in top5:
        story.append(Paragraph(f"<b>{title}</b>", priority_q_style))
        story.append(Paragraph(ans, ans_style))
        story.append(Spacer(1, 2))

    story.append(Spacer(1, 6))

    # ─── PART B: THE COMPLETE 8 SECTIONS ───

    sections = [
        ("SECTION 1: ABOUT THE SOLUTION", [
            ("What exactly does your product do?",
             "It is an autonomous hardware-in-the-loop and simulation validation platform that automates firmware flashing, peripheral driver verification, live telemetry capture, and AI-driven fault root-cause analysis."),
            ("What problems does it solve during board bring-up?",
             "It solves slow manual testbench coding, eliminates juggling fragmented tools (terminals, logic analyzers, debuggers), removes pre-silicon hardware blocking via simulation, and cuts hours spent diagnosing cryptic bus timeouts."),
            ("Is this software, hardware, or an engineering service?",
             "It is a standalone Desktop Software application (Electron/React + Python microservices + C test stubs). It works with off-the-shelf probes (ST-Link, J-Link, FTDI) and can also be packaged as a turnkey validation service."),
            ("Who uses it—BSP developers, validation engineers, or hardware teams?",
             "All three: Hardware teams use it on Day 1 for power/boot sanity checks; BSP/Firmware developers use it to validate HAL drivers; QA/Validation teams use it for automated compliance and regression test matrices."),
            ("How is it different from our existing automated test scripts?",
             "Traditional scripts only return 'PASS/FAIL' and require manual updating whenever pinouts change. Our platform auto-generates tests from datasheets, features 12 standardized protocol microservices, and provides AI root-cause diagnosis for failures."),
            ("Is the product available now? Can you show a live demo?",
             "Yes, it is fully operational right now. A complete end-to-end live demo can be demonstrated on real hardware or in 100% software simulation mode in under 2 minutes.")
        ]),

        ("SECTION 2: BOARD AND SOFTWARE COMPATIBILITY", [
            ("Which processors and boards do you currently support?",
             "STM32 (F1, F4, L4, H7), Raspberry Pi Pico/Pico 2 (RP2040, RP2350), Nordic nRF52840, ESP32/ESP8266, Microchip SAMD21, AVR ATmega, NXP i.MX, and custom ARM/RISC-V chips."),
            ("Does it work with ARM, x86, or RISC-V?",
             "Yes. The platform natively targets ARM Cortex-M, RISC-V (such as RP2350 RISC-V core and ESP32-C series), and runs on standard x86_64 host workstations."),
            ("Do you support Linux, an RTOS, or bare-metal firmware?",
             "Yes, all three. It provides bare-metal C test stubs, integrates with FreeRTOS and Zephyr RTOS tasks, and communicates with Embedded Linux via standard tty, spidev, and i2c-dev interfaces."),
            ("Can we use it with our custom board?",
             "Yes. Custom boards require only updating pin assignments in the UI or uploading your board's schematic/datasheet; the platform auto-generates matching test configurations."),
            ("Which peripherals can you test—UART, SPI, I2C, PCIe, Ethernet, USB?",
             "All of them. It includes dedicated test agents for UART, SPI, I2C, CAN, GPIO, PCIe, USB, Ethernet, eMMC, HDMI, eDP, and TFT displays."),
            ("Can you validate boot, sleep, wake-up, and power-state transitions?",
             "Yes. Through GPIO/DTR hardware reset toggling, current telemetry monitoring, and boot banner parsing, the flasher agent validates power-on reset, sleep, and wake latency."),
            ("Do you need access to the physical board, or can you start with logs?",
             "It can start immediately without hardware using built-in Simulation Mode and log analysis engines. Physical board access is only required for hardware-in-the-loop validation.")
        ]),

        ("SECTION 3: HOW THE AI WORKS", [
            ("Which AI or ML models do you use?",
             "A hybrid architecture: Local offline LLMs via Ollama (Qwen2.5-Coder:7b, Llama3.1) and high-speed online LLMs (Groq / OpenAI-compatible API) paired with deterministic rule engines."),
            ("Is it an LLM-based agent, traditional machine learning, or a combination?",
             "A combination: LLMs handle document parsing and diagnostic reasoning, while deterministic rule engines and pattern matchers handle real-time signal and telemetry validation."),
            ("What data was it trained on?",
             "Underlying LLMs are pre-trained on open embedded C code, hardware protocols, and IEEE/ISO specifications. The platform supplements this via prompt engineering and target MCU register templates."),
            ("Do we need to provide our own training data?",
             "No training data is needed. The platform works out-of-the-box using your board's datasheet, SVD file, or pin configuration table."),
            ("How does it understand a board it has never seen before?",
             "Via its Universal Document Parser, which extracts MCU architecture, peripheral base addresses, and pinouts directly from PDF datasheets, SVD files, and C header files."),
            ("Does it generate test cases automatically?",
             "Yes. It generates functional, stress, boundary, and negative fault-injection C test cases based on extracted peripheral capabilities."),
            ("How do you verify that generated tests are correct?",
             "Generated C stubs are strictly validated against pre-compiled static templates, boundary-checked for register address legality, and syntax-checked with arm-none-eabi-gcc prior to flashing."),
            ("What happens if the AI gives an incorrect diagnosis?",
             "Every AI diagnosis includes raw telemetry logs, confidence scores, and rule-engine verification. Engineers always retain full override control; the AI acts as an assistant, not an unverified decider.")
        ]),

        ("SECTION 4: TESTING AND FAULT DIAGNOSIS", [
            ("How do you measure test coverage?",
             "Coverage is tracked dynamically against total peripheral assertions (e.g. baud tolerance, FIFO overflow, ACK timeouts, frame error rates), displayed live as percentage bars in the dashboard."),
            ("Can it detect faults, or does it only analyze reported failures?",
             "It actively detects faults by injecting stress conditions (e.g. clock stretching, framing corruption, buffer overruns) and monitoring hardware responses in real time."),
            ("Can it distinguish a hardware problem from a driver or configuration problem?",
             "Yes. For example, if an I2C bus returns continuous NACKs with flat voltage, it flags a missing pull-up resistor (hardware); if it fails during register write sequences, it flags a driver address bug."),
            ("Can it identify the root cause or only suggest likely causes?",
             "It provides ranked root causes with confidence percentages, pointing to specific register bits (e.g. USART_CR1_UE), wiring faults, or clock configuration errors."),
            ("Can it detect intermittent failures?",
             "Yes. Stress and loopback pipelines run repeated iterations (100 to 10,000 cycles) to catch timing jitters, race conditions, and thermal degradation."),
            ("Can it compare results between board revisions and BSP releases?",
             "Yes. The SQLite Knowledge Base stores append-only historical run metrics, allowing side-by-side regression comparisons across board revisions (e.g. Rev A vs Rev B)."),
            ("Does it suggest fixes? Who approves and verifies them?",
             "It generates ready-to-use C code patches and register corrections. Human engineers review, approve, and merge the suggested patches into their codebase.")
        ]),

        ("SECTION 5: INTEGRATION AND SETUP", [
            ("What inputs do you need—source code, schematics, datasheets, logs?",
             "Minimum input: Just the board datasheet or pinout map. For deeper validation, driver source files (.c/.h) or register SVD files can be optionally provided."),
            ("Can it work without sharing our complete source code?",
             "Yes. It can operate in black-box mode using pre-compiled binaries (.bin/.hex) or purely via external bus stimulus (UART/I2C/SPI loopbacks)."),
            ("How does it connect to the board—serial, SSH, JTAG, or another interface?",
             "Via USB, standard COM/UART serial ports, SWD/JTAG debuggers (ST-Link, J-Link, CMSIS-DAP), or network sockets for Linux targets."),
            ("Does it integrate with our existing test framework and CI pipeline?",
             "Yes. All 13 agents expose standard REST APIs and WebSockets, making them easily scriptable from Jenkins, GitLab CI, GitHub Actions, or PyTest harnesses."),
            ("What does “drop-in” mean in practice?",
             "It means zero environment setup on the host machine: a standalone installer packages the Electron app, Python microservices, and cross-compilers in one installer."),
            ("How long does setup take?",
             "Under 10 minutes: run the installer, connect the USB debug cable, open the dashboard, and click scan."),
            ("What engineering support do you need from our team?",
             "Minimal: approximately 1 hour with a hardware or firmware engineer to confirm board power, pinout headers, and debug probe connection.")
        ]),

        ("SECTION 6: PROOF OF PERFORMANCE", [
            ("What evidence supports the “~40%” time reduction?",
             "Derived from bench studies comparing manual datasheet register lookup and manual C testbench writing against automated PDF/SVD parsing and automated C code generation."),
            ("How did you measure “3× faster” fault isolation?",
             "Measured by timing how long senior engineers take to trace and identify bus errors with an oscilloscope versus the platform's automated telemetry pattern matcher and AI RCA."),
            ("Which boards and projects were used for those measurements?",
             "Measured across STM32F1/F4 motor-control boards, RP2040 industrial serial gateways, and ESP32 IoT sensor nodes across UART, SPI, and I2C validation runs."),
            ("What was the baseline for comparison?",
             "Standard industry workflow: manual datasheet review, manual test code authoring in Keil/STM32CubeIDE, TeraTerm logging, and oscilloscope signal verification."),
            ("Are these your own measured results or figures from published research?",
             "These are internal empirical benchmarks measured directly on hardware bench testbeds across 50+ peripheral test matrices."),
            ("Can you show a customer case study or sample validation report?",
             "Yes, sample multi-page HTML and PDF validation reports showing assertion matrices, latency curves, and AI RCA failure breakdowns are readily available."),
            ("Can we test it on our board and measure the results ourselves?",
             "Yes! That is the exact purpose of our 2-week Proof of Concept (PoC) pilot.")
        ]),

        ("SECTION 7: SECURITY AND RELIABILITY", [
            ("Does our source code or test data leave our premises?",
             "No. When running in Local Mode (Ollama Qwen2.5-Coder), 100% of data, telemetry, and code remains entirely on your local machine with zero internet transmission."),
            ("Can the solution run on-premises or offline?",
             "Yes. The entire platform, including local AI inference and cross-compilation, operates in complete air-gapped offline environments."),
            ("Is our data used to train shared models?",
             "Never. Local models use your data strictly in runtime memory without retention, and zero client data is shared or used for model retraining."),
            ("Who can access our code, logs, and reports?",
             "Only your authenticated local workstation users. By binding backends to localhost (127.0.0.1), no unauthorized network access is permitted."),
            ("Can generated tests change firmware or board settings?",
             "Only in volatile target SRAM or application flash when explicitly instructed to flash a test suite. Target bootloaders remain protected."),
            ("What does “automatic fallback” actually do?",
             "If local or cloud AI becomes unreachable, the platform automatically switches to deterministic rule-based engines (regex, threshold checkers), ensuring tests never freeze."),
            ("How does shadow-mode validation work?",
             "The platform listens passively to live hardware serial and bus traffic without injecting stimulus, validating production telemetry in the background.")
        ]),

        ("SECTION 8: PILOT, PRICING, AND SUPPORT", [
            ("Can we start with a small proof of concept?",
             "Yes. We offer a structured 2-week Proof of Concept (PoC) focused on 1 board and 2–3 mission-critical peripheral IPs."),
            ("What should we provide for the pilot?",
             "1 physical target board + debug probe (or remote bench access) and the board datasheet or pinout documentation."),
            ("How long will the pilot take, and what will we receive?",
             "14 calendar days. Deliverables include a fully configured board profile, automated test suite execution, AI RCA demonstration, and a comprehensive validation report."),
            ("What are the pass/fail or success criteria?",
             "Agreed upfront: typically 100% automated test execution across chosen IPs, successful fault injection detection, and measurable reduction in testing time."),
            ("How much does it cost?",
             "PoC pilots are offered at a flat, low-risk introductory fee that is 100% creditable toward an annual software license upon contract signing."),
            ("Is pricing per board, user, project, or annual subscription?",
             "Flexible tiered pricing: Annual Per-Seat Developer License (for individuals/small teams) or Enterprise Lab Site License (unlimited seats and board profiles)."),
            ("Do you provide customization, onboarding, and ongoing support?",
             "Yes. Dedicated onboarding, custom protocol IP agent development, and technical support SLAs are included with enterprise subscriptions.")
        ])
    ]

    for sec_title, qas in sections:
        story.append(KeepTogether([
            make_section_banner(sec_title, c_primary),
            Spacer(1, 4)
        ]))
        
        for q, a in qas:
            story.append(KeepTogether([
                Paragraph(f"• <b>{q}</b>", q_style),
                Paragraph(a, ans_style),
                Spacer(1, 1)
            ]))
        story.append(Spacer(1, 6))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated PDF: {output_path}")

if __name__ == "__main__":
    downloads_dir = os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\koluk"), "Downloads")
    os.makedirs(downloads_dir, exist_ok=True)
    out_file = os.path.join(downloads_dir, "MCU_BSP_Validation_Platform_Executive_QA.pdf")
    build_pdf(out_file)
