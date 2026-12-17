// Dynamic API Client for MCU BSP/IP Validation Platform
export const API_BASE = typeof window !== 'undefined' && window.location.hostname
  ? `${window.location.protocol}//${window.location.hostname}`
  : 'http://127.0.0.1';

const AGENTS_CONFIG = [
  { name: 'UART Agent',     type: 'Serial',     port: 8000, slug: 'uart',     defaultPins: 'PA9 (TX), PA10 (RX)' },
  { name: 'SPI Agent',      type: 'Serial',     port: 8001, slug: 'spi',      defaultPins: 'PA5 (SCK), PA6 (MISO), PA7 (MOSI)' },
  { name: 'I2C Agent',      type: 'Serial',     port: 8002, slug: 'i2c',      defaultPins: 'PB6 (SCL), PB7 (SDA)' },
  { name: 'CAN Agent',      type: 'Automotive', port: 8003, slug: 'can',      defaultPins: 'PB8 (RX), PB9 (TX)' },
  { name: 'GPIO Agent',     type: 'Digital',    port: 8004, slug: 'gpio',     defaultPins: 'PC13 (LED), PA0 (BUTTON)' },
  { name: 'Ethernet Agent', type: 'Network',    port: 8005, slug: 'ethernet', defaultPins: 'RMII (PA1, PA2, PC1, PC4)' },
  { name: 'USB Agent',      type: 'Peripheral', port: 8006, slug: 'usb',      defaultPins: 'PA11 (DM), PA12 (DP)' },
  { name: 'PCIe Agent',     type: 'High Speed', port: 8007, slug: 'pcie',     defaultPins: 'PCIe_L0_TX/RX' },
  { name: 'eMMC Agent',     type: 'Storage',    port: 8008, slug: 'emmc',     defaultPins: 'SDMMC1 (PC8..PC12, PD2)' },
  { name: 'HDMI Agent',     type: 'Display',    port: 8009, slug: 'hdmi',     defaultPins: 'TMDS_CLK, TMDS_D0..D2' },
  { name: 'eDP Agent',      type: 'Display',    port: 8010, slug: 'edp',      defaultPins: 'eDP_LANE0..1, AUX_CH' },
  { name: 'TFT Agent',      type: 'Display',    port: 8011, slug: 'tft',      defaultPins: 'SPI_CS, DC, RST, BL' },
  { name: 'ADC Agent',      type: 'Analog',     port: 8013, slug: 'adc',      defaultPins: 'PA0 (IN0), PA1 (IN1)' },
  { name: 'DAC Agent',      type: 'Analog',     port: 8014, slug: 'dac',      defaultPins: 'PA4 (OUT1), PA5 (OUT2)' },
  { name: 'PWM Agent',      type: 'Timer',      port: 8015, slug: 'pwm',      defaultPins: 'PA8 (CH1), PA9 (CH2)' }
];


// ── Shared request cache: one request feeds every panel, nothing runs while the tab is hidden ──
const _cache = {};
const cached = (key, ttl, fn) => {
  const c = _cache[key] || (_cache[key] = {});
  const now = Date.now();
  const hidden = typeof document !== 'undefined' && document.hidden;
  if (c.value !== undefined && (hidden || now - c.at < ttl)) return Promise.resolve(c.value);
  if (c.inflight) return c.inflight;
  c.inflight = fn().then((v) => { c.value = v; c.at = Date.now(); return v; })
    .finally(() => { c.inflight = null; });
  return c.inflight;
};
export const invalidateApiCache = () => { Object.keys(_cache).forEach((k) => delete _cache[k]); };
if (typeof window !== 'undefined') {
  ['mcu-agent-stats-updated', 'mcu-board-updated'].forEach((ev) => window.addEventListener(ev, invalidateApiCache));
}

export const getDashboardSummary = () => cached('getDashboardSummary', 4000, _getDashboardSummary);
const _getDashboardSummary = async () => {
  let totalTests = 0;
  let passedTests = 0;
  let failedTests = 0;
  let blockedTests = 0;
  let onlineAgents = 0;

  // Query live counters from all configured agent backends
  await Promise.all(
    AGENTS_CONFIG.map(async (agent) => {
      try {
        const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/summary`, {
          signal: AbortSignal.timeout(1500)
        });
        if (res.ok) {
          onlineAgents += 1;
          const data = await res.json();
          totalTests += data.total || 0;
          passedTests += data.passed || 0;
          failedTests += data.failed || 0;
          blockedTests += data.blocked || 0;
        }
      } catch (e) {
        // Backend offline for this agent
      }
    })
  );

  // Only fall back to cached live stats when all backends are offline (never inflate live backend sums)
  if (onlineAgents === 0 && typeof window !== 'undefined') {
    const liveStatsStr = localStorage.getItem('mcu_live_agent_stats');
    if (liveStatsStr) {
      try {
        const liveStats = JSON.parse(liveStatsStr);
        Object.values(liveStats).forEach(s => {
          passedTests += (s.pass || 0);
          failedTests += (s.fail || 0);
          blockedTests += (s.blocked || 0);
        });
        totalTests = passedTests + failedTests + blockedTests;
      } catch (e) {}
    }
  }

  const board = await scanConnectedBoard();
  const passRate = totalTests > 0 ? Math.round((passedTests / totalTests) * 100) : 0;

  return {
    totalTests,
    passedTests,
    failedTests,
    blockedTests,
    passRate,
    boardName: board?.boardName || 'No Board Detected',
    targetMcu: board?.targetMcu || 'Hardware Disconnected'
  };
};

export const getAgents = () => cached('getAgents', 4000, _getAgents);
const _getAgents = async () => {
  // Load live execution stats cache
  let liveStats = {};
  if (typeof window !== 'undefined') {
    try {
      liveStats = JSON.parse(localStorage.getItem('mcu_live_agent_stats') || '{}');
    } catch (e) {}
  }

  const agentPromises = AGENTS_CONFIG.map(async (agent) => {
    let status = 'IDLE';
    let coverage = 0;
    let testsRun = 0;
    let issues = 0;
    let passedCount = 0;
    let failedCount = 0;
    let blockedCount = 0;
    let lastRunTime = '';
    let isRunning = false;
    let pinMap = {};

    let online = false;
    try {
      const statusRes = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/status`, {
        signal: AbortSignal.timeout(1500)
      });
      if (statusRes.ok) {
        online = true;
        const statusData = await statusRes.json();
        status = statusData.state || 'IDLE';
        if (status === 'RUNNING') isRunning = true;
        if (statusData.coverage) {
          coverage = statusData.coverage.percentage || 0;
          testsRun = (statusData.coverage.passed || 0) + (statusData.coverage.failed || 0);
          issues = statusData.coverage.failed || 0;
        }
        if (statusData.pinMap) {
          pinMap = statusData.pinMap;
        }
      }

      const summaryRes = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/summary`, {
        signal: AbortSignal.timeout(1500)
      });
      if (summaryRes.ok) {
        online = true;
        const summaryData = await summaryRes.json();
        passedCount = summaryData.passed || 0;
        failedCount = summaryData.failed || 0;
        blockedCount = summaryData.blocked || 0;
        if (summaryData.total > 0) {
          testsRun = summaryData.total;
          issues = summaryData.failed || 0;
          coverage = Math.round(((summaryData.passed || 0) / summaryData.total) * 100);
        }
      }
    } catch (e) {
      status = 'OFFLINE';
    }

    // Use live backend counters directly when online; only use cached stats if offline
    const agLive = liveStats[agent.name];
    if (agLive && agLive.lastRun) lastRunTime = agLive.lastRun;
    if (!online && agLive) {
      passedCount = agLive.pass || 0;
      failedCount = agLive.fail || 0;
      blockedCount = agLive.blocked || 0;
    } else if (status === 'IDLE' && (passedCount > 0 || failedCount > 0 || blockedCount > 0)) {
      status = failedCount > 0 ? 'Error' : (passedCount > 0 ? 'Ready' : 'Blocked');
    }

    return {
      id: agent.slug,
      name: agent.name,
      type: agent.type,
      port: agent.port,
      status: status,
      isRunning: isRunning,
      pass: passedCount,
      fail: failedCount,
      blocked: blockedCount,
      lastRun: lastRunTime || 'Not run yet',
      coverage: coverage,
      testsRun: testsRun || (passedCount + failedCount + blockedCount),
      issues: issues || failedCount,
      pins: Object.keys(pinMap).length > 0 ? Object.entries(pinMap).map(([k, v]) => `${k}:${v}`).join(', ') : agent.defaultPins
    };
  });

  return await Promise.all(agentPromises);
};

export const startAgentTest = async (agentName, options = {}) => {
  const agent = AGENTS_CONFIG.find(a => a.name === agentName || a.slug === agentName);
  if (agent) {
    let selectedInstances = options.instances;
    if (!selectedInstances && typeof window !== 'undefined') {
      try {
        const saved = localStorage.getItem(`mcu_agent_instances_${agent.slug}`);
        if (saved) selectedInstances = JSON.parse(saved);
      } catch (e) {}
    }
    try {
      const payload = { mode: options.mode || 'real' };
      if (Array.isArray(selectedInstances) && selectedInstances.length > 0) {
        payload.instances = selectedInstances;
      }
      const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      return await res.json();
    } catch (e) {
      return { success: false, message: `Could not connect to ${agentName} at port ${agent.port}` };
    }
  }
  return { success: true, message: `Test started for ${agentName}` };
};

export const runAgentTest = startAgentTest;


export const stopAgentTest = async (agentName) => {
  const agent = AGENTS_CONFIG.find(a => a.name === agentName);
  if (agent) {
    try {
      const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/stop`, {
        method: 'POST'
      });
      return await res.json();
    } catch (e) {
      return { success: false, message: `Error stopping ${agentName}` };
    }
  }
  return { success: true, message: "Stopped" };
};

