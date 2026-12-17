import os
import pptx
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def create_deck():
    prs = pptx.Presentation()
    # 16:9 Widescreen standard
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank_layout = prs.slide_layouts[6]

    # Theme Colors - Ultra-modern Dark Tech Palette
    BG_COLOR = RGBColor(10, 15, 30)          # #0a0f1e
    CARD_BG = RGBColor(17, 24, 43)           # #11182b
    CARD_BORDER = RGBColor(33, 46, 75)       # #212e4b
    ACCENT_CYAN = RGBColor(56, 189, 248)     # #38bdf8
    ACCENT_BLUE = RGBColor(59, 130, 246)     # #3b82f6
    ACCENT_GREEN = RGBColor(16, 185, 129)    # #10b981
    ACCENT_PURPLE = RGBColor(168, 85, 247)   # #a855f7
    ACCENT_AMBER = RGBColor(245, 158, 11)    # #f59e0b
    TEXT_WHITE = RGBColor(255, 255, 255)
    TEXT_MUTED = RGBColor(148, 163, 184)     # #94a3b8
    TEXT_LIGHT = RGBColor(226, 232, 240)     # #e2e8f0

    FONT_HEADING = "Segoe UI"
    FONT_BODY = "Segoe UI"

    image_path = r"C:/Users/koluk/.gemini/antigravity/brain/446aa457-13c0-4759-9942-4e305929aa21/.user_uploaded/media_1793940181813_1eb98954.jpg"

    # =========================================================================
    # SLIDE 1: Full System Representation & Architecture
    # =========================================================================
    slide1 = prs.slides.add_slide(blank_layout)

    # 1. Dark Background
    bg1 = slide1.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg1.fill.solid()
    bg1.fill.fore_color.rgb = BG_COLOR
    bg1.line.fill.background()

    # 2. Header Badges / Chips
    badge_x = Inches(0.8)
    badge1 = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, badge_x, Inches(0.42), Inches(2.3), Inches(0.3))
    badge1.fill.solid()
    badge1.fill.fore_color.rgb = RGBColor(15, 30, 60)
    badge1.line.color.rgb = ACCENT_CYAN
    badge1.line.width = Pt(1)
    tf_b1 = badge1.text_frame
    tf_b1.text = "SYSTEM ARCHITECTURE"
    tf_b1.paragraphs[0].alignment = PP_ALIGN.CENTER
    tf_b1.paragraphs[0].font.name = FONT_HEADING
    tf_b1.paragraphs[0].font.size = Pt(8.5)
    tf_b1.paragraphs[0].font.bold = True
    tf_b1.paragraphs[0].font.color.rgb = ACCENT_CYAN

    badge_meta = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.2), Inches(0.42), Inches(3.2), Inches(0.3))
    badge_meta.fill.solid()
    badge_meta.fill.fore_color.rgb = RGBColor(20, 28, 48)
    badge_meta.line.color.rgb = CARD_BORDER
    badge_meta.line.width = Pt(1)
    tf_bm = badge_meta.text_frame
    tf_bm.text = "13 MICROSERVICES • HIL & SIM ENGINE"
    tf_bm.paragraphs[0].alignment = PP_ALIGN.CENTER
    tf_bm.paragraphs[0].font.name = FONT_HEADING
    tf_bm.paragraphs[0].font.size = Pt(8.5)
    tf_bm.paragraphs[0].font.bold = True
    tf_bm.paragraphs[0].font.color.rgb = TEXT_MUTED

    # 3. Slide 1 Main Title & Subtitle
    title_box = slide1.shapes.add_textbox(Inches(0.8), Inches(0.78), Inches(11.73), Inches(0.8))
    tf1 = title_box.text_frame
    tf1.word_wrap = True
    tf1.margin_left = tf1.margin_right = tf1.margin_top = tf1.margin_bottom = 0
    p1 = tf1.paragraphs[0]
    p1.text = "AI-Driven BSP Driver Validation Framework"
    p1.font.name = FONT_HEADING
    p1.font.size = Pt(21)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_WHITE

    p1_sub = tf1.add_paragraph()
    p1_sub.text = "Autonomous Multi-Agent Silicon Bring-Up, Peripheral Stress Testing & Intelligent Root Cause Diagnosis"
    p1_sub.font.name = FONT_BODY
    p1_sub.font.size = Pt(10)
    p1_sub.font.color.rgb = TEXT_MUTED

    # 4. Left Container Card for Diagram Image
    card_left = Inches(0.8)
    card_top = Inches(1.68)
    card_w = Inches(7.55)
    card_h = Inches(5.15)

    img_card = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, card_left, card_top, card_w, card_h)
    img_card.fill.solid()
    img_card.fill.fore_color.rgb = CARD_BG
    img_card.line.color.rgb = CARD_BORDER
    img_card.line.width = Pt(1.5)

    # Insert Image centered horizontally and vertically
    # Image size: 1024 x 682 -> aspect ratio ~1.5015
    display_img_w = Inches(7.25)
    display_img_h = Inches(7.25 / 1.501466)  # ~4.828 inches
    img_offset_x = card_left + (card_w - display_img_w) / 2
    img_offset_y = card_top + (card_h - display_img_h) / 2

    slide1.shapes.add_picture(image_path, img_offset_x, img_offset_y, width=display_img_w)

    # 5. Right Side: 4 Pillar Feature Highlights
    right_x = Inches(8.55)
    right_w = Inches(3.98)
    p_card_h = Inches(1.18)
    p_card_gap = Inches(0.14)

    pillars = [
        ("TEST ORCHESTRATOR & BRING-UP",
         "5-stage autonomous pipeline: Tier 1-4 hardware discovery (<3s via CoreSight SWD), dynamic C test synthesis, synchronized execution, and multi-agent log correlation.",
         ACCENT_CYAN),
        ("13 SPECIALIZED PROTOCOL AGENTS",
         "Decoupled FastAPI microservices (ports 8000-8012) verifying Boot/SWD, UART, SPI (Modes 0-3 DMA), I2C (clock stretch), CAN-FD, Ethernet, USB 3.0, PCIe, eMMC, and Displays.",
         ACCENT_PURPLE),
        ("AI ANALYSIS ENGINE & KNOWLEDGE BASE",
         "Automated kernel log parsing, failure clustering, regression tracking, and LLM-driven root cause analysis (RCA) generating precise C driver fix suggestions with 90%+ confidence.",
         ACCENT_BLUE),
        ("REAL-TIME TELEMETRY & HEALTH KPI",
         "Live React 18 single-page dashboard streaming over WebSockets, tracking 0-100 Driver Health Scores, failure trends, pass/fail assertions, and automated audit reports.",
         ACCENT_GREEN)
    ]

    for i, (p_title, p_desc, accent_color) in enumerate(pillars):
        py = card_top + i * (p_card_h + p_card_gap)
        p_card = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, right_x, py, right_w, p_card_h)
        p_card.fill.solid()
        p_card.fill.fore_color.rgb = CARD_BG
        p_card.line.color.rgb = CARD_BORDER
        p_card.line.width = Pt(1)

        # Left color bar accent
        bar = slide1.shapes.add_shape(MSO_SHAPE.RECTANGLE, right_x, py, Inches(0.08), p_card_h)
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent_color
        bar.line.fill.background()

        # Text inside card
        tb = slide1.shapes.add_textbox(right_x + Inches(0.2), py + Inches(0.08), right_w - Inches(0.3), p_card_h - Inches(0.16))
        ptf = tb.text_frame
        ptf.word_wrap = True
        ptf.margin_left = ptf.margin_right = ptf.margin_top = ptf.margin_bottom = 0

        p_t = ptf.paragraphs[0]
        p_t.text = p_title
        p_t.font.name = FONT_HEADING
        p_t.font.size = Pt(9.5)
        p_t.font.bold = True
        p_t.font.color.rgb = accent_color

        p_d = ptf.add_paragraph()
        p_d.text = p_desc
        p_d.font.name = FONT_BODY
        p_d.font.size = Pt(8.1)
        p_d.font.color.rgb = TEXT_LIGHT

    # Slide 1 Footer
    foot1 = slide1.shapes.add_textbox(Inches(0.8), Inches(7.05), Inches(11.73), Inches(0.3))
    ftf1 = foot1.text_frame
    ftf1.margin_left = ftf1.margin_right = ftf1.margin_top = ftf1.margin_bottom = 0
    fp1 = ftf1.paragraphs[0]
    fp1.text = "AI MCU/SoC BSP Validation Platform • Enterprise Architecture Dossier"
    fp1.font.name = FONT_BODY
    fp1.font.size = Pt(8)
    fp1.font.color.rgb = TEXT_MUTED

    # =========================================================================
    # SLIDE 2: Features, Uses & Business Value (3-Column Layout)
    # =========================================================================
    slide2 = prs.slides.add_slide(blank_layout)

    # 1. Background
    bg2 = slide2.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg2.fill.solid()
    bg2.fill.fore_color.rgb = BG_COLOR
    bg2.line.fill.background()

    # 2. Header Badge
    badge2 = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(0.42), Inches(2.6), Inches(0.3))
    badge2.fill.solid()
    badge2.fill.fore_color.rgb = RGBColor(10, 40, 30)
    badge2.line.color.rgb = ACCENT_GREEN
    badge2.line.width = Pt(1)
    tf_b2 = badge2.text_frame
    tf_b2.text = "CAPABILITIES & IMPACT"
    tf_b2.paragraphs[0].alignment = PP_ALIGN.CENTER
    tf_b2.paragraphs[0].font.name = FONT_HEADING
    tf_b2.paragraphs[0].font.size = Pt(8.5)
    tf_b2.paragraphs[0].font.bold = True
    tf_b2.paragraphs[0].font.color.rgb = ACCENT_GREEN

    badge_meta2 = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.55), Inches(0.42), Inches(3.2), Inches(0.3))
    badge_meta2.fill.solid()
    badge_meta2.fill.fore_color.rgb = RGBColor(20, 28, 48)
    badge_meta2.line.color.rgb = CARD_BORDER
    badge_meta2.line.width = Pt(1)
    tf_bm2 = badge_meta2.text_frame
    tf_bm2.text = "6,120+ TEST CASES • 12 PERIPHERAL IPS"
    tf_bm2.paragraphs[0].alignment = PP_ALIGN.CENTER
    tf_bm2.paragraphs[0].font.name = FONT_HEADING
    tf_bm2.paragraphs[0].font.size = Pt(8.5)
    tf_bm2.paragraphs[0].font.bold = True
    tf_bm2.paragraphs[0].font.color.rgb = TEXT_MUTED

    # 3. Slide 2 Main Title & Subtitle
    title_box2 = slide2.shapes.add_textbox(Inches(0.8), Inches(0.78), Inches(11.73), Inches(0.8))
    tf2 = title_box2.text_frame
    tf2.word_wrap = True
    tf2.margin_left = tf2.margin_right = tf2.margin_top = tf2.margin_bottom = 0
    p2 = tf2.paragraphs[0]
    p2.text = "Platform Features, Industry Uses & Value Proposition"
    p2.font.name = FONT_HEADING
    p2.font.size = Pt(21)
    p2.font.bold = True
    p2.font.color.rgb = TEXT_WHITE

    p2_sub = tf2.add_paragraph()
    p2_sub.text = "Comprehensive Functional Matrix, Deployment Verticals, and Quantifiable Engineering ROI"
    p2_sub.font.name = FONT_BODY
    p2_sub.font.size = Pt(10)
    p2_sub.font.color.rgb = TEXT_MUTED

    # 4. 3 Columns Setup
    col_width = Inches(3.75)
    col_gap = Inches(0.24)
    col_top = Inches(1.68)
    col_height = Inches(5.15)

    columns_data = [
        {
            "badge": "PLATFORM FEATURES",
            "title": "Core Technical Capabilities",
            "color": ACCENT_CYAN,
            "items": [
                ("Tiered Hardware Discovery", "Zero-config silicon bring-up. CoreSight SWD reads physical registers (DBGMCU, CPUID, Flash size) in <3s, falling back to USB PnP & ROM bootloaders."),
                ("6,120+ Rigorous Test Suite", "510+ multi-dimensional tests per peripheral covering timing sweeps, clock stretching, bus-lockup unfreeze (9-pulse), buffer saturation, and fault injection."),
                ("Hardware-in-the-Loop & Mocking", "Physical board validation via PyOCD, J-Link, and serial COM, coupled with high-fidelity simulated fallback runners for offline testing."),
                ("AI Root-Cause Diagnosis (RCA)", "Correlates dmesg logs, register states, and bus telemetry with historical bug databases to identify exact driver flaws and generate C patch snippets."),
                ("Real-Time Telemetry Dashboard", "React 18 SPA streaming live execution metrics, pass/fail trends, per-peripheral health scores (0-100), and automated PDF audit report generation.")
            ]
        },
        {
            "badge": "TARGET USES & DOMAINS",
            "title": "Industrial Applications",
            "color": ACCENT_PURPLE,
            "items": [
                ("Semiconductor Silicon Bring-Up", "Accelerates post-silicon validation for MCU/SoC vendors (ARM Cortex-M, RISC-V, ESP32, Automotive SoCs), catching silicon bugs and clocking quirks."),
                ("Automotive ECU & Gateway QA", "Validates mission-critical CAN-FD, Automotive Ethernet (RMII), and PCIe communications under intense noise, frame flooding, and error-injection scenarios."),
                ("Industrial IoT & Edge Devices", "Exhaustive stress-testing for field devices using SPI/I2C sensor buses, ensuring continuous uptime and self-recovery from I2C bus lockups."),
                ("Storage & Display Qualification", "High-speed HS200/HS400 eMMC write-stress benchmarks, USB 3.0 CDC/MSC stability, and HDMI/eDP pixel clock jitter verification."),
                ("Continuous BSP CI/CD Pipelines", "Automates regression testing on every kernel/driver commit. Instantly flags performance degradation and driver breakages before release.")
            ]
        },
        {
            "badge": "BUSINESS IMPACT & ROI",
            "title": "Quantifiable Value Delivered",
            "color": ACCENT_GREEN,
            "items": [
                ("12 Weeks -> 12 Minutes", "Compresses months of manual firmware validation, oscilloscope probing, and lab verification into rapid, fully automated execution runs."),
                ("50% - 80% Labor Reduction", "Frees firmware & QA architects from repetitive test scripting, enabling engineering teams to focus on core IP innovations and feature development."),
                ("90%+ RCA Accuracy", "Embedded AI diagnostic models instantly predict root causes (e.g. DMA buffer misalignment, missing pull-ups), slashing debug iterations by days."),
                ("Zero Production Escapes", "Exhaustive boundary testing prevents devastating field recalls caused by race conditions, buffer overflows, or peripheral hang states."),
                ("Audit & Compliance Ready", "Produces standardized, executive-ready PDF, HTML, and JSON verification dossiers for automotive (ISO 26262) and industrial certifications.")
            ]
        }
    ]

    for c_idx, col in enumerate(columns_data):
        cx = Inches(0.8) + c_idx * (col_width + col_gap)

        # Card container
        c_box = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, cx, col_top, col_width, col_height)
        c_box.fill.solid()
        c_box.fill.fore_color.rgb = CARD_BG
        c_box.line.color.rgb = CARD_BORDER
        c_box.line.width = Pt(1.5)

        # Top Accent Header Bar
        top_bar = slide2.shapes.add_shape(MSO_SHAPE.RECTANGLE, cx, col_top, col_width, Inches(0.06))
        top_bar.fill.solid()
        top_bar.fill.fore_color.rgb = col["color"]
        top_bar.line.fill.background()

        # Text Frame for Column Header
        head_box = slide2.shapes.add_textbox(cx + Inches(0.18), col_top + Inches(0.14), col_width - Inches(0.36), Inches(0.65))
        htf = head_box.text_frame
        htf.word_wrap = True
        htf.margin_left = htf.margin_right = htf.margin_top = htf.margin_bottom = 0

        p_b = htf.paragraphs[0]
        p_b.text = col["badge"]
        p_b.font.name = FONT_HEADING
        p_b.font.size = Pt(8.5)
        p_b.font.bold = True
        p_b.font.color.rgb = col["color"]

        p_title = htf.add_paragraph()
        p_title.text = col["title"]
        p_title.font.name = FONT_HEADING
        p_title.font.size = Pt(12)
        p_title.font.bold = True
        p_title.font.color.rgb = TEXT_WHITE

        # Render Items
        item_y = col_top + Inches(0.92)
        item_h = Inches(0.78)

        for i_idx, (i_head, i_desc) in enumerate(col["items"]):
            it_box = slide2.shapes.add_textbox(cx + Inches(0.18), item_y, col_width - Inches(0.36), item_h)
            itf = it_box.text_frame
            itf.word_wrap = True
            itf.margin_left = itf.margin_right = itf.margin_top = itf.margin_bottom = 0

            ih = itf.paragraphs[0]
            ih.text = f"• {i_head}"
            ih.font.name = FONT_HEADING
            ih.font.size = Pt(9)
            ih.font.bold = True
            ih.font.color.rgb = TEXT_WHITE

            id_p = itf.add_paragraph()
            id_p.text = i_desc
            id_p.font.name = FONT_BODY
            id_p.font.size = Pt(7.8)
            id_p.font.color.rgb = TEXT_LIGHT

            item_y += item_h + Inches(0.04)

    # Slide 2 Footer
    foot2 = slide2.shapes.add_textbox(Inches(0.8), Inches(7.05), Inches(11.73), Inches(0.3))
    ftf2 = foot2.text_frame
    ftf2.margin_left = ftf2.margin_right = ftf2.margin_top = ftf2.margin_bottom = 0
    fp2 = ftf2.paragraphs[0]
    fp2.text = "AI MCU/SoC BSP Validation Platform • Enterprise Architecture Dossier"
    fp2.font.name = FONT_BODY
    fp2.font.size = Pt(8)
    fp2.font.color.rgb = TEXT_MUTED

    # Save to Downloads folder
    downloads_dir = os.path.expanduser(r"~\Downloads")
    output_filename = "AI_BSP_Driver_Validation_Framework.pptx"
    output_path = os.path.join(downloads_dir, output_filename)

    prs.save(output_path)
    print(f"SUCCESS: Presentation saved at: {output_path}")

    scratch_copy = os.path.abspath(f"scratch/{output_filename}")
    prs.save(scratch_copy)
    print(f"Scratch copy saved at: {scratch_copy}")

if __name__ == "__main__":
    create_deck()
