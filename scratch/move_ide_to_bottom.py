import re

# 1. Update SideNav.jsx
sidenav_path = "frontend/src/components/SideNav.jsx"
with open(sidenav_path, "r", encoding="utf-8") as f:
    sidenav_content = f.read()

pattern = r"const NAV_ITEMS = \[\s*\{ id: ['\"]section-overview['\"].*?\];"
new_nav = """const NAV_ITEMS = [
  { id: 'section-overview', label: 'Overview Metrics', icon: LayoutDashboard },
  { id: 'section-execution', label: 'Test Execution', icon: PlayCircle },
  { id: 'section-results', label: 'Results & Summary', icon: PieChart },
  { id: 'section-agents', label: 'IP Agents (12)', icon: Boxes },
  { id: 'section-ai', label: 'AI Root Cause', icon: Sparkles },
  { id: 'section-logs', label: 'Real-Time Logs', icon: Terminal },
  { id: 'section-ide', label: 'Embedded Studio IDE', icon: Code2 },
];"""

new_sidenav = re.sub(pattern, new_nav, sidenav_content, flags=re.DOTALL)
with open(sidenav_path, "w", encoding="utf-8") as f:
    f.write(new_sidenav)
print("Updated SideNav.jsx successfully")

# 2. Update App.jsx: move section-ide from under section-overview to below grid-2
app_path = "frontend/src/App.jsx"
with open(app_path, "r", encoding="utf-8") as f:
    app_content = f.read()

ide_section_pattern = r"(/\* Embedded Studio IDE.*?\*/\s*<div id=\"section-ide\".*?</div>\s*</div>)"
# Let's inspect the exact lines in App.jsx
ide_block = """          {/* Embedded Studio IDE: In-Platform C/C++ & Python IDE, Compiler & AI Code Intelligence */}
          <div id="section-ide" style={{ width: '100%', minWidth: 0, marginTop: '1.5rem', marginBottom: '1.5rem' }}>
            <EmbeddedIDEPanel onOpenValidation={() => {
              const el = document.getElementById('section-execution');
              if (el) el.scrollIntoView({ behavior: 'smooth' });
            }} />
          </div>"""

# Remove ide_block from current position
if ide_block in app_content:
    app_content = app_content.replace(ide_block, "")
    # Place ide_block right after the grid-2 closing div
    grid2_closing = """          <div className="grid-2">
            <div id="section-ai">
              <AIAnalysisPanel />
            </div>
            <div id="section-logs">
              <RealTimeLogsPanel />
            </div>
          </div>"""

    replacement = grid2_closing + "\n\n" + ide_block
    if grid2_closing in app_content:
        app_content = app_content.replace(grid2_closing, replacement)
        with open(app_path, "w", encoding="utf-8") as f:
            f.write(app_content)
        print("Updated App.jsx successfully: Embedded Studio moved to the bottom!")
    else:
        print("Could not find grid-2 in App.jsx")
else:
    print("Could not find ide_block in App.jsx, checking pattern")

