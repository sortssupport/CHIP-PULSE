"""Generate a clean, professional PDF User Guide & Advantages document in Downloads."""
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    HRFlowable,
)

OUT_PATH = os.path.join(os.path.expanduser("~"), "Downloads", "MCU_BSP_Validation_Platform_User_Guide.pdf")

NAVY = colors.HexColor("#0f172a")
BLUE = colors.HexColor("#1d4ed8")
LIGHT_BLUE = colors.HexColor("#eff6ff")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
BORDER = colors.HexColor("#cbd5e1")
GREEN_BG = colors.HexColor("#f0fdf4")
GREEN_TEXT = colors.HexColor("#166534")
AMBER_BG = colors.HexColor("#fffbeb")
ZEBRA = colors.HexColor("#f8fafc")


def build_pdf(path: str) -> None:
    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="MCU BSP/IP Validation Platform & Embedded Studio IDE - User Guide",
        author="MCU BSP/IP Validation Platform",
    )

    base = getSampleStyleSheet()
    styles = {
        "hero_title": ParagraphStyle(
            "HeroTitle", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=20, leading=24, textColor=colors.white, spaceAfter=4, alignment=0
        ),
        "hero_sub": ParagraphStyle(
            "HeroSub", parent=base["Normal"], fontName="Helvetica",
            fontSize=10, leading=14, textColor=colors.HexColor("#dbeafe"), spaceAfter=0
        ),
        "h1": ParagraphStyle(
            "H1", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=13.5, leading=18, textColor=NAVY, spaceBefore=10, spaceAfter=5
        ),
        "h2": ParagraphStyle(
            "H2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=10.5, leading=14, textColor=BLUE, spaceBefore=7, spaceAfter=3
        ),
        "body": ParagraphStyle(
            "Body", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.2, leading=13.2, textColor=SLATE, spaceAfter=4
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.0, leading=12.8, textColor=SLATE, leftIndent=12, bulletIndent=3, spaceAfter=2.5
        ),
        "code": ParagraphStyle(
            "Code", parent=base["Code"], fontName="Courier",
            fontSize=8.3, leading=11.5, textColor=NAVY, backColor=ZEBRA,
            borderColor=BORDER, borderWidth=0.5, borderPadding=5, spaceBefore=2, spaceAfter=5
        ),
        "cell": ParagraphStyle(
            "Cell", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.2, leading=11.0, textColor=SLATE
        ),
        "cell_bold": ParagraphStyle(
            "CellBold", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.2, leading=11.0, textColor=NAVY
        ),
        "cell_hdr": ParagraphStyle(
            "CellHdr", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.4, leading=11.0, textColor=colors.white
        ),
        "callout": ParagraphStyle(
            "Callout", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.8, leading=12.5, textColor=GREEN_TEXT
        ),
    }

    story = []
    cw = A4[0] - 32 * mm  # content width (~178mm)

    # ── Cover Header Card ──
    hero_tbl = Table(
        [[
            Paragraph("MCU BSP/IP Validation Platform &amp; Embedded Studio IDE", styles["hero_title"]),
        ], [
            Paragraph(
                "Step-by-Step Operational Guide, Multi-Agent Architecture &amp; Key Engineering Advantages  |  C / C++14 / Python / ARM Cortex-M",
                styles["hero_sub"],
            ),
        ]],
        colWidths=[cw],
    )
    hero_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (0, 0), 14),
        ("BOTTOMPADDING", (0, 1), (0, 1), 14),
        ("BOTTOMPADDING", (0, 0), (0, 0), 3),
        ("TOPPADDING", (0, 1), (0, 1), 0),
    ]))
    story.append(hero_tbl)
    story.append(Spacer(1, 8))

    story.append(Paragraph(
        "This platform unifies microcontroller peripheral validation, hardware probing (CMSIS-DAP / ST-Link / J-Link / Serial), "
        "cross-compilation (ARM GCC / G++ &amp; Python AST), static hardware safety pre-flight checks, SWD fault decoding, "
        "live register/waveform inspection, and hybrid AI debugging (Cloud Groq + Local Ollama <b>qwen3.5:4b</b>) inside one browser dashboard.",
        styles["body"],
    ))

    # Architecture Snapshot Table
    arch_rows = [
        [
            Paragraph("Layer / Service", styles["cell_hdr"]),
            Paragraph("Location / Ports", styles["cell_hdr"]),
            Paragraph("Core Responsibility", styles["cell_hdr"]),
        ],
        [
            Paragraph("React Validation UI &amp; Embedded IDE", styles["cell_bold"]),
            Paragraph("http://localhost:5173", styles["cell"]),
            Paragraph("Overview metrics, agent popups, physical loopback workbench, code editor, build console, AI resolver/optimizer, SWD debugger.", styles["cell"]),
        ],
        [
            Paragraph("Flasher, Board Detector &amp; IDE Engine", styles["cell_bold"]),
            Paragraph("Port 8012 (flasher-ai-agent)", styles["cell"]),
            Paragraph("USB/SWD JEP106 hardware discovery, CMSIS-Pack/SVD ingestion, GCC/G++/Python compilation, flashing, pre-flight audit, AI repair &amp; optimize.", styles["cell"]),
        ],
        [
            Paragraph("15 Peripheral IP Agents", styles["cell_bold"]),
            Paragraph("Ports 8000-8011, 8013-8015", styles["cell"]),
            Paragraph("Dedicated validation engines for UART, SPI, I2C, CAN, GPIO, Ethernet, USB, PCIe, eMMC, HDMI, eDP, TFT, ADC, DAC, and PWM.", styles["cell"]),
        ],
        [
            Paragraph("Hybrid AI Engines", styles["cell_bold"]),
            Paragraph("Groq Cloud / Local Ollama (11434)", styles["cell"]),
            Paragraph("Auto-switching between Groq cloud inference and offline Ollama qwen3.5:4b for test case generation, RCA chat, bug repair, and optimization.", styles["cell"]),
        ],
    ]
    t_arch = Table(arch_rows, colWidths=[45 * mm, 42 * mm, cw - 87 * mm], repeatRows=1)
    t_arch.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_arch)

    # ── Part 1: Startup & Setup ──
    story.append(Paragraph("Part 1: Starting the Platform Step-by-Step", styles["h1"]))
    story.append(HRFlowable(width=cw, thickness=0.8, color=BORDER, spaceAfter=5))

    story.append(Paragraph("Step 1 — Verify Prerequisites", styles["h2"]))
    for b in [
        "Python 3.10+ with backend dependencies installed, plus <b>arm-none-eabi-gcc</b> &amp; <b>arm-none-eabi-g++</b> for ARM Cortex-M firmware builds.",
        "Node.js / npm for the Vite React frontend dashboard.",
        "Optional offline AI: local <b>Ollama</b> running with the <b>qwen3.5:4b</b> model (<font name='Courier'>ollama run qwen3.5:4b</font>).",
        "Hardware flashing/debug probes (ST-Link, J-Link, CMSIS-DAP, or USB-UART bridge) attached via USB for real silicon execution.",
    ]:
        story.append(Paragraph(f"• {b}", styles["bullet"]))

    story.append(Paragraph("Step 2 — Launch All 16 Backend Microservice Agents", styles["h2"]))
    story.append(Paragraph("Run the master launcher from the workspace root to bring up ports 8000–8015 concurrently:", styles["body"]))
    story.append(Paragraph("python backend/start_all_agents.py --mode real", styles["code"]))

    story.append(Paragraph("Step 3 — Launch the Frontend Web Dashboard", styles["h2"]))
    story.append(Paragraph("Start the Vite development server and open the URL in Chrome/Edge:", styles["body"]))
    story.append(Paragraph("npm --prefix frontend run dev    ->    Open http://localhost:5173", styles["code"]))

    story.append(Paragraph("Step 4 — Select AI Engine Mode in Header", styles["h2"]))
    story.append(Paragraph(
        "Use the top-right <b>AI Engine Selector</b> to choose between <b>Auto</b> (prefers fast Groq cloud, falls back to local Ollama "
        "<b>qwen3.5:4b</b>), <b>Online (Groq)</b>, or <b>Local / Offline (qwen3.5:4b)</b> for air-gapped environments.",
        styles["body"],
    ))

    # ── Part 2: Complete Operational Workflow (Start cleanly at top of Page 2) ──
    story.append(PageBreak())
    story.append(Paragraph("Part 2: Step-by-Step Operational Workflow", styles["h1"]))
    story.append(HRFlowable(width=cw, thickness=0.8, color=BORDER, spaceAfter=5))

    steps_data = [
        [
            Paragraph("Step", styles["cell_hdr"]),
            Paragraph("UI Section / Action", styles["cell_hdr"]),
            Paragraph("How to Use &amp; What Happens", styles["cell_hdr"]),
        ],
        [
            Paragraph("1", styles["cell_bold"]),
            Paragraph("Target MCU Detection &amp; CMSIS-Pack / SVD Import", styles["cell_bold"]),
            Paragraph(
                "Wait for auto-scan or click rescan on the board banner to identify attached SWD MCUs (via JEP106 ID) and USB/COM devices. "
                "Click <b>+ Pack/SVD</b> in the IDE toolbar to upload a custom .svd/.pack file or search &amp; install official packs from the cloud catalog.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("2", styles["cell_bold"]),
            Paragraph("Overview Metrics &amp; IP Agents Grid (15 IPs)", styles["cell_bold"]),
            Paragraph(
                "Inspect overall pass/fail KPIs in <b>Overview Metrics</b>. Scroll to <b>IP Agents</b> (or use the left SideNav) and click any peripheral "
                "(UART, SPI, I2C, CAN, GPIO, ADC, DAC, PWM, PCIe, USB, Ethernet, eMMC, HDMI, eDP, TFT) to open its popup for targeted protocol diagnostics.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("3", styles["cell_bold"]),
            Paragraph("Test Execution &amp; Results Summary", styles["cell_bold"]),
            Paragraph(
                "In <b>Test Execution</b>, select Low-Speed, High-Speed, or Multimedia IP test suites and start validation runs. Track assertion counts, "
                "percentage coverage, pass/fail statuses, and real-time logs in <b>Results &amp; Summary</b> and <b>Real-Time Logs</b>.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("4", styles["cell_bold"]),
            Paragraph("Physical Wire Workbench (Area 4) &amp; Scope (Area 3)", styles["cell_bold"]),
            Paragraph(
                "Click <b>Physical Wire Workbench (Area 4)</b> in the top bar for guided jumper-wire loopback testing (PA2&lt;-&gt;PA3 UART, PA7&lt;-&gt;PA6 SPI, "
                "PA4&lt;-&gt;PA0 DAC/ADC, PB0&lt;-&gt;PB1 GPIO, PB6/PB7 I2C pull-ups). Inspect live waveforms and CMSIS-SVD register bitfields in <b>Waveform &amp; SVD</b>.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("5", styles["cell_bold"]),
            Paragraph("Embedded Studio IDE: Create, Edit &amp; Pre-Flight", styles["cell_bold"]),
            Paragraph(
                "Click <b>Embedded Studio IDE</b>. Select target MCU, optimization (-O2, -Os, etc.), and language (C, C++, Python). Use <b>+ New File</b>, "
                "<b>Import</b>, <b>Export</b>, or project templates. Click <b>Pre-Flight</b> to audit RCC clock gating, PA13/PA14 SWD lockout risk, USART_BRR baud math, "
                "non-volatile MMIO, pinmux collisions, ISR blocking waits, DMA CNDTR, Flash KEYR unlock, and Watchdog reload before building.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("6", styles["cell_bold"]),
            Paragraph("Build &amp; Compile (Ctrl+B) or Run Python", styles["cell_bold"]),
            Paragraph(
                "Click <b>Build &amp; Compile</b> to cross-compile C (-std=c99) and C++14 (arm-none-eabi-g++ --specs=nosys.specs) into firmware.elf/.hex/.bin, "
                "auto-isolating unused default files when compiling standalone main.c. Inspect Flash/RAM usage under <b>Section Footprint</b>. For Python scripts, "
                "use <b>Build &amp; Compile</b> for deep AST/scope checks and <b>Run Python</b> on Host CPython or attached MicroPython Raw REPL.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("7", styles["cell_bold"]),
            Paragraph("AI Error Resolver &amp; 1-Click Compile-Verified Fix", styles["cell_bold"]),
            Paragraph(
                "If errors or warnings appear, click <b>Auto-Fix with AI Agent</b> (or <b>Analyze &amp; Fix</b>). The iterative loop reads exact GCC/Linker/Python diagnostics, "
                "applies static + surgical AI hunk repairs (without timing out on large 400+ line files), classifies every issue using standardized Error IDs "
                "(e.g. C-SYN-001, CPP-MEM-001, PY-ASYNC-001, MCU-CLK-001), verifies compilation passes with 0 errors, and enables <b>Apply 1-Click Patch</b>.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("8", styles["cell_bold"]),
            Paragraph("AI Code Optimizer", styles["cell_bold"]),
            Paragraph(
                "Switch to the <b>AI Code Optimizer</b> tab, pick a goal (Speed, Size, Power, or DMA), and run optimization. The optimizer emits surgical hunk edits, "
                "preserves hardware register macros, verifies compilation cleanly via GCC/G++, displays projected gains, and lets you apply the optimized code in one click.",
                styles["cell"],
            ),
        ],
        [
            Paragraph("9", styles["cell_bold"]),
            Paragraph("Dump to MCU (Ctrl+D) &amp; Live SWD Debugger", styles["cell_bold"]),
            Paragraph(
                "Click <b>Dump to MCU</b> (automatically compiles dirty files first, aborts safely on errors) to flash firmware. Use <b>SWD Debugger &amp; RTT</b> "
                "to halt/step/resume, inspect Cortex-M registers &amp; memory, stream SEGGER RTT, and decode HardFault crashes (CFSR/HFSR/MMFAR/BFAR) with "
                "<b>Diagnose &amp; Fix Fault with AI</b>.",
                styles["cell"],
            ),
        ],
    ]
    t_steps = Table(steps_data, colWidths=[11 * mm, 47 * mm, cw - 58 * mm], repeatRows=1)
    t_steps.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t_steps)

    # ── Page Break cleanly before Advantages & Reference ──
    story.append(PageBreak())

    story.append(Paragraph("Part 3: Key Advantages of This Application", styles["h1"]))
    story.append(HRFlowable(width=cw, thickness=0.8, color=BORDER, spaceAfter=5))

    adv_items = [
        (
            "1. All-in-One Embedded Development + Hardware Validation Suite",
            "Combines code editing, cross-compilation, ELF footprint inspection, hardware flashing, SWD fault debugging, "
            "live oscilloscope/waveform plotting, SVD register inspection, and 15 peripheral validation agents in a single "
            "browser dashboard—removing context switching across 5+ separate desktop tools."
        ),
        (
            "2. Compile-Verified Autonomous AI Repair (Zero Blind Hallucinations)",
            "Unlike generic chat assistants that emit uncompilable snippets, the AI Error Resolver and Optimizer invoke the real "
            "<b>arm-none-eabi-gcc</b>, <b>arm-none-eabi-g++</b>, and CPython AST validators iteratively before certifying a patch "
            "(<i>Verified clean compilation (0 errors)</i>)."
        ),
        (
            "3. Surgical Line-Windowed Editing for Large Firmware Files",
            "Large 400–2,000+ line firmware files are analyzed using compact error-centered line windows and surgical hunks "
            "rather than regenerating entire files, avoiding token truncation and preventing local LLM timeouts."
        ),
        (
            "4. Hybrid Online (Groq) + Offline Air-Gapped Local AI (Ollama qwen3.5:4b)",
            "Teams can use fast cloud models (~1–4s) during connected development or switch to 100% local Ollama <b>qwen3.5:4b</b> "
            "for proprietary firmware and offline lab benches without losing deterministic compiler/AST repairs."
        ),
        (
            "5. Silicon-Level Safety Guards Before Flashing (Pre-Flight + Weak Startup)",
            "Automatically catches board-bricking hazards before dumping—such as PA13/PA14 SWD lockout, missing RCC peripheral clocks, "
            "non-volatile MMIO pointers, shared-pin contentions, DMA enable without CNDTR count, blocking waits in ISRs, and flash writes "
            "without FLASH_KEYR unlock—while isolating unreferenced starter template files automatically."
        ),
        (
            "6. Standardized Multi-Language Master Error Taxonomy (C, C++14, Python &amp; MCU)",
            "Classifies C pointer/memory/security faults (double free, gets(), null/bounds hazards), C++14 STL/OOP defects (missing STL headers, "
            "new[]/delete mismatch, missing virtual destructors, iterator invalidation), Python AST/scope/async errors (TabError, NameError, "
            "mutable defaults, unawaited coroutines), and MCU faults under standardized <b>Error IDs</b>, lifecycle <b>Stages</b>, and <b>Classifications</b>."
        ),
    ]

    for title_txt, desc_txt in adv_items:
        card = Table(
            [[Paragraph(f"<b>{title_txt}</b>", styles["cell_bold"])], [Paragraph(desc_txt, styles["cell"])]],
            colWidths=[cw],
        )
        card.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BLUE),
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#93c5fd")),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (0, 0), 5),
            ("BOTTOMPADDING", (0, 0), (0, 0), 1),
            ("TOPPADDING", (0, 1), (0, 1), 1),
            ("BOTTOMPADDING", (0, 1), (0, 1), 6),
        ]))
        story.append(card)
        story.append(Spacer(1, 5))

    # Traditional vs Platform Comparison
    story.append(Paragraph("Traditional Manual Workflow vs. This Platform", styles["h2"]))
    cmp_rows = [
        [
            Paragraph("Dimension", styles["cell_hdr"]),
            Paragraph("Traditional Toolchains", styles["cell_hdr"]),
            Paragraph("MCU BSP/IP Validation Platform", styles["cell_hdr"]),
        ],
        [
            Paragraph("Bug Resolution", styles["cell_bold"]),
            Paragraph("Manual grep across GCC logs &amp; generic AI chat", styles["cell"]),
            Paragraph("Compiler-guided multi-pass loop + 1-Click compile-verified patch", styles["cell"]),
        ],
        [
            Paragraph("Hardware Pin/Clock Bugs", styles["cell_bold"]),
            Paragraph("Discovered only after HardFault or dead probe on board", styles["cell"]),
            Paragraph("Pre-Flight Audit flags RCC, SWD lockout, DMA, ISR &amp; pinmux pre-flash", styles["cell"]),
        ],
        [
            Paragraph("Standalone vs Multi-File", styles["cell_bold"]),
            Paragraph("Manual Makefile / IDE project config troubleshooting", styles["cell"]),
            Paragraph("Automatic orphan file isolation + weak startup hooks + linker parsing", styles["cell"]),
        ],
        [
            Paragraph("AI Data Privacy", styles["cell_bold"]),
            Paragraph("Cloud-only APIs", styles["cell"]),
            Paragraph("Instant switch to offline local Ollama (qwen3.5:4b) + deterministic engine", styles["cell"]),
        ],
    ]
    t_cmp = Table(cmp_rows, colWidths=[40 * mm, 64 * mm, cw - 104 * mm], repeatRows=1)
    t_cmp.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SLATE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t_cmp)
    story.append(Spacer(1, 7))

    # Quick Reference Bar
    story.append(Paragraph("Quick-Reference Shortcuts, Error IDs &amp; Ports", styles["h2"]))
    ref_rows = [
        [
            Paragraph("IDE Shortcuts", styles["cell_bold"]),
            Paragraph("Ctrl+S (Save)  |  Ctrl+B / F7 (Build &amp; Compile)  |  Ctrl+D (Dump to MCU)  |  Tab (4-space indent)  |  Esc (Exit Fullscreen)", styles["cell"]),
        ],
        [
            Paragraph("Standardized Error IDs", styles["cell_bold"]),
            Paragraph("C-SYN-* / C-MEM-* / C-RT-* / C-LINK-*  |  CPP-LANG-* / CPP-OOP-* / CPP-MEM-* / CPP-STL-*  |  PY-SYN-* / PY-RT-* / PY-DATA-* / PY-ASYNC-*  |  MCU-*", styles["cell"]),
        ],
        [
            Paragraph("Service Port Map", styles["cell_bold"]),
            Paragraph("UI: 5173  |  Flasher/IDE: 8012  |  UART: 8000, SPI: 8001, I2C: 8002, CAN: 8003, GPIO: 8004, Eth: 8005, USB: 8006, PCIe: 8007, eMMC: 8008, HDMI: 8009, eDP: 8010, TFT: 8011, ADC: 8013, DAC: 8014, PWM: 8015", styles["cell"]),
        ],
    ]
    t_ref = Table(ref_rows, colWidths=[38 * mm, cw - 38 * mm])
    t_ref.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GREEN_BG),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#86efac")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bbf7d0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_ref)

    def _footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(16 * mm, 10 * mm, "MCU BSP/IP Validation Platform & Embedded Studio IDE — User Guide")
        canvas.drawRightString(A4[0] - 16 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    print(f"PDF generated: {path} ({os.path.getsize(path)} bytes)")


if __name__ == "__main__":
    build_pdf(OUT_PATH)
