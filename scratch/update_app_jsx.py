import os

app_path = r'frontend/src/App.jsx'
with open(app_path, 'r', encoding='utf-8') as f:
    content = f.read().replace('\r\n', '\n')

old_import = """import AIEngineSelector from './components/AIEngineSelector';
import { Moon, Sun, Cpu } from 'lucide-react';"""

new_import = """import AIEngineSelector from './components/AIEngineSelector';
import EmbeddedIDEPanel from './components/EmbeddedIDE/EmbeddedIDEPanel';
import { Moon, Sun, Cpu, Code2 } from 'lucide-react';"""

old_header_right = """            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
              <AIEngineSelector />
              <button className="btn btn-secondary" onClick={toggleTheme}>
                {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
                {theme === 'dark' ? 'Light Mode' : 'Dark Mode'}
              </button>
            </div>"""

new_header_right = """            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
              <AIEngineSelector />
              <button 
                className="btn btn-primary"
                onClick={() => {
                  const el = document.getElementById('section-ide');
                  if (el) el.scrollIntoView({ behavior: 'smooth' });
                }}
                title="Open Embedded C/C++ & Python IDE"
              >
                <Code2 size={18} />
                <span>Embedded Studio IDE</span>
              </button>
              <button className="btn btn-secondary" onClick={toggleTheme}>
                {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
                {theme === 'dark' ? 'Light Mode' : 'Dark Mode'}
              </button>
            </div>"""

old_section_overview = """          {/* Section 1: Overview Metric Cards + Reports & Analysis + Hardware System Info */}
          <div id="section-overview" className="top-overview-row" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>
            <OverviewDashboard />
            <ReportsLogsPanel />
            <SystemInfoPanel />
          </div>

          {/* Section 2: Live Test Execution Panel (100% Full Width - Expands to Fit Window) */}"""

new_section_overview = """          {/* Section 1: Overview Metric Cards + Reports & Analysis + Hardware System Info */}
          <div id="section-overview" className="top-overview-row" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>
            <OverviewDashboard />
            <ReportsLogsPanel />
            <SystemInfoPanel />
          </div>

          {/* Embedded Studio IDE: In-Platform C/C++ & Python IDE, Compiler & AI Code Intelligence */}
          <div id="section-ide" style={{ width: '100%', minWidth: 0, marginTop: '1.5rem', marginBottom: '1.5rem' }}>
            <EmbeddedIDEPanel onOpenValidation={() => {
              const el = document.getElementById('section-execution');
              if (el) el.scrollIntoView({ behavior: 'smooth' });
            }} />
          </div>

          {/* Section 2: Live Test Execution Panel (100% Full Width - Expands to Fit Window) */}"""

if old_import in content and old_header_right in content and old_section_overview in content:
    content = content.replace(old_import, new_import, 1)
    content = content.replace(old_header_right, new_header_right, 1)
    content = content.replace(old_section_overview, new_section_overview, 1)
    with open(app_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(content.replace('\n', '\r\n'))
    print("SUCCESS: Updated App.jsx with EmbeddedIDEPanel")
else:
    print("FAILED to find patterns in App.jsx")

