import os

checks = [
    ('board_detector - SWD IDCODE reader',
     r'f:\office\main_project\flasher-ai-agent\backend\board_detector.py',
     ['_identify_mcu_via_swd', '0xE0042000', 'STM32_DEV_ID_MAP', 'DBGMCU_IDCODE', 'connect_mode'],
     []),

    ('UART agent - live counter globals + endpoints',
     r'f:\office\main_project\uart-ai-agent\backend\main.py',
     ['_result_counters', '_executed_tests', '_last_analysis', 'results/summary', 'results/tests', '/analysis'],
     []),

    ('UART agent - pipeline counter hooks',
     r'f:\office\main_project\uart-ai-agent\backend\main.py',
     ['_result_counters["passed"] += 1', '_result_counters["failed"] += 1', '_run_start_time'],
     []),

    ('SPI agent - live endpoints',
     r'f:\office\main_project\spi-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary', 'results/tests'],
     []),

    ('I2C agent - live endpoints',
     r'f:\office\main_project\i2c-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary', 'results/tests'],
     []),

    ('CAN agent - live endpoints',
     r'f:\office\main_project\can-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('GPIO agent - live endpoints',
     r'f:\office\main_project\gpio-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('Ethernet agent - live endpoints',
     r'f:\office\main_project\ethernet-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('USB agent - live endpoints',
     r'f:\office\main_project\usb-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('PCIe agent - live endpoints',
     r'f:\office\main_project\pcie-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('eMMC agent - live endpoints',
     r'f:\office\main_project\emmc-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('HDMI agent - live endpoints',
     r'f:\office\main_project\hdmi-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('eDP agent - live endpoints',
     r'f:\office\main_project\edp-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('TFT agent - live endpoints',
     r'f:\office\main_project\tft-ai-agent\backend\main.py',
     ['_result_counters', 'results/summary'],
     []),

    ('api.js - dynamic dashboard summary',
     r'f:\office\main_project\mcu-validation-dashboard\src\services\api.js',
     ['AGENTS_CONFIG', 'results/summary', 'results/tests', 'AbortSignal.timeout', 'BACKEND_OFFLINE'],
     ['totalTests: 1250', 'passedTests: 1100', 'pass: 150, fail: 2']),

    ('api.js - no static mock analysis',
     r'f:\office\main_project\mcu-validation-dashboard\src\services\api.js',
     ['results/tests', '/analysis'],
     ['Frequent I2C NACK during high-temperature']),

    ('api.js - no fake flasher fallback',
     r'f:\office\main_project\mcu-validation-dashboard\src\services\api.js',
     ['BACKEND_OFFLINE'],
     ['STM32F4-DISCOVERY', 'connectionType: "Simulation Mode"']),

    ('RealTimeLogsPanel - WebSocket live stream',
     r'f:\office\main_project\mcu-validation-dashboard\src\components\RealTimeLogsPanel.jsx',
     ['WebSocket', 'ws://localhost:8000/ws/pipeline', 'onmessage', 'interval'],
     ['getLogs']),
]

all_pass = True
results = []
for name, path, must_have, must_not in checks:
    if not os.path.exists(path):
        results.append(('MISSING_FILE', name, [], []))
        all_pass = False
        continue
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    missing = [s for s in must_have if s not in content]
    bad = [s for s in must_not if s in content]
    if missing or bad:
        results.append(('FAIL', name, missing, bad))
        all_pass = False
    else:
        results.append(('PASS', name, [], []))

print('=' * 65)
print('IMPLEMENTATION VERIFICATION REPORT')
print('=' * 65)
for status, name, missing, bad in results:
    icon = 'v' if status == 'PASS' else 'X'
    print(f'  [{icon}] {name}')
    for m in missing:
        print(f'       MISSING : {m}')
    for b in bad:
        print(f'       STILL HAS STATIC : {b}')

print()
print('RESULT:', 'ALL CHECKS PASSED' if all_pass else 'SOME FAILURES - see above')
print('=' * 65)
