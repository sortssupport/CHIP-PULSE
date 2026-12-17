p = r'F:\office\main_project\frontend\src\App.jsx'
with open(p, 'r', encoding='utf-8') as f:
    text = f.read()

target_import = "import ReportsLogsPanel from './components/ReportsLogsPanel';"
rep_import = "import ReportsLogsPanel from './components/ReportsLogsPanel';\nimport SystemInfoPanel from './components/SystemInfoPanel';"

target_row = """          {/* Section 1: Overview Metric Cards + Reports & Analysis Panel */}
          <div id="section-overview" className="top-overview-row" style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.2fr) minmax(0, 1fr)', gap: '1.5rem' }}>
            <OverviewDashboard />
            <ReportsLogsPanel />
          </div>"""

rep_row = """          {/* Section 1: Overview Metric Cards + Reports & Analysis + Hardware System Info */}
          <div id="section-overview" className="top-overview-row" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>
            <OverviewDashboard />
            <ReportsLogsPanel />
            <SystemInfoPanel />
          </div>"""

norm_text = text.replace('\r\n', '\n')
norm_ti = target_import.replace('\r\n', '\n')
norm_tr = target_row.replace('\r\n', '\n')

if norm_ti in norm_text and norm_tr in norm_text:
    res = norm_text.replace(norm_ti, rep_import).replace(norm_tr, rep_row)
    with open(p, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(res)
    print('SUCCESS: App.jsx updated with SystemInfoPanel!')
else:
    print('App.jsx targets not matched')

