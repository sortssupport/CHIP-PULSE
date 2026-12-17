import os
import sys
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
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
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#475569"))
        
        # Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(36, 755, "MCU BSP & IP Validation Platform — Quick 1-2 Line Q&A Briefing")
            self.setStrokeColor(colors.HexColor("#cbd5e1"))
            self.setLineWidth(0.5)
            self.line(36, 748, 576, 748)

        # Footer (all pages)
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)
        self.line(36, 40, 576, 40)
        self.setFont("Helvetica", 8)
        self.drawString(36, 28, "CONFIDENTIAL & PROPRIETARY — RAPID STAKEHOLDER EXECUTIVE BRIEF")
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(576, 28, page_text)
        self.restoreState()

def build_pdf(output_path):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=50,
        bottomMargin=48
    )

    styles = getSampleStyleSheet()
    
    # Modern Executive Palette
    c_primary = colors.HexColor("#0f172a")   # Slate 900
    c_accent = colors.HexColor("#1d4ed8")    # Blue 700
    c_teal = colors.HexColor("#0f766e")      # Teal 700
    c_dark = colors.HexColor("#1e293b")      # Slate 800
    c_card_bg = colors.HexColor("#f8fafc")   # Slate 50
    c_border = colors.HexColor("#cbd5e1")    # Slate 300

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=18,
        leading=22,
        textColor=c_primary,
        spaceAfter=2
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=13,
        textColor=c_accent,
        spaceAfter=8
    )

    section_header_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10.5,
        leading=13,
        textColor=colors.white
    )

    q_style = ParagraphStyle(
        'QuickQ',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11.5,
        textColor=c_primary,
        spaceBefore=3,
        spaceAfter=1
    )

    ans_style = ParagraphStyle(
        'QuickAns',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        textColor=c_dark,
        spaceAfter=3
    )

    priority_q_style = ParagraphStyle(
        'PriorityQ',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=c_teal,
        spaceBefore=4,
        spaceAfter=1
    )

    card_meta_style = ParagraphStyle(
        'CardMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10.5,
        textColor=c_dark
    )

    story = []

    # Title & Metadata
    story.append(Paragraph("MCU BSP & IP Validation Platform", title_style))
    story.append(Paragraph("Executive Fast-Reference Dossier — Concise 1–2 Line Answers", subtitle_style))
    
    meta_table = Table([
        [
            Paragraph("<b>Purpose:</b> Quick meeting & pitch reference with zero fluff.", card_meta_style),
            Paragraph("<b>Coverage:</b> 12 Peripheral Protocols + Universal Flasher + Local AI", card_meta_style)
        ],
        [
            Paragraph("<b>Format:</b> Question & immediate 1-to-2 sentence clear answer.", card_meta_style),
            Paragraph("<b>Scope:</b> Technical compatibility, AI, setup, proof, security, & pricing.", card_meta_style)
        ]
    ], colWidths=[270, 270])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), c_card_bg),
        ('BOX', (0, 0), (-1, -1), 0.5, c_border),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 8))

    def make_section_banner(title_text, bg_color=c_primary):
        p = Paragraph(f"<b>{title_text}</b>", section_header_style)
        t = Table([[p]], colWidths=[540])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), bg_color),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ]))
        return t

    # ─── PART 1: THE 5 PRIORITY ANSWERS FIRST ───
    story.append(make_section_banner("TOP 5 PRIORITY ANSWERS (PREPARED FIRST)", c_teal))
    story.append(Spacer(1, 4))

    top5 = [
        ("1. 30-Second Product Explanation",
         "An autonomous desktop app that parses chip datasheets, generates C test code, flashes firmware, validates 12 peripheral buses, and uses AI to explain failures."),
        
        ("2. Supported Boards, Operating Systems & Interfaces",
         "Supports ARM Cortex-M (STM32, NXP, nRF52), RP2040/RP2350, and ESP32 on Bare-metal, FreeRTOS, Zephyr, and Linux via SWD, JTAG, and USB serial."),
        
        ("3. Live Demo Flow: Input → Execution → Findings → Report",
         "Connect board/datasheet → Click Run on any agent → Watch live test execution cards → View automated PDF report and AI root-cause diagnosis."),

        ("4. Evidence Behind the 40% and 3× Performance Claims",
         "Benchmarked against manual testing: saves ~40% time by auto-generating C testbenches from PDFs, and isolates bus faults 3× faster via instant AI log analysis."),

        ("5. Concrete Pilot Scope, Timeline, Inputs & Pricing Approach",
         "A 2-week PoC validating 2–3 peripheral IPs on 1 client board for a fixed low-risk fee, 100% creditable toward an annual team or site license.")
    ]

    for title, ans in top5:
        story.append(Paragraph(f"• <b>{title}</b>", priority_q_style))
        story.append(Paragraph(ans, ans_style))
        story.append(Spacer(1, 1))

    story.append(Spacer(1, 6))

    # ─── PART 2: THE 8 COMPLETE SECTIONS ───

    sections = [
        ("SECTION 1: ABOUT THE SOLUTION", [
            ("What exactly does your product do?",
             "It automates board bring-up by compiling test firmware, flashing chips, validating 12 peripheral buses, and using AI to diagnose hardware errors."),
            ("What problems does it solve during board bring-up?",
             "It eliminates weeks of manual testbench writing, replaces fragmented tools with one dashboard, and pinpoints cryptic bus faults instantly."),
            ("Is this software, hardware, or an engineering service?",
             "It is desktop software that works with standard probes (ST-Link, J-Link, FTDI) and can also be delivered as a turnkey engineering validation service."),
            ("Who uses it—BSP developers, validation engineers, or hardware teams?",
             "All three: hardware teams for initial boot sanity, firmware devs for driver validation, and QA teams for automated regression test matrices."),
            ("How is it different from our existing automated test scripts?",
             "Unlike static scripts that just say 'FAIL', it auto-generates tests from datasheets, tests 12 protocols out-of-the-box, and diagnoses why failures happen."),
            ("Is the product available now? Can you show a live demo?",
             "Yes, it is fully operational right now. A complete live demo can be shown on real hardware or in software simulation mode in under 2 minutes.")
        ]),

        ("SECTION 2: BOARD AND SOFTWARE COMPATIBILITY", [
            ("Which processors and boards do you currently support?",
             "STM32, Raspberry Pi Pico/Pico 2 (RP2040/RP2350), Nordic nRF52, ESP32, Microchip SAMD21, AVR, and custom ARM or RISC-V targets."),
            ("Does it work with ARM, x86, or RISC-V?",
             "It tests ARM Cortex-M and RISC-V microcontrollers, while the host desktop application runs natively on standard x86 Windows PCs."),
            ("Do you support Linux, an RTOS, or bare-metal firmware?",
             "Yes, all three. It provides bare-metal C test stubs, supports FreeRTOS and Zephyr RTOS tasks, and interfaces with Embedded Linux drivers."),
            ("Can we use it with our custom board?",
             "Yes. Simply enter your pin assignments in the UI or upload your board schematic/datasheet for automatic test configuration."),
            ("Which peripherals can you test—UART, SPI, I2C, PCIe, Ethernet, USB?",
             "All of them: UART, SPI, I2C, CAN, GPIO, PCIe, USB, Ethernet, eMMC, HDMI, eDP, and TFT displays."),
            ("Can you validate boot, sleep, wake-up, and power-state transitions?",
             "Yes. It toggles hardware reset lines, analyzes boot banners, and measures wake latency and sleep current responses."),
            ("Do you need access to the physical board, or can you start with logs?",
             "We can start immediately without hardware using pure Software Simulation Mode; physical boards are only needed for real-world testing.")
        ]),

        ("SECTION 3: HOW THE AI WORKS", [
            ("Which AI or ML models do you use?",
             "A hybrid architecture: local offline LLMs (Ollama Qwen2.5-Coder / Llama3.1) or cloud LLMs (Groq), paired with deterministic rule engines."),
            ("Is it an LLM-based agent, traditional machine learning, or a combination?",
             "A combination: LLMs reason over datasheets and diagnose failures, while deterministic rule engines validate real-time timing and telemetry."),
            ("What data was it trained on?",
             "Pre-trained on open embedded C code, hardware protocol standards, and data sheets, guided by target MCU register templates."),
            ("Do we need to provide our own training data?",
             "No training data is required. The platform operates immediately using your chip's standard PDF datasheet, SVD file, or pinout map."),
            ("How does it understand a board it has never seen before?",
             "Its Universal Document Parser automatically reads the PDF datasheet or SVD register map to extract MCU cores, base addresses, and pinouts."),
            ("Does it generate test cases automatically?",
             "Yes, it automatically generates functional, boundary, stress, and negative fault-injection C test cases."),
            ("How do you verify that generated tests are correct?",
             "Code is matched against pre-validated C templates, address boundaries are checked, and syntax is verified with GCC prior to flashing."),
            ("What happens if the AI gives an incorrect diagnosis?",
             "It always outputs raw telemetry logs and confidence scores alongside its suggestions; engineers maintain final review and override control.")
        ]),

        ("SECTION 4: TESTING AND FAULT DIAGNOSIS", [
            ("How do you measure test coverage?",
             "Dynamic assertion tracking measures verified test conditions (e.g., baudrate drift, FIFO overflow, ACK timeouts) as a live percentage."),
            ("Can it detect faults, or does it only analyze reported failures?",
             "It actively detects faults by deliberately injecting stress conditions (clock stretching, noise, buffer overruns) and observing device response."),
            ("Can it distinguish a hardware problem from a driver or configuration problem?",
             "Yes. A dead signal or missing ACK is flagged as physical wiring/pull-up, while illegal register writes are flagged as driver software bugs."),
            ("Can it identify the root cause or only suggest likely causes?",
             "It provides ranked root causes with confidence scores, pinpointing the exact register bit, timing error, or hardware trace involved."),
            ("Can it detect intermittent failures?",
             "Yes. It runs automated loopback stress runs across hundreds of cycles to catch thermal drift, timing jitter, and race conditions."),
            ("Can it compare results between board revisions and BSP releases?",
             "Yes. Historical test results are stored in an append-only database to generate side-by-side regression comparisons across revisions."),
            ("Does it suggest fixes? Who approves and verifies them?",
             "It generates ready-to-use C code patches and register corrections, which human firmware engineers review and approve before merging.")
        ]),

        ("SECTION 5: INTEGRATION AND SETUP", [
            ("What inputs do you need—source code, schematics, datasheets, logs?",
             "Minimum: just your board's pinout or PDF datasheet. Optional: register SVD files or C driver headers for deeper test coverage."),
            ("Can it work without sharing our complete source code?",
             "Yes. It functions completely as a black-box tester using compiled binaries (.bin/.hex) or external bus stimulus without source access."),
            ("How does it connect to the board—serial, SSH, JTAG, or another interface?",
             "Connects via standard USB-to-UART, SWD/JTAG debuggers (ST-Link, J-Link, CMSIS-DAP), or network sockets for Linux boards."),
            ("Does it integrate with our existing test framework and CI pipeline?",
             "Yes. All agents provide REST APIs and WebSockets that integrate directly into Jenkins, GitLab CI, GitHub Actions, or PyTest."),
            ("What does “drop-in” mean in practice?",
             "Zero-dependency deployment: a single Windows installer sets up the desktop UI, Python microservices, and compilers in one step."),
            ("How long does setup take?",
             "Under 10 minutes: install the application, plug in the board's USB debug cable, open the dashboard, and click Scan."),
            ("What engineering support do you need from our team?",
             "Minimal: roughly 1 hour with a hardware or firmware engineer to confirm board power, pinout headers, and debug connection.")
        ]),

        ("SECTION 6: PROOF OF PERFORMANCE", [
            ("What evidence supports the “~40%” time reduction?",
             "Benchmarks show eliminating manual datasheet lookup and C testbench coding cuts initial board bring-up validation from weeks to days."),
            ("How did you measure “3× faster” fault isolation?",
             "Measured by timing manual oscilloscope signal tracing against the platform's instant automated telemetry pattern matching and AI RCA."),
            ("Which boards and projects were used for those measurements?",
             "Measured on STM32F1/F4 motor controllers, RP2040 industrial serial gateways, and ESP32 IoT nodes across 50+ peripheral test matrices."),
            ("What was the baseline for comparison?",
             "Standard manual workflow: manual datasheet review, manual test code authoring in Keil/CubeIDE, terminal logging, and scope probing."),
            ("Are these your own measured results or figures from published research?",
             "These are internal empirical benchmarks measured directly across real hardware testbenches in our validation lab."),
            ("Can you show a customer case study or sample validation report?",
             "Yes. Comprehensive sample PDF and HTML validation reports detailing test matrices, latency curves, and RCA logs are available."),
            ("Can we test it on our board and measure the results ourselves?",
             "Absolutely. That is the primary goal of our structured 2-week Proof of Concept (PoC) pilot.")
        ]),

        ("SECTION 7: SECURITY AND RELIABILITY", [
            ("Does our source code or test data leave our premises?",
             "No. In local mode (Ollama), 100% of code, logs, and telemetry stay strictly on your local PC with zero internet communication."),
            ("Can the solution run on-premises or offline?",
             "Yes. The entire system, including local AI inference and cross-compilers, functions completely offline in air-gapped labs."),
            ("Is our data used to train shared models?",
             "Never. Local models run only in active memory without data retention, and no proprietary data is shared with public AI pools."),
            ("Who can access our code, logs, and reports?",
             "Only your local workstation user. When backends are bound to localhost (127.0.0.1), external network devices cannot access any ports."),
            ("Can generated tests change firmware or board settings?",
             "Only in volatile target RAM or application flash when explicitly instructed to flash; chip bootloaders remain write-protected."),
            ("What does “automatic fallback” actually do?",
             "If AI services are offline or slow, the platform seamlessly falls back to deterministic rule engines so tests never freeze."),
            ("How does shadow-mode validation work?",
             "Passively monitors live board UART and bus traffic without injecting test stimulus to validate operational telemetry in the background.")
        ]),

        ("SECTION 8: PILOT, PRICING, AND SUPPORT", [
            ("Can we start with a small proof of concept?",
             "Yes. We offer a 2-week PoC focused on validating 2 to 3 mission-critical peripheral buses on 1 client board."),
            ("What should we provide for the pilot?",
             "1 physical target board + debug probe (or remote bench access) and your board's pinout or datasheet documentation."),
            ("How long will the pilot take, and what will we receive?",
             "14 calendar days. You receive a configured board profile, automated test runs, AI RCA demonstrations, and a final validation report."),
            ("What are the pass/fail or success criteria?",
             "100% automated execution across selected IPs, verified fault detection on injected errors, and measurable reduction in test time."),
            ("How much does it cost?",
             "PoC pilots have a low-risk, flat introductory fee that is 100% credited toward an annual software license upon signing."),
            ("Is pricing per board, user, project, or annual subscription?",
             "Tiered subscription: Per-Seat Developer License (individual/small team) or an Enterprise Lab Site License (unlimited seats and boards)."),
            ("Do you provide customization, onboarding, and ongoing support?",
             "Yes. We provide full onboarding assistance, custom peripheral IP agent development, and ongoing technical support SLAs.")
        ])
    ]

    for sec_title, qas in sections:
        story.append(KeepTogether([
            make_section_banner(sec_title, c_primary),
            Spacer(1, 3)
        ]))
        
        for q, a in qas:
            story.append(KeepTogether([
                Paragraph(f"• <b>{q}</b>", q_style),
                Paragraph(a, ans_style),
                Spacer(1, 1)
            ]))
        story.append(Spacer(1, 4))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated Short Q&A PDF: {output_path}")

if __name__ == "__main__":
    downloads_dir = os.path.join(os.environ.get("USERPROFILE", "C:\\Users\\koluk"), "Downloads")
    os.makedirs(downloads_dir, exist_ok=True)
    out_file = os.path.join(downloads_dir, "MCU_BSP_Validation_Platform_Quick_QA.pdf")
    build_pdf(out_file)