export const getUARTAgentStatus = async () => {
  try {
    const res = await fetch(`${API_BASE}:8000/api/uart/status`, { signal: AbortSignal.timeout(1500) });
    return await res.json();
  } catch (e) {
    return { state: "OFFLINE", coverage: { passed: 0, failed: 0 } };
  }
};

export const runFullValidation = async () => {
  const results = [];
  for (const agent of AGENTS_CONFIG) {
    try {
      const payload = { mode: 'real' };
      if (typeof window !== 'undefined') {
        try {
          const saved = localStorage.getItem(`mcu_agent_instances_${agent.slug}`);
          if (saved) {
            const parsed = JSON.parse(saved);
            if (Array.isArray(parsed) && parsed.length > 0) payload.instances = parsed;
          }
        } catch (e) {}
      }
      const runRes = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(4000)
      });
      if (!runRes.ok) continue;
      // Wait for this agent to finish before advancing so shared SWD/COM/USB hardware does not collide
      const deadline = Date.now() + 90000;
      while (Date.now() < deadline) {
        await new Promise(r => setTimeout(r, 400));
        try {
          const stRes = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/status`, {
            signal: AbortSignal.timeout(1500)
          });
          if (stRes.ok) {
            const st = await stRes.json();
            if (st.state && st.state !== 'RUNNING') break;
          } else {
            break;
          }
        } catch (e) {
          break;
        }
      }
      results.push(agent.slug);
    } catch (e) {
      // ignore offline agents
    }
  }
  return { success: true, message: `Sequential validation complete (${results.length} agents)`, executed: results };
};

export const getTestExecution = () => cached('getTestExecution', 4500, _getTestExecution);
const _getTestExecution = async () => {
  let allExecuted = [];

  // Query live executed tests across all agents
  await Promise.all(
    AGENTS_CONFIG.map(async (agent) => {
      try {
        const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/tests`, {
          signal: AbortSignal.timeout(1500)
        });
        if (res.ok) {
          const data = await res.json();
          if (data && Array.isArray(data.tests) && data.tests.length > 0) {
            allExecuted.push(...data.tests);
          }
        }
      } catch (e) {
        // Backend offline
      }
    })
  );

  if (allExecuted.length > 0) {
    return allExecuted;
  }

  // If no executed tests recorded yet, return clean initial test candidate list
  return [
    { id: 'TC-001', agent: 'UART Agent', name: 'Baudrate Tolerance & FIFO Stress', type: 'Stress', status: 'NOT RUN', severity: 'High', startTime: '-', duration: '-', pins: 'PA9/PA10' },
    { id: 'TC-002', agent: 'I2C Agent', name: 'Clock Stretch & ACK Verification', type: 'Functional', status: 'NOT RUN', severity: 'Critical', startTime: '-', duration: '-', pins: 'PB6/PB7' },
    { id: 'TC-003', agent: 'SPI Agent', name: 'Full Duplex High-Speed Transfer', type: 'Performance', status: 'NOT RUN', severity: 'Medium', startTime: '-', duration: '-', pins: 'PA5/PA6/PA7' },
    { id: 'TC-004', agent: 'CAN Agent', name: 'Bus Off Recovery & Error Frames', type: 'Robustness', status: 'NOT RUN', severity: 'High', startTime: '-', duration: '-', pins: 'PB8/PB9' },
    { id: 'TC-005', agent: 'GPIO Agent', name: 'Interrupt Latency & Pin Toggling', type: 'Functional', status: 'NOT RUN', severity: 'Low', startTime: '-', duration: '-', pins: 'PC13/PA0' },
    { id: 'TC-006', agent: 'Ethernet Agent', name: 'MAC Filter & PHY Handshake', type: 'Functional', status: 'NOT RUN', severity: 'Medium', startTime: '-', duration: '-', pins: 'RMII_TXD/RXD' },
    { id: 'TC-007', agent: 'ADC Agent', name: '12-Bit Analog Sampling & VREF Calibration', type: 'Functional', status: 'NOT RUN', severity: 'High', startTime: '-', duration: '-', pins: 'PA0/PA1' },
    { id: 'TC-008', agent: 'DAC Agent', name: 'Analog Wave Generation & Linearity', type: 'Performance', status: 'NOT RUN', severity: 'Medium', startTime: '-', duration: '-', pins: 'PA4/PA5' },
    { id: 'TC-009', agent: 'PWM Agent', name: 'Variable Frequency & Complementary Deadtime', type: 'Functional', status: 'NOT RUN', severity: 'High', startTime: '-', duration: '-', pins: 'PA8/PA9' }
  ];
};

