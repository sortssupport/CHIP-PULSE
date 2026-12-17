p = r'F:\office\main_project\frontend\src\components\AgentPopup\DetailRenderers.jsx'
with open(p, 'r', encoding='utf-8') as f:
    text = f.read()

target1 = "import React from 'react';"
rep1 = "import React from 'react';\nimport { generateReport } from '../../services/api';"

target2 = """        <button className="btn btn-primary" style={{ marginTop: '1rem' }}>
          Download PDF
        </button>"""
rep2 = """        <button className="btn btn-primary" style={{ marginTop: '1rem' }} onClick={() => generateReport()}>
          Download PDF / Print Report
        </button>"""

norm_text = text.replace('\r\n', '\n')
norm_t1 = target1.replace('\r\n', '\n')
norm_t2 = target2.replace('\r\n', '\n')

if norm_t1 in norm_text and norm_t2 in norm_text:
    res = norm_text.replace(norm_t1, rep1).replace(norm_t2, rep2)
    with open(p, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(res)
    print('SUCCESS: DetailRenderers.jsx updated!')
else:
    print('Target not found')

