"""
Deep Real-Time Pipeline Audit.
Triggers every agent fresh, waits for completion, then reads actual test-level results
to prove whether pass/fail is real or static.
"""
import urllib.request
import urllib.error
import json
import time
import sys

agents = [
    (8000, 'uart',     'UART'),
    (8001, 'spi',      'SPI'),
    (8002, 'i2c',      'I2C'),
    (8003, 'can',      'CAN'),
    (8004, 'gpio',     'GPIO'),
    (8005, 'ethernet', 'Ethernet'),
    (8006, 'usb',      'USB'),
    (8007, 'pcie',     'PCIe'),
    (8008, 'emmc',     'eMMC'),
    (8009, 'hdmi',     'HDMI'),
    (8010, 'edp',      'eDP'),
    (8011, 'tft',      'TFT'),
]

def post(url, body=None, timeout=3):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}

def get(url, timeout=3):
    try:
        r = urllib.request.urlopen(url, timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}

print("=" * 65)
print("  STEP 1: TRIGGER ALL AGENTS (mode=real)")
print("=" * 65)

for port, slug, name in agents:
    run_url = 'http://127.0.0.1:{}/api/{}/run'.format(port, slug)
    resp = post(run_url, {'mode': 'real'})
    err = resp.get('error', '')
    if err:
        print('[{}] TRIGGER FAILED: {}'.format(name.ljust(10), err))
    else:
        print('[{}] Triggered OK -> {}'.format(name.ljust(10), str(resp)[:80]))

print()
print("Waiting 45s for all pipelines to complete (BSP->TestGen->Execute->Eval)...")
sys.stdout.flush()

# Poll every 5s for up to 60s
for elapsed in range(0, 60, 5):
    time.sleep(5)
    running = []
    for port, slug, name in agents:
        s = get('http://127.0.0.1:{}/api/{}/status'.format(port, slug))
        if s.get('state') == 'RUNNING':
            running.append(name)
    if running:
        print('  t={}s still RUNNING: {}'.format(elapsed + 5, ', '.join(running)))
    else:
        print('  t={}s ALL AGENTS IDLE'.format(elapsed + 5))
        break

sys.stdout.flush()
print()
print("=" * 65)
print("  STEP 2: READ FINAL RESULTS SUMMARY")
print("=" * 65)

for port, slug, name in agents:
    d = get('http://127.0.0.1:{}/api/{}/results/summary'.format(port, slug))
    if 'error' in d:
        print('[{}] ERROR: {}'.format(name.ljust(10), d['error']))
    else:
        passed  = d.get('passed',  '?')
        failed  = d.get('failed',  '?')
        blocked = d.get('blocked', '?')
        total   = d.get('total',   '?')
        verdict = 'PASS' if (failed == 0 and int(passed or 0) > 0) else ('FAIL' if int(failed or 0) > 0 else 'NO DATA')
        print('[{}] total={:3} passed={:3} failed={:3} blocked={:3}  -> {}'.format(
            name.ljust(10), total, passed, failed, blocked, verdict))

print()
print("=" * 65)
print("  STEP 3: SAMPLE INDIVIDUAL TEST RESULTS (UART + SPI)")
print("=" * 65)

for port, slug, name in [(8000,'uart','UART'), (8001,'spi','SPI')]:
    d = get('http://127.0.0.1:{}/api/{}/results/tests'.format(port, slug))
    if 'error' in d:
        print('[{}] /results/tests ERROR: {}'.format(name, d['error']))
        continue
    tests = d.get('tests', [])
    print('[{}] {} individual test records:'.format(name, len(tests)))
    for t in tests[:8]:
        st     = t.get('status', '?')
        tname  = (t.get('name') or t.get('test_name', ''))[:45]
        raw    = (t.get('raw_log', '') or '')[:40].replace('\r','').replace('\n',' ')
        reason = (t.get('reasoning', '') or '')[:50]
        print('  {:6} | {:<45} | raw={!r} | {}'.format(st, tname, raw, reason))
    if len(tests) > 8:
        print('  ... and {} more'.format(len(tests) - 8))
    print()