export const getTestResults = () => cached('getTestResults', 4000, _getTestResults);
const _getTestResults = async () => {
  let passed = 0;
  let failed = 0;
  let blocked = 0;
  const failedIPs = [];
  const recentFailures = [];

  await Promise.all(
    AGENTS_CONFIG.map(async (agent) => {
      try {
        const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/summary`, {
          signal: AbortSignal.timeout(1500)
        });
        if (res.ok) {
          const data = await res.json();
          passed += data.passed || 0;
          failed += data.failed || 0;
          blocked += data.blocked || 0;
          if ((data.failed || 0) > 0) {
            failedIPs.push(agent.name);
            let pulledRealFailures = false;
            try {
              const testsRes = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/tests`, {
                signal: AbortSignal.timeout(1500)
              });
              if (testsRes.ok) {
                const testsJson = await testsRes.json();
                const failingRows = (testsJson.tests || []).filter(
                  t => String(t.status || '').toUpperCase() === 'FAIL'
                );
                failingRows.slice(0, 5).forEach(t => {
                  recentFailures.push({
                    id: t.id || t.tc_id || `${agent.slug.toUpperCase()}`,
                    name: t.name || t.title || `${agent.name} failure`,
                    reason: t.error || t.reason || t.actual_output || ''
                  });
                });
                pulledRealFailures = failingRows.length > 0;
              }
            } catch (e) {}
            if (!pulledRealFailures) {
              recentFailures.push({
                id: agent.slug.toUpperCase(),
                name: `${agent.name} (${data.failed} failed)`
              });
            }
          }
        }
      } catch (e) {
        // Backend offline
      }
    })
  );

  const total = passed + failed + blocked;
  const coverage = total > 0 ? Number(((passed / total) * 100).toFixed(1)) : 0;

  return {
    chartData: [
      { name: 'Pass', value: passed, color: '#22c55e' },
      { name: 'Fail', value: failed, color: '#ef4444' },
      { name: 'Blocked', value: blocked, color: '#f59e0b' }
    ],
    coverage,
    failedIPs,
    recentFailures
  };
};

export const getSystemInfo = async () => {
  const board = await scanConnectedBoard().catch(() => null);
  const connected = board?.status === 'HARDWARE_DETECTED';
  return {
    boardName: board?.boardName || 'No Hardware Connected',
    socName: board?.targetMcu || 'None Detected',
    connectionType: board?.interface || 'Disconnected',
    comPort: board?.comPort || 'None',
    detectionMethod: board?.detectionMethod || (connected ? 'SWD Probe' : 'No Probe'),
    uniqueId: board?.uniqueId || board?.probeId || 'N/A',
    connected,
  };
};

export const getLogs = async () => {
  return [];
};

export const getAIAnalysis = () => cached('getAIAnalysis', 5500, _getAIAnalysis);
const _getAIAnalysis = async () => {
  // Query live AI analysis across all agents
  for (const agent of AGENTS_CONFIG) {
    try {
      const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/analysis`, {
        signal: AbortSignal.timeout(1500)
      });
      if (res.ok) {
        const data = await res.json();
        if (data && data.confidence > 0) {
          return {
            detectedIssue: data.detectedIssue || "No anomaly detected",
            rootCause: data.rootCause || "System parameters nominal",
            suggestedFix: data.suggestedFix || "No action needed",
            confidence: data.confidence || 95,
            relatedLogs: data.relatedLogs || [],
            affectedIP: data.affectedIP || agent.name,
            severity: data.severity || "Low"
          };
        }
      }
    } catch (e) {
      // agent offline
    }
  }

  return {
    detectedIssue: "Run validation suite to generate live AI telemetry analysis.",
    rootCause: "Awaiting test execution results from target MCU.",
    suggestedFix: "Click 'Run Suite' or 'Generate & Dump Test Suite' to start validation.",
    confidence: 0,
    relatedLogs: [],
    affectedIP: "System",
    severity: "None"
  };
};

/**
 * Trigger Real-time AI Root Cause Analysis on an error log or test failure.
 */
export const analyzeRealtimeError = async ({
  errorMessage,
  errorLog = '',
  targetMcu = '',
  affectedIp = '',
  enginePreference = null,
  context = {}
}) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ai/rca/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        error_message: errorMessage,
        error_log: errorLog,
        target_mcu: targetMcu,
        affected_ip: affectedIp,
        engine_preference: enginePreference,
        context
      })
    });
    if (res.ok) {
      return await res.json();
    }
  } catch (err) {
    console.warn('AI RCA analysis error:', err);
  }
  return null;
};

/**
 * Send an interactive chat message to the embedded AI Assistant.
 */
export const sendAIChatMessage = async (messages, systemContext = '', enginePreference = null) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ai/rca/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages,
        system_context: systemContext,
        engine_preference: enginePreference
      })
    });
    if (res.ok) {
      return await res.json();
    }
  } catch (err) {
    console.warn('AI Chat error:', err);
  }
  return {
    response: "AI Assistant temporarily unreachable. Please check backend connection.",
    provider: "Offline",
    model: "None"
  };
};

/**
 * Get AI RCA engine status, active models, and provider status.
 */
export const getAIRCAStatus = async () => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ai/rca/status`, {
      signal: AbortSignal.timeout(2000)
    });
    if (res.ok) {
      return await res.json();
    }
  } catch (err) {
    // fallback
  }
  return {
    mode: 'offline',
    active_provider: 'none',
    active_model: 'Engine Offline',
    groq: { available: false },
    ollama: { available: false }
  };
};

/**
 * Set AI RCA provider mode ('auto', 'online', 'local') and model.
 */
export const setAIRCAMode = async (mode, model = null) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ai/rca/mode`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode, model })
    });
    if (res.ok) {
      return await res.json();
    }
  } catch (err) {
    console.warn('Set AI RCA mode error:', err);
  }
  return null;
};

export const generateReport = async () => {
  try {
    const [summary, board, rawTests] = await Promise.all([
      getDashboardSummary().catch(() => ({ totalTests: 0, passedTests: 0, failedTests: 0, blockedTests: 0, passRate: 0 })),
      scanConnectedBoard().catch(() => ({ boardName: 'No Hardware Probe Detected', targetMcu: 'No Target Detected', comPort: 'N/A', interface: 'Disconnected' })),
      getTestExecution().catch(() => [])
    ]);
    const tests = Array.isArray(rawTests) ? rawTests.filter(t => t.status && t.status !== 'NOT RUN') : [];

    const reportDate = new Date().toLocaleString();
    const testRowsHtml = (tests.length > 0 ? tests : []).map(t => `
      <tr style="border-bottom: 1px solid #e2e8f0;">
        <td style="padding: 8px 12px; font-family: monospace; font-weight: bold;">${t.id || 'TC'}</td>
        <td style="padding: 8px 12px; font-weight: 600;">${t.agent || 'Agent'}</td>
        <td style="padding: 8px 12px;">${t.type || 'Functional'}</td>
        <td style="padding: 8px 12px; font-weight: bold; color: ${t.status === 'PASS' ? '#16a34a' : t.status === 'FAIL' ? '#dc2626' : '#d97706'};">${t.status || 'NOT RUN'}</td>
        <td style="padding: 8px 12px; font-family: monospace;">${t.pins || 'Configured'}</td>
        <td style="padding: 8px 12px;">${t.duration || '-'}</td>
      </tr>
    `).join('');

    const htmlContent = `
      <!DOCTYPE html>
      <html>
      <head>
        <title>MCU BSP Validation Report - ${reportDate}</title>
        <style>
          body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #1e293b; margin: 0; padding: 24px; }
          .header { border-bottom: 2px solid #2563eb; padding-bottom: 16px; margin-bottom: 24px; display: flex; justify-content: space-between; align-items: flex-start; }
          .title { font-size: 24px; font-weight: bold; color: #0f172a; margin: 0; }
          .subtitle { font-size: 14px; color: #64748b; margin-top: 4px; }
          .meta-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }
          .meta-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 16px; }
          .meta-label { font-size: 12px; color: #64748b; font-weight: 500; text-transform: uppercase; }
          .meta-value { font-size: 20px; font-weight: bold; color: #0f172a; margin-top: 4px; }
          table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 16px; }
          th { background: #f1f5f9; padding: 10px 12px; text-align: left; font-weight: 600; color: #334155; border-bottom: 2px solid #cbd5e1; }
          .no-print { margin-bottom: 20px; display: flex; gap: 12px; }
          .btn { background: #2563eb; color: white; border: none; padding: 8px 16px; border-radius: 6px; font-weight: 600; cursor: pointer; }
          @media print { .no-print { display: none; } body { padding: 0; } }
        </style>
      </head>
      <body>
        <div class="no-print">
          <button class="btn" onclick="window.print()">Print / Save as PDF</button>
          <button class="btn" style="background: #64748b;" onclick="window.close()">Close Window</button>
        </div>
        <div class="header">
          <div>
            <h1 class="title">MCU BSP/IP Validation Executive Report</h1>
            <div class="subtitle">Real-World Automated Hardware-in-the-Loop Test Report</div>
          </div>
          <div style="text-align: right; font-size: 13px; color: #64748b;">
            <div><strong>Generated:</strong> ${reportDate}</div>
            <div><strong>Environment:</strong> Hardware Connected (Real Mode)</div>
          </div>
        </div>

        <div class="meta-grid">
          <div class="meta-card">
            <div class="meta-label">Target MCU</div>
            <div class="meta-value" style="color: #2563eb;">${board?.targetMcu || 'No Target Detected'}</div>
          </div>
          <div class="meta-card">
            <div class="meta-label">Pass Rate</div>
            <div class="meta-value" style="color: ${summary.passRate >= 80 ? '#16a34a' : '#dc2626'};">${summary.passRate}%</div>
          </div>
          <div class="meta-card">
            <div class="meta-label">Passed / Total</div>
            <div class="meta-value">${summary.passedTests} / ${summary.totalTests}</div>
          </div>
          <div class="meta-card">
            <div class="meta-label">Active Link / Port</div>
            <div class="meta-value" style="font-size: 15px;">${board?.comPort || 'Disconnected'} (${board?.interface || 'No Probe'})</div>
          </div>
        </div>

        <h3 style="margin-top: 24px; color: #0f172a;">Peripheral IP Test Suite Executions</h3>
        <table>
          <thead>
            <tr>
              <th>Test ID</th>
              <th>IP / Agent</th>
              <th>Category</th>
              <th>Result Status</th>
              <th>Hardware Pins</th>
              <th>Duration</th>
            </tr>
          </thead>
          <tbody>
            ${testRowsHtml}
          </tbody>
        </table>

        <div style="margin-top: 32px; padding-top: 16px; border-top: 1px solid #e2e8f0; font-size: 12px; color: #94a3b8; display: flex; justify-content: space-between;">
          <span>MCU BSP Validation Platform v2.1.1</span>
          <span>Authoritative Hardware Execution</span>
        </div>
      </body>
      </html>
    `;

    const printWin = window.open('', '_blank');
    if (printWin) {
      printWin.document.write(htmlContent);
      printWin.document.close();
      printWin.focus();
    }
    return { success: true };
  } catch (err) {
    console.error('Failed to generate report:', err);
    return { success: false, error: err.message };
  }
};

export const downloadLogs = async () => {
  try {
    const [board, summary, executedTests] = await Promise.all([
      scanConnectedBoard().catch(() => ({ boardName: 'No Hardware Probe Detected', targetMcu: 'No Target Detected', comPort: 'Disconnected', interface: 'Disconnected' })),
      getDashboardSummary().catch(() => ({ totalTests: 0, passedTests: 0, failedTests: 0, blockedTests: 0 })),
      getTestExecution().catch(() => [])
    ]);

    const timestamp = new Date().toISOString();
    let logLines = [
      "================================================================================",
      "                MCU BSP/IP VALIDATION PLATFORM - TELEMETRY LOG ARCHIVE          ",
      "================================================================================",
      `Export Timestamp : ${timestamp}`,
      `Target Board     : ${board?.boardName || 'No Hardware Probe Detected'}`,
      `Target MCU       : ${board?.targetMcu || 'No Target Detected'}`,
      `Hardware Link    : ${board?.interface || 'Disconnected'} (${board?.comPort || 'N/A'})`,
      `Summary Statistics: Total: ${summary?.totalTests || 0} | Passed: ${summary?.passedTests || 0} | Failed: ${summary?.failedTests || 0}`,
      "--------------------------------------------------------------------------------",
      "[SYSTEM] Real-world hardware validation session active.",
      "[AUTODETECT] Scanned physical USB bus and debug probes."
    ];

    const cachedLogsStr = typeof window !== 'undefined' ? localStorage.getItem('mcu_recent_logs') : null;
    if (cachedLogsStr) {
      try {
        const cached = JSON.parse(cachedLogsStr);
        if (Array.isArray(cached) && cached.length > 0) {
          logLines.push("--------------------- RECENT SESSION TELEMETRY ----------------------");
          cached.forEach(c => {
            logLines.push(`[${c.timestamp || 'LOG'}] [${c.agent || 'SYSTEM'}] [${c.level || 'INFO'}] ${c.message}`);
          });
        }
      } catch (e) {}
    }

    const liveExecuted = Array.isArray(executedTests) ? executedTests.filter(t => t.status && t.status !== 'NOT RUN') : [];
    logLines.push("--------------------------------------------------------------------------------");
    if (liveExecuted.length === 0) {
      logLines.push("[TELEMETRY] No live executed test records found in active agent backends.");
    } else {
      logLines.push(`[TELEMETRY] Executed Test Records (${liveExecuted.length}):`);
      liveExecuted.forEach(t => {
        const line = `  [${t.status}] ${t.id || 'TC'} | ${t.agent || t.ip || 'Agent'} | ${t.name || ''} | dur=${t.duration || '-'} | detail=${t.actual || t.error || t.message || '-'}`;
        logLines.push(line);
      });
    }
    logLines.push("[END OF LOG EXPORT]");

    const blob = new Blob([logLines.join("\r\n")], { type: "text/plain;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `mcu_validation_logs_${Date.now()}.log`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    return { success: true };
  } catch (err) {
    console.error('Failed to download logs:', err);
    return { success: false, error: err.message };
  }
};

export const exportCSV = async () => {
  try {
    const tests = await getTestExecution().catch(() => []);
    const csvRows = [
      ['Test ID', 'Agent Name', 'Category', 'Status', 'Severity', 'Hardware Pins', 'Duration', 'Timestamp']
    ];

    const now = new Date().toISOString();
    if (tests && tests.length > 0) {
      tests.forEach(t => {
        csvRows.push([
          t.id || 'TC',
          t.agent || 'General',
          t.type || 'Functional',
          t.status || 'NOT RUN',
          t.severity || 'Medium',
          t.pins || 'Configured',
          t.duration || '-',
          t.startTime && t.startTime !== '-' ? t.startTime : now
        ]);
      });
    } else {
      AGENTS_CONFIG.forEach((ag, idx) => {
        csvRows.push([
          `TC-${101 + idx}`,
          ag.name,
          ag.type,
          'NOT RUN',
          'High',
          ag.defaultPins,
          '-',
          now
        ]);
      });
    }

    const csvContent = csvRows
      .map(row => row.map(cell => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\r\n');

    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `mcu_validation_results_${Date.now()}.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    return { success: true };
  } catch (err) {
    console.error('Failed to export CSV:', err);
    return { success: false, error: err.message };
  }
};

let _inFlightStatusScan = null;
let _inFlightForceScan = null;

export const scanConnectedBoard = (forceRescan = false) =>
  forceRescan ? _scanConnectedBoard(true) : cached('board', 2500, () => _scanConnectedBoard(false));
const _scanConnectedBoard = async (forceRescan = false) => {
  if (!forceRescan && _inFlightStatusScan) {
    return _inFlightStatusScan;
  }
  if (forceRescan && _inFlightForceScan) {
    return _inFlightForceScan;
  }

  const runScan = async () => {
    // If not forcing a full hardware scan, read fast cached watcher state (<10ms)
    if (!forceRescan) {
      const statusUrls = [
        `${API_BASE}:8012/api/flasher/status`,
        `http://127.0.0.1:8012/api/flasher/status`,
        `http://localhost:8012/api/flasher/status`
      ];

      for (const sUrl of statusUrls) {
        try {
          const statusRes = await fetch(sUrl, {
            signal: AbortSignal.timeout(1500)
          });
          if (statusRes.ok) {
            const data = await statusRes.json();
            const b = data?.board || data?.activeBoard;
            if (b && b.status) {
              return b;
            }
          }
        } catch (e) {
          // try next status url
        }
      }
      // Background watcher keeps /status updated every 3s; do not slam /scan-board if /status failed on non-forced poll
      return {
        status: "BACKEND_OFFLINE",
        boardName: "Backend Offline",
        targetMcu: "Start flasher-ai-agent backend to detect hardware",
        interface: "Disconnected",
        comPort: "Disconnected",
        connectionType: "Offline",
        detectedIPs: [],
        pinMap: {},
        detectionLog: ["Waiting for flasher-ai-agent microservice status..."]
      };
    }

    // Explicit user rescan (forceRescan=true): probe real hardware bus directly
    const urls = [
      `${API_BASE}:8012/api/flasher/scan-board`,
      `http://127.0.0.1:8012/api/flasher/scan-board`,
      `http://localhost:8012/api/flasher/scan-board`
    ];

    for (const url of urls) {
      try {
        const res = await fetch(url, {
          signal: AbortSignal.timeout(4500)
        });
        if (res.ok) {
          const data = await res.json();
          if (data && data.board) {
            return data.board;
          }
        }
      } catch (e) {
        // try next url
      }
    }

    return {
      status: "BACKEND_OFFLINE",
      boardName: "Backend Offline",
      targetMcu: "Start flasher-ai-agent backend to detect hardware",
      interface: "Disconnected",
      comPort: "Disconnected",
      connectionType: "Offline",
      detectedIPs: [],
      pinMap: {},
      detectionLog: ["Backend offline - initializing background microservices..."]
    };
  };

  const promise = runScan().finally(() => {
    if (forceRescan) {
      _inFlightForceScan = null;
    } else {
      _inFlightStatusScan = null;
    }
  });
  if (forceRescan) {
    _inFlightForceScan = promise;
  } else {
    _inFlightStatusScan = promise;
  }
  return promise;
};

export const rescanConnectedBoard = () => scanConnectedBoard(true);

/**
 * Subscribe to live board state changes via Server-Sent Events.
 * The backend watcher pushes updates every ~3s on hot-plug/unplug.
 */
export const subscribeBoardUpdates = (onUpdate) => {
  let es = null;
  let retryTimer = null;
  let isClosed = false;

  const streamUrls = [
    `${API_BASE}:8012/api/flasher/board-stream`,
    `http://127.0.0.1:8012/api/flasher/board-stream`,
    `http://localhost:8012/api/flasher/board-stream`
  ];
  let urlIndex = 0;

  const connect = () => {
    if (isClosed) return;
    try {
      const targetUrl = streamUrls[urlIndex % streamUrls.length];
      es = new EventSource(targetUrl);

      es.onmessage = (event) => {
        try {
          const board = JSON.parse(event.data);
          if (board && board.status) {
            onUpdate(board);
          }
        } catch (err) {
          console.warn('SSE parse error:', err);
        }
      };

      es.onerror = () => {
        if (es) {
          es.close();
          es = null;
        }
        urlIndex++;
        if (!isClosed) {
          retryTimer = setTimeout(connect, 2000);
        }
      };
    } catch (e) {
      urlIndex++;
      if (!isClosed) {
        retryTimer = setTimeout(connect, 2000);
      }
    }
  };

  connect();

  return () => {
    isClosed = true;
    if (retryTimer) clearTimeout(retryTimer);
    if (es) { es.close(); es = null; }
  };
};


export const flashFirmwareFile = async (file) => {
  try {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_BASE}:8012/api/flasher/flash`, {
      method: 'POST',
      body: formData
    });
    return await res.json();
  } catch (e) {
    console.warn("Flasher service error:", e);
    return {
      success: false,
      result: {
        status: "ERROR",
        message: `Flasher agent unreachable at port 8012. Start backends to flash hardware.`
      },
      logs: [
        `[ERROR] Could not connect to Flasher AI Agent on ${API_BASE}:8012`
      ]
    };
  }
};

export const generateAndDumpTestSuite = async (selectedIPs = [], specFiles = null) => {
  try {
    let res;
    const hasFiles = specFiles && (Array.isArray(specFiles) ? specFiles.length > 0 : true);
    if (hasFiles) {
      const formData = new FormData();
      formData.append('selectedIPs', JSON.stringify(selectedIPs));
      const fileList = Array.isArray(specFiles) ? specFiles : [specFiles];
      fileList.forEach(file => {
        formData.append('spec_files', file);
        formData.append('spec_file', file);
      });
      res = await fetch(`${API_BASE}:8012/api/flasher/generate-and-dump`, {
        method: 'POST',
        body: formData
      });
    } else {
      res = await fetch(`${API_BASE}:8012/api/flasher/generate-and-dump`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ selectedIPs })
      });
    }
    return await res.json();
  } catch (e) {
    console.warn("Flasher backend offline:", e);
    return {
      success: false,
      flashResult: {
        status: "ERROR",
        message: "Flasher AI Agent backend offline. Start with: python start_all_agents.py --mode real"
      },
      logs: [
        `[ERROR] Could not connect to Flasher AI Agent on ${API_BASE}:8012`
      ]
    };
  }
};

/**
 * Fetch active AI Engine status across backends (online/offline/auto, model name, provider).
 */
export const getAIEngineStatus = async () => {
  const candidateEndpoints = [
    `${API_BASE}:8000/api/uart/engine/status`,
    `${API_BASE}:8012/api/ai/rca/status`,
    `${API_BASE}:8001/api/spi/engine/status`
  ];

  try {
    const data = await Promise.any(
      candidateEndpoints.map(async (url) => {
        const res = await fetch(url, { signal: AbortSignal.timeout(2500) });
        if (!res.ok) throw new Error('Endpoint not ready');
        return await res.json();
      })
    );
    if (data) {
      const rawMode = data.engine_mode || data.mode || 'auto';
      const normalizedMode = rawMode === 'local' ? 'offline' : rawMode;
      return {
        engineMode: normalizedMode,
        activeProvider: data.active_provider || 'groq',
        isOnline: data.is_online ?? (data.active_provider === 'groq'),
        modelName: data.model || data.active_model || 'openai/gpt-oss-20b',
        groqAvailable: data.groq_available ?? (data.groq?.available ?? false),
        ollamaAvailable: data.ollama_available ?? (data.ollama?.available ?? false)
      };
    }
  } catch (e) {
    // Endpoints not yet ready
  }

  // Fallback if backends haven't responded yet
  const savedMode = (typeof window !== 'undefined' ? localStorage.getItem('mcu_ai_engine_mode') : null) || 'auto';
  const isOnline = typeof navigator !== 'undefined' ? navigator.onLine : true;
  return {
    engineMode: savedMode,
    activeProvider: savedMode === 'offline' ? 'ollama' : (isOnline ? 'groq' : 'ollama'),
    isOnline: isOnline,
    modelName: savedMode === 'offline' ? 'qwen3.5:4b' : 'openai/gpt-oss-20b',
    groqAvailable: isOnline,
    ollamaAvailable: savedMode === 'offline'
  };
};

/**
 * Broadcast selected AI Engine mode ('auto' | 'online' | 'offline') to all agent backends.
 */
export const setAIEngineMode = async (mode) => {
  if (typeof window !== 'undefined') {
    localStorage.setItem('mcu_ai_engine_mode', mode);
  }
  
  const updatePromises = AGENTS_CONFIG.map(async (agent) => {
    try {
      const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/engine/mode`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode }),
        signal: AbortSignal.timeout(1200)
      });
      if (res.ok) return await res.json();
    } catch (e) {
      // ignore offline agent
    }
  });

  // Also broadcast to Flasher AI RCA engine on port 8012
  updatePromises.push((async () => {
    try {
      await fetch(`${API_BASE}:8012/api/ai/rca/mode`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode: mode === 'offline' ? 'local' : mode }),
        signal: AbortSignal.timeout(1200)
      });
    } catch (e) {}
  })());

  await Promise.all(updatePromises);
  return await getAIEngineStatus();
};

/**
 * Fetch genuine physical loopback telemetry results reported directly from MCU silicon.
 */
export const getMCUTelemetryResults = () => cached('getMCUTelemetryResults', 3000, _getMCUTelemetryResults);
const _getMCUTelemetryResults = async () => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/flasher/telemetry/results`, {
      signal: AbortSignal.timeout(2000)
    });
    if (res.ok) return await res.json();
  } catch (e) {
    console.warn("Could not fetch MCU telemetry results:", e);
  }
  return { firmwareFlashed: false, ipResults: {}, rawLogs: [] };
};


// ─────────────────────────────────────────────────────────────────────────────
// Embedded IDE, Compilation & AI Code Intelligence API
// ─────────────────────────────────────────────────────────────────────────────

export const compileIDECode = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/compile`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(60000)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    return { success: false, output: `Compilation Request Failed: ${e.message}`, errors: [e.message], warnings: [] };
  }
};

export const dumpIDEFirmware = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/dump`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(30000)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    return { success: false, message: `Dump Failed: ${e.message}`, logs: [`[ERROR] ${e.message}`] };
  }
};

export const runIDEPython = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/run-python`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(20000)
    });
    return await res.json();
  } catch (e) {
    return { success: false, stdout: '', stderr: e.message, return_code: -1 };
  }
};

export const analyzeAndFixIDECode = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/analyze-and-fix`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(180000)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    return {
      issues: [{
        title: "Analysis Connection Error",
        severity: "warning",
        file: payload.active_file || "main.c",
        line: 1,
        description: e.message,
        fix: "Verify backend server (port 8012) and AI model are responsive, then retry."
      }],
      summary: `Could not reach AI engine (${e.message}).`,
      fixed_code: null
    };
  }
};

export const optimizeIDECode = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/optimize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(180000)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    return {
      optimizations: [{
        technique: "Optimization Connection Error",
        impact: "N/A",
        explanation: e.message
      }],
      projected_gain: `Unavailable (${e.message})`,
      optimized_code: null
    };
  }
};

export const getIDETemplates = async () => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/templates`, { signal: AbortSignal.timeout(3000) });
    if (res.ok) return await res.json();
  } catch (e) {}
  return { templates: {} };
};

export const getIDEMCUSpecs = async () => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/mcu-specs`, { signal: AbortSignal.timeout(3000) });
    if (res.ok) return await res.json();
  } catch (e) {}
  return { specs: {} };
};

export const getAgentsList = () => AGENTS_CONFIG;

export const runIDEPreflight = async (payload) => {
  const res = await fetch(`${API_BASE}:8012/api/ide/preflight`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(5000)
  });
  if (!res.ok) throw new Error(`Pre-flight audit HTTP ${res.status}`);
  return await res.json();
};

export const getDebugStatus = async () => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/debug/status`, { signal: AbortSignal.timeout(5000) });
    if (res.ok) return await res.json();
  } catch (e) {}
  return { probe_connected: false, error: 'Debugger backend offline' };
};

export const getDebugRegisters = async (peripheral = null, halt = true) => {
  const params = new URLSearchParams();
  if (peripheral) params.set('peripheral', peripheral);
  params.set('halt', halt ? 'true' : 'false');
  const res = await fetch(`${API_BASE}:8012/api/debug/registers?${params.toString()}`, {
    signal: AbortSignal.timeout(10000)
  });
  if (!res.ok) throw new Error(`Debug registers HTTP ${res.status}`);
  return await res.json();
};

export const controlDebugTarget = async (action) => {
  const res = await fetch(`${API_BASE}:8012/api/debug/control`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action }),
    signal: AbortSignal.timeout(8000)
  });
  if (!res.ok) throw new Error(`Debug control HTTP ${res.status}`);
  return await res.json();
};

export const analyzeDebugFault = async (elfPath = null) => {
  const res = await fetch(`${API_BASE}:8012/api/debug/fault-analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ elf_path: elfPath || undefined }),
    signal: AbortSignal.timeout(10000)
  });
  if (!res.ok) throw new Error(`Fault analyze HTTP ${res.status}`);
  return await res.json();
};

export const readDebugMemory = async (address = '0x20000000', words = 16) => {
  const params = new URLSearchParams({ address: String(address), words: String(words) });
  const res = await fetch(`${API_BASE}:8012/api/debug/memory?${params.toString()}`, {
    signal: AbortSignal.timeout(8000)
  });
  if (!res.ok) throw new Error(`Debug memory HTTP ${res.status}`);
  return await res.json();
};

export const readDebugRTT = async (searchAddr = '0x20000000', searchSize = '0x5000') => {
  const params = new URLSearchParams({ search_addr: String(searchAddr), search_size: String(searchSize) });
  const res = await fetch(`${API_BASE}:8012/api/debug/rtt?${params.toString()}`, {
    signal: AbortSignal.timeout(8000)
  });
  if (!res.ok) throw new Error(`RTT read HTTP ${res.status}`);
  return await res.json();
};

export const uploadDebugSVD = async (file) => {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API_BASE}:8012/api/debug/svd-upload`, {
    method: 'POST',
    body: form,
    signal: AbortSignal.timeout(10000)
  });
  if (!res.ok) throw new Error(`SVD upload HTTP ${res.status}`);
  return await res.json();
};

export const writeDebugRegister = async (address, value, verify = true) => {
  const res = await fetch(`${API_BASE}:8012/api/debug/register-write`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ address: String(address), value: String(value), verify }),
    signal: AbortSignal.timeout(8000)
  });
  if (!res.ok) throw new Error(`Register write HTTP ${res.status}`);
  return await res.json();
};

export const sendDebugRTT = async (text) => {
  const res = await fetch(`${API_BASE}:8012/api/debug/rtt-send`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: String(text ?? '') }),
    signal: AbortSignal.timeout(8000)
  });
  if (!res.ok) throw new Error(`RTT send HTTP ${res.status}`);
  return await res.json();
};

export const getDebugSWO = async (enable = false, baudHz = 2000000, sysclkHz = 72000000) => {
  const params = new URLSearchParams({
    enable: enable ? 'true' : 'false',
    baud_hz: String(baudHz),
    sysclk_hz: String(sysclkHz)
  });
  const res = await fetch(`${API_BASE}:8012/api/debug/swo?${params.toString()}`, {
    signal: AbortSignal.timeout(8000)
  });
  if (!res.ok) throw new Error(`SWO/ITM HTTP ${res.status}`);
  return await res.json();
};

export const sampleDebugSignals = async ({
  addresses = ['0x40010808', '0x4001100C'],
  sampleCount = 32,
  intervalMs = 5.0,
  bitMask = 0xFFFF,
  bitNames = null
} = {}) => {
  const res = await fetch(`${API_BASE}:8012/api/debug/sample`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      addresses,
      sample_count: sampleCount,
      interval_ms: intervalMs,
      bit_mask: bitMask,
      bit_names: bitNames || undefined
    }),
    signal: AbortSignal.timeout(15000)
  });
  if (!res.ok) throw new Error(`Signal capture HTTP ${res.status}`);
  return await res.json();
};

export const uploadPackOrSVD = async (file, overrides = {}) => {
  const form = new FormData();
  form.append('file', file);
  ['mcu_name', 'flash_kb', 'ram_kb', 'flash_origin', 'ram_origin', 'arch', 'freq_mhz'].forEach((k) => {
    if (overrides[k] !== undefined && overrides[k] !== null && overrides[k] !== '') {
      form.append(k, String(overrides[k]));
    }
  });
  const res = await fetch(`${API_BASE}:8012/api/ide/pack-upload`, {
    method: 'POST',
    body: form,
    signal: AbortSignal.timeout(20000)
  });
  if (!res.ok) throw new Error(`Pack/SVD upload HTTP ${res.status}`);
  return await res.json();
};

export const getPinmuxSchedule = async (targets, targetMcu = 'STM32F103xE', pinOverrides = null) => {
  const res = await fetch(`${API_BASE}:8012/api/pinmux/schedule`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      targets,
      target_mcu: targetMcu,
      pin_overrides: pinOverrides || undefined
    }),
    signal: AbortSignal.timeout(8000)
  });
  if (!res.ok) throw new Error(`Pinmux schedule HTTP ${res.status}`);
  return await res.json();
};

export const getIPInstances = async (slug, mcu = 'STM32F103xE') => {
  const agent = AGENTS_CONFIG.find(a => a.slug === slug);
  if (!agent) return { slug, mcu, instances: [], online: false };
  try {
    const params = new URLSearchParams({ mcu: String(mcu || 'STM32F103xE') });
    const res = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/instances?${params.toString()}`, {
      signal: AbortSignal.timeout(2500)
    });
    if (res.ok) {
      const data = await res.json();
      return { ...data, online: true };
    }
  } catch (e) {}
  return { slug, mcu, instances: [], online: false };
};

export const getAgentTelemetrySamples = async (slug, port) => {
  try {
    const res = await fetch(`${API_BASE}:${port}/api/${slug}/telemetry/samples`, {
      signal: AbortSignal.timeout(3000)
    });
    if (res.ok) return await res.json();
  } catch (e) {}
  return { samples: [], total: 0 };
};

export const fetchAllAgentTestResults = async () => {
  const agents = [];
  const allTests = [];
  let total = 0;
  let passed = 0;
  let failed = 0;
  let blocked = 0;

  await Promise.all(
    AGENTS_CONFIG.map(async (agent) => {
      try {
        const [sumRes, testsRes] = await Promise.all([
          fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/summary`, { signal: AbortSignal.timeout(2000) }).catch(() => null),
          fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/tests`, { signal: AbortSignal.timeout(2000) }).catch(() => null)
        ]);
        const sumData = sumRes && sumRes.ok ? await sumRes.json() : null;
        const testsData = testsRes && testsRes.ok ? await testsRes.json() : null;
        const tests = Array.isArray(testsData?.tests) ? testsData.tests : [];
        if (sumData || tests.length > 0) {
          const p = sumData?.passed ?? tests.filter(t => t.status === 'PASS').length;
          const f = sumData?.failed ?? tests.filter(t => t.status === 'FAIL').length;
          const b = sumData?.blocked ?? tests.filter(t => t.status === 'BLOCKED').length;
          const tot = sumData?.total ?? tests.length;
          total += tot;
          passed += p;
          failed += f;
          blocked += b;
          agents.push({ slug: agent.slug, name: agent.name, total: tot, passed: p, failed: f, blocked: b, tests });
          tests.forEach(t => allTests.push({ ...t, agent: t.agent || agent.name, slug: agent.slug }));
        }
      } catch (e) {}
    })
  );

  return {
    agents,
    tests: allTests,
    totals: { total, passed, failed, blocked },
    generated_at: new Date().toISOString()
  };
};

const _escapeXml = (val) => String(val ?? '')
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&apos;');

export const exportJUnitXMLReport = async () => {
  const snapshot = await fetchAllAgentTestResults();
  const suites = snapshot.agents.length > 0 ? snapshot.agents : [];
  const totalTests = snapshot.totals.total;
  const totalFailures = snapshot.totals.failed;
  const totalSkipped = snapshot.totals.blocked;

  const suiteXml = suites.map((s) => {
    const casesXml = (s.tests || []).map((t) => {
      const name = _escapeXml(t.name || t.id || 'test_case');
      const cls = _escapeXml(`mcu.${s.slug}`);
      const dur = parseFloat(String(t.duration || '0').replace(/[^0-9.]/g, '')) || 0;
      const st = String(t.status || '').toUpperCase();
      if (st === 'FAIL') {
        const msg = _escapeXml(t.actual || t.error || t.message || 'Validation failure');
        return `    <testcase classname="${cls}" name="${name}" time="${(dur / 1000).toFixed(4)}">\n      <failure message="${msg}">${msg}</failure>\n    </testcase>`;
      }
      if (st === 'BLOCKED' || st === 'SKIP') {
        const msg = _escapeXml(t.actual || t.error || 'Blocked: hardware not connected');
        return `    <testcase classname="${cls}" name="${name}" time="${(dur / 1000).toFixed(4)}">\n      <skipped message="${msg}" />\n    </testcase>`;
      }
      return `    <testcase classname="${cls}" name="${name}" time="${(dur / 1000).toFixed(4)}" />`;
    }).join('\n');
    return `  <testsuite name="${_escapeXml(s.name)}" tests="${s.total}" failures="${s.failed}" skipped="${s.blocked}">\n${casesXml}\n  </testsuite>`;
  }).join('\n');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<testsuites tests="${totalTests}" failures="${totalFailures}" skipped="${totalSkipped}">\n${suiteXml}\n</testsuites>\n`;

  const blob = new Blob([xml], { type: 'application/xml;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `mcu_validation_junit_${Date.now()}.xml`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);

  return { ok: true, total: totalTests, failures: totalFailures, blocked: totalSkipped, xml };
};

export const compareBaselineReport = async (baselinePayload) => {
  const current = await fetchAllAgentTestResults();
  const extractTests = (payload) => {
    if (!payload) return [];
    if (Array.isArray(payload.tests)) return payload.tests;
    if (Array.isArray(payload.results)) return payload.results;
    if (Array.isArray(payload.suites)) {
      return payload.suites.flatMap(s => (s.tests || []).map(t => ({ ...t, slug: t.slug || s.slug || s.agent })));
    }
    if (Array.isArray(payload.agents)) {
      return payload.agents.flatMap(a => (a.tests || []).map(t => ({ ...t, slug: t.slug || a.slug })));
    }
    return [];
  };

  const baselineTests = extractTests(baselinePayload);
  const keyFor = (t) => `${(t.slug || t.agent || '').toLowerCase()}::${t.id || t.name}`;
  const baseMap = new Map();
  baselineTests.forEach(t => baseMap.set(keyFor(t), String(t.status || 'UNKNOWN').toUpperCase()));

  const currMap = new Map();
  current.tests.forEach(t => currMap.set(keyFor(t), { status: String(t.status || 'UNKNOWN').toUpperCase(), item: t }));

  const regressions = [];
  const fixed = [];
  const newlyBlocked = [];
  const stillFailing = [];
  let unchangedPass = 0;

  currMap.forEach((currVal, key) => {
    const prevStatus = baseMap.get(key);
    const currStatus = currVal.status;
    if (!prevStatus) return;
    if (prevStatus === 'PASS' && currStatus === 'FAIL') regressions.push({ key, prev: prevStatus, curr: currStatus, test: currVal.item });
    else if (prevStatus === 'FAIL' && currStatus === 'PASS') fixed.push({ key, prev: prevStatus, curr: currStatus, test: currVal.item });
    else if (prevStatus !== 'BLOCKED' && currStatus === 'BLOCKED') newlyBlocked.push({ key, prev: prevStatus, curr: currStatus, test: currVal.item });
    else if (prevStatus === 'FAIL' && currStatus === 'FAIL') stillFailing.push({ key, prev: prevStatus, curr: currStatus, test: currVal.item });
    else if (prevStatus === 'PASS' && currStatus === 'PASS') unchangedPass += 1;
  });

  return {
    baselineCount: baselineTests.length,
    currentCount: current.tests.length,
    regressions,
    fixed,
    newlyBlocked,
    stillFailing,
    unchangedPass,
    currentTotals: current.totals
  };
};

/**
 * Discovers connected hardware debug probes across all backends
 * (PyOCD, SEGGER J-Link, ESPTool, OpenOCD, Serial ISP).
 */
export const fetchConnectedProbes = async () => {
  const urls = [
    `${API_BASE}:8012/api/flasher/probes`,
    `http://127.0.0.1:8012/api/flasher/probes`,
    `http://localhost:8012/api/flasher/probes`
  ];
  for (const url of urls) {
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(2000) });
      if (res.ok) {
        const data = await res.json();
        return data.probes || [];
      }
    } catch {
      // try next
    }
  }
  return [];
};

/**
 * Fetches status of the Multi-Architecture Toolchain Grid cross-compilers.
 */
export const fetchToolchains = async () => {
  const urls = [
    `${API_BASE}:8012/api/ide/toolchains`,
    `http://127.0.0.1:8012/api/ide/toolchains`,
    `http://localhost:8012/api/ide/toolchains`
  ];
  for (const url of urls) {
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(2000) });
      if (res.ok) {
        const data = await res.json();
        return data.toolchains || {};
      }
    } catch {
      // try next
    }
  }
  return {};
};

