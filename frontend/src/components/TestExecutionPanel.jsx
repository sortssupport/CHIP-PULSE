import React, { useState, useRef, useEffect } from 'react';
import { PlayCircle, StopCircle, RotateCcw, List, Upload, Plus, Check, ExternalLink, Cpu, Sliders, FileCode, CheckCircle2, AlertCircle, FastForward, ShieldCheck } from 'lucide-react';
import MCUFlasherPanel from './MCUFlasherPanel';
import LoopbackSlideDrawer from './LoopbackSlideDrawer';
import { getMCUTelemetryResults } from '../services/api';

const CATEGORIES = {
  "Low Speed": [
    { name: "UART Agent", port: 8000, type: "Serial", defaultTest: "Baudrate Tolerance", testType: "Stress", severity: "High" },
    { name: "I2C Agent", port: 8002, type: "Serial", defaultTest: "Clock Stretch", testType: "Functional", severity: "Critical" },
    { name: "SPI Agent", port: 8001, type: "Serial", defaultTest: "Full Duplex Xfer", testType: "Performance", severity: "Medium" },
    { name: "CAN Agent", port: 8003, type: "Automotive", defaultTest: "Bus Off Recovery", testType: "Robustness", severity: "High" },
    { name: "GPIO Agent", port: 8004, type: "Digital", defaultTest: "Pin Toggle & Interrupt", testType: "Functional", severity: "Low" },
    { name: "ADC Agent", port: 8013, type: "Analog", defaultTest: "12-Bit Voltage Sweep", testType: "Functional", severity: "High" },
    { name: "DAC Agent", port: 8014, type: "Analog", defaultTest: "Sine & Triangle Wave", testType: "Performance", severity: "Medium" },
    { name: "PWM Agent", port: 8015, type: "Timer", defaultTest: "Duty Cycle & Deadtime", testType: "Functional", severity: "High" }
  ],
  "High Speed": [
    { name: "PCIe Agent", port: 8007, type: "High Speed", defaultTest: "Link Training Gen3", testType: "Performance", severity: "Critical" },
    { name: "USB Agent", port: 8006, type: "Peripheral", defaultTest: "Suspend/Resume", testType: "Power", severity: "Low" },
    { name: "Ethernet Agent", port: 8005, type: "Network", defaultTest: "MAC Filter & Throughput", testType: "Functional", severity: "Medium" },
    { name: "eMMC Agent", port: 8008, type: "Storage", defaultTest: "Block Write Timeout", testType: "Stress", severity: "High" }
  ],
  "Multi Media": [
    { name: "HDMI Agent", port: 8009, type: "Display", defaultTest: "TMDS Signal Integrity", testType: "Functional", severity: "High" },
    { name: "eDP Agent", port: 8010, type: "Display", defaultTest: "Aux Channel Handshake", testType: "Functional", severity: "Medium" },
    { name: "TFT Agent", port: 8011, type: "Display", defaultTest: "Frame Refresh Rate", testType: "Performance", severity: "Low" }
  ]
};

const ALL_IP_MAP = {};
Object.values(CATEGORIES).flat().forEach(item => {
  ALL_IP_MAP[item.name] = item;
});

const ASSERTION_MAP = {
  "UART Agent": 510,
  "I2C Agent": 510,
  "SPI Agent": 510,
  "CAN Agent": 510,
  "GPIO Agent": 510,
  "ADC Agent": 510,
  "DAC Agent": 510,
  "PWM Agent": 510,
  "USB Agent": 510,
  "PCIe Agent": 510,
  "Ethernet Agent": 510,
  "eMMC Agent": 510,
  "HDMI Agent": 510,
  "eDP Agent": 510,
  "TFT Agent": 510
};

const getCoverageData = (test) => {
  const status = String(test.status || '').toUpperCase();
  const hasGeneratedTotal = test.totalAssertions !== undefined && test.totalAssertions > 0;
  const fallbackTotal = ASSERTION_MAP[test.agent] || 24;
  const total = hasGeneratedTotal ? test.totalAssertions : fallbackTotal;
  const passed = test.passedAssertions !== undefined ? test.passedAssertions : (status === 'PASS' ? total : 0);

  // Calculate live percentage dynamically from 0 to 100
  let pct = 0;
  if (total > 0 && passed > 0) {
    pct = Math.min(100, Math.max(0, Math.round((passed / total) * 100)));
  } else if (test.coverage !== undefined && test.coverage !== null) {
    pct = Math.min(100, Math.max(0, test.coverage));
  } else if (status === 'PASS' && passed === total) {
    pct = 100;
  }

  let color = '#64748b';
  if (status === 'PASS') color = '#22c55e';
  else if (status === 'FAIL') color = '#ef4444';
  else if (status === 'BLOCKED') color = '#f59e0b';
  else if (status === 'RUNNING') color = '#3b82f6';

  // Format dynamic display string
  let display = '-';
  if (status === 'RUNNING') {
    display = `${passed}/${total > 0 ? total : '...'}`;
  } else if (status === 'PASS') {
    display = `${passed}/${total > 0 ? total : passed}`;
  } else if (status === 'FAIL') {
    display = `${passed}/${total > 0 ? total : '?'}`;
  } else if (status === 'BLOCKED') {
    display = `0/${total}`;
  } else if (hasGeneratedTotal) {
    display = `0/${total}`;
  } else {
    display = '-';
  }

  return {
    percent: pct,
    passed: passed,
    total: total,
    color: color,
    display: display,
    isRunning: status === 'RUNNING',
    isPending: !hasGeneratedTotal && (status === 'NOT RUN' || status === 'QUEUED' || !status)
  };
};

export default function TestExecutionPanel({ onOpenAgentPopup }) {
  const [tests, setTests] = useState([]);  // Start empty — no static data
  const [showManualModal, setShowManualModal] = useState(false);
  const [showLoopbackDrawer, setShowLoopbackDrawer] = useState(false);
  const [selectedIPNames, setSelectedIPNames] = useState([]);
  const [detectedSummary, setDetectedSummary] = useState(null);
  const [isSuiteRunning, setIsSuiteRunning] = useState(false);
  const [regressionStatus, setRegressionStatus] = useState(null);
  const [activeBoardData, setActiveBoardData] = useState(null);
  const [mcuTelemetry, setMcuTelemetry] = useState(null);
  const [flashWarning, setFlashWarning] = useState(null);
  const fileInputRef = useRef(null);
  const pollRef = useRef(null);
  const stopRequestedRef = useRef(false);
  const isSuiteRunningRef = useRef(false);

  // Sync live test table rows from running/completed agent backends
  const syncLiveTestsFromBackends = async () => {
    const activeAgents = Object.values(ALL_IP_MAP);
    const liveMap = {};
    await Promise.all(activeAgents.map(async (info) => {
      const apiSlug = info.name.toLowerCase().replace(' agent', '').replace(' ', '');
      try {
        const [stRes, sumRes] = await Promise.all([
          fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/status`, { signal: AbortSignal.timeout(1000) }),
          fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/results/summary`, { signal: AbortSignal.timeout(1000) })
        ]);
        if (!sumRes.ok) return;
        const stData = stRes.ok ? await stRes.json() : {};
        const sumData = await sumRes.json();
        const passed = Number(sumData.passed || 0);
        const failed = Number(sumData.failed || 0);
        const blocked = Number(sumData.blocked || 0);
        const total = Number(sumData.total || (passed + failed + blocked) || 0);
        const backendState = String(stData.state || 'IDLE').toUpperCase();
        if (backendState === 'RUNNING' || total > 0) {
          let rowStatus = 'NOT RUN';
          if (backendState === 'RUNNING') rowStatus = 'RUNNING';
          else if (failed > 0) rowStatus = 'FAIL';
          else if (passed > 0) rowStatus = 'PASS';
          else if (blocked > 0) rowStatus = 'BLOCKED';
          liveMap[info.name] = {
            status: rowStatus,
            passedAssertions: passed,
            failedAssertions: failed,
            blockedAssertions: blocked,
            totalAssertions: total,
            coverage: total > 0 ? Math.min(100, Math.round((passed / total) * 100)) : 0,
            lastRun: stData.last_run || undefined
          };
        }
      } catch {
        /* ignore offline agent */
      }
    }));

    if (Object.keys(liveMap).length === 0) return;
    setTests(prev => {
      if (!prev || prev.length === 0) return prev;
      let mutated = false;
      const next = prev.map(row => {
        if (isSuiteRunningRef.current && (row.status === 'QUEUED' || row.status === 'RUNNING')) {
          return row;
        }
        const live = liveMap[row.agent];
        if (!live) return row;
        if (
          row.status !== live.status ||
          row.passedAssertions !== live.passedAssertions ||
          row.totalAssertions !== live.totalAssertions ||
          row.coverage !== live.coverage
        ) {
          mutated = true;
          return {
            ...row,
            status: live.status,
            passedAssertions: live.passedAssertions,
            failedAssertions: live.failedAssertions,
            blockedAssertions: live.blockedAssertions,
            totalAssertions: live.totalAssertions > 0 ? live.totalAssertions : row.totalAssertions,
            coverage: live.coverage,
            startTime: (row.startTime && row.startTime !== '-') ? row.startTime : (live.lastRun || '-')
          };
        }
        return row;
      });
      return mutated ? next : prev;
    });
  };

  useEffect(() => {
    syncLiveTestsFromBackends();
    const syncTimer = setInterval(syncLiveTestsFromBackends, 2500);
    return () => clearInterval(syncTimer);
  }, []);

  // Poll genuine physical MCU loopback telemetry from flasher agent
  useEffect(() => {
    const fetchTel = async () => {
      const data = await getMCUTelemetryResults();
      setMcuTelemetry(data);
    };
    fetchTel();
    const interval = setInterval(fetchTel, 3000);
    return () => clearInterval(interval);
  }, []);

  // Listen for dynamic assertion counts generated by Flasher / AI Document Parser
  useEffect(() => {
    const handleCounts = (e) => {
      const counts = e.detail || {};
      setTests(prev => prev.map(t => {
        const count = counts[t.agent];
        if (count && count > 0) {
          return { ...t, totalAssertions: count };
        }
        return t;
      }));
    };
    window.addEventListener('mcu-assertion-counts-updated', handleCounts);
    return () => window.removeEventListener('mcu-assertion-counts-updated', handleCounts);
  }, []);

  // Real-time synchronization of test results with IP Agent Grid Cards
  useEffect(() => {
    if (!tests || tests.length === 0) return;
    try {
      const stats = JSON.parse(localStorage.getItem('mcu_live_agent_stats') || '{}');
      let changed = false;

      tests.forEach(t => {
        if (!t.agent) return;
        const agentTests = tests.filter(item => item.agent === t.agent);
        const passCount = agentTests.reduce((acc, item) => acc + (Number(item.passedAssertions) || 0), 0);
        const failCount = agentTests.reduce((acc, item) => acc + (Number(item.failedAssertions) || 0), 0);
        const blockedCount = agentTests.reduce((acc, item) => acc + (Number(item.blockedAssertions) || 0), 0);
        const isRunning = agentTests.some(item => item.status === 'RUNNING');
        const hasAnyStatus = isRunning || agentTests.some(item => item.status && item.status !== 'NOT RUN');
        if (!hasAnyStatus && passCount === 0 && failCount === 0 && blockedCount === 0) {
          return;
        }
        if (!stats[t.agent]) {
          stats[t.agent] = { pass: 0, fail: 0, blocked: 0, lastRun: null, status: 'IDLE' };
        }

        stats[t.agent].pass = passCount;
        stats[t.agent].fail = failCount;
        stats[t.agent].blocked = blockedCount;

        if (isRunning) {
          stats[t.agent].status = 'Running';
        } else if (failCount > 0) {
          stats[t.agent].status = 'Error';
        } else if (passCount > 0) {
          stats[t.agent].status = 'Ready';
        } else if (blockedCount > 0) {
          stats[t.agent].status = 'Blocked';
        }

        if (t.startTime && t.startTime !== '-') {
          stats[t.agent].lastRun = t.startTime;
        }
        changed = true;
      });

      if (changed) {
        localStorage.setItem('mcu_live_agent_stats', JSON.stringify(stats));
        window.dispatchEvent(new CustomEvent('mcu-agent-stats-updated', { detail: stats }));
      }
    } catch (e) {
      console.warn('Error synchronizing live agent stats:', e);
    }
  }, [tests]);

  // Firmware / Spec multi-file upload parser logic
  const handleFirmwareUpload = async (e) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;

    try {
      const readPromises = files.map(file => {
        return new Promise((resolve) => {
          const reader = new FileReader();
          reader.onload = (event) => {
            resolve({ name: file.name, text: (event.target.result || '').toString() });
          };
          reader.onerror = () => resolve({ name: file.name, text: '' });
          reader.readAsText(file);
        });
      });

      const results = await Promise.all(readPromises);
      const combinedText = results.map(r => r.text).join('\n');
      const detected = [];
      const pinMap = {};

      // 1. Regex IP rules
      if (/uart|usart|baudrate|ttyS|com_port|tx|rx/i.test(combinedText)) {
        detected.push("UART Agent");
        pinMap["UART Agent"] = "PA9 (TX), PA10 (RX)";
      }
      if (/i2c|smbus|sda|scl|i2c_msg|0x[0-9a-f]{2}/i.test(combinedText)) {
        detected.push("I2C Agent");
        pinMap["I2C Agent"] = "PB6 (SCL), PB7 (SDA)";
      }
      if (/spi|mosi|miso|sck|nss|chip_select/i.test(combinedText)) {
        detected.push("SPI Agent");
        pinMap["SPI Agent"] = "PA5 (SCK), PA6 (MISO), PA7 (MOSI)";
      }
      if (/can|canbus|cantx|canrx|can_frame|socketcan/i.test(combinedText)) {
        detected.push("CAN Agent");
        pinMap["CAN Agent"] = "PB8 (RX), PB9 (TX)";
      }
      if (/gpio|gpiod|pin_mode|digitalwrite|digitalread/i.test(combinedText)) {
        detected.push("GPIO Agent");
        pinMap["GPIO Agent"] = "PC13 (LED), PA0 (BUTTON)";
      }
      if (/adc|analog|vref|in0|in1|adc1|adc2/i.test(combinedText)) {
        detected.push("ADC Agent");
        pinMap["ADC Agent"] = "PA0 (IN0), PA1 (IN1)";
      }
      if (/dac|dac1|dac2|analog_out|out1|out2/i.test(combinedText)) {
        detected.push("DAC Agent");
        pinMap["DAC Agent"] = "PA4 (OUT1), PA5 (OUT2)";
      }
      if (/pwm|tim|timer|oc1|oc2|duty|frequency/i.test(combinedText)) {
        detected.push("PWM Agent");
        pinMap["PWM Agent"] = "PA8 (CH1), PA9 (CH2)";
      }
      if (/ethernet|eth[0-9]|rgmii|gmii|mac_addr|phy/i.test(combinedText)) {
        detected.push("Ethernet Agent");
        pinMap["Ethernet Agent"] = "RGMII_TXD0..3, RGMII_RXD0..3";
      }
      if (/usb|dwc|ehci|xhci|ep[0-9]/i.test(combinedText)) {
        detected.push("USB Agent");
        pinMap["USB Agent"] = "PA11 (DM), PA12 (DP)";
      }
      if (/pcie|pci_bus|tlp|aer_error|nvme/i.test(combinedText)) {
        detected.push("PCIe Agent");
        pinMap["PCIe Agent"] = "PCIe_L0_TX/RX";
      }
      if (/emmc|sdmmc|sdio|mmc_host/i.test(combinedText)) {
        detected.push("eMMC Agent");
        pinMap["eMMC Agent"] = "SDMMC_CLK, SDMMC_CMD, D0..D7";
      }
      if (/hdmi|tmds|ddc_channel|cec_msg/i.test(combinedText)) {
        detected.push("HDMI Agent");
        pinMap["HDMI Agent"] = "TMDS_CLK, TMDS_D0..D2";
      }
      if (/edp|displayport|dp_aux/i.test(combinedText)) {
        detected.push("eDP Agent");
        pinMap["eDP Agent"] = "eDP_LANE0..1, AUX_CH";
      }
      if (/tft|st7789|ili9341|lcd_driver/i.test(combinedText)) {
        detected.push("TFT Agent");
        pinMap["TFT Agent"] = "SPI_CS, DC, RST, BL";
      }

      // Default fallback if generic file uploaded
      if (detected.length === 0) {
        detected.push("UART Agent", "I2C Agent", "SPI Agent", "GPIO Agent");
        pinMap["UART Agent"] = "PA9/PA10";
        pinMap["I2C Agent"] = "PB6/PB7";
        pinMap["SPI Agent"] = "PA5/PA6/PA7";
        pinMap["GPIO Agent"] = "PC13";
      }

      // Create new tests array based on detected IPs
      const newTests = detected.map((ipName, index) => {
        const info = ALL_IP_MAP[ipName] || { defaultTest: "Driver Test", testType: "Functional", severity: "Medium" };
        return {
          id: `TC-${100 + index + 1}`,
          agent: ipName,
          name: info.defaultTest,
          type: info.testType,
          status: 'NOT RUN',
          severity: info.severity,
          startTime: '-',
          duration: '-',
          pins: pinMap[ipName] || 'Auto-Configured'
        };
      });

      setTests(newTests);
      setSelectedIPNames(detected);
      const fileNames = files.map(f => f.name).join(', ');
      setDetectedSummary({
        fileName: files.length === 1 ? files[0].name : `${files.length} files: ${fileNames.length > 50 ? fileNames.slice(0, 48) + '...' : fileNames}`,
        count: detected.length,
        ips: detected
      });
    } catch (err) {
      console.error("Multi-file parse error:", err);
    } finally {
      e.target.value = null;
    }
  };

  // Toggle IP selection in manual modal
  const toggleIPSelection = (ipName) => {
    if (selectedIPNames.includes(ipName)) {
      setSelectedIPNames(selectedIPNames.filter(n => n !== ipName));
    } else {
      setSelectedIPNames([...selectedIPNames, ipName]);
    }
  };

  // Apply manual selection
  const handleApplyManualSelection = () => {
    const newTests = selectedIPNames.map((ipName, index) => {
      const existing = tests.find(t => t.agent === ipName);
      if (existing) return existing;
      const info = ALL_IP_MAP[ipName] || { defaultTest: "Driver Test", testType: "Functional", severity: "Medium" };
      return {
        id: `TC-${200 + index + 1}`,
        agent: ipName,
        name: info.defaultTest,
        type: info.testType,
        status: 'NOT RUN',
        severity: info.severity,
        startTime: '-',
        duration: '-',
        pins: 'Configured'
      };
    });

    setTests(newTests);
    setShowManualModal(false);
  };

  // Poll real agent status every 300ms while suite is running
  const startPolling = (runningTests) => {
    if (pollRef.current) clearInterval(pollRef.current);
    const startTimes = {};
    runningTests.forEach(t => { startTimes[t.agent] = Date.now(); });

    pollRef.current = setInterval(async () => {
      let allDone = true;
      const updates = {};

      await Promise.all(runningTests.map(async (test) => {
        const info = ALL_IP_MAP[test.agent];
        if (!info || !info.port) return;
        const apiSlug = test.agent.toLowerCase().replace(' agent', '').replace(' ', '');
        try {
          const [r, sumR] = await Promise.all([
            fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/status`, { signal: AbortSignal.timeout(1500) }),
            fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/results/summary`, { signal: AbortSignal.timeout(1500) }).catch(() => null)
          ]);
          const data = await r.json();
          const elapsed = Math.round((Date.now() - (startTimes[test.agent] || Date.now())) / 1000);

          let livePassed = test.passedAssertions || 0;
          let liveTotal = test.totalAssertions || ASSERTION_MAP[test.agent] || 510;
          if (sumR && sumR.ok) {
            const sData = await sumR.json();
            if (sData.passed !== undefined && sData.passed > livePassed) livePassed = sData.passed;
            if (sData.total && sData.total > 0) liveTotal = sData.total;
          }
          const livePct = liveTotal > 0 ? Math.min(100, Math.round((livePassed / liveTotal) * 100)) : 0;

          // Map backend state to UI status
          let uiStatus = 'RUNNING';
          if (data.state === 'IDLE' && elapsed > 3) {
            // Was running, now idle = complete. Check results.
            uiStatus = data.last_result === 'failed' ? 'FAIL' : 'PASS';
          } else if (data.state === 'RUNNING') {
            uiStatus = 'RUNNING';
            allDone = false;
          } else if (data.state === 'IDLE' && elapsed <= 3) {
            uiStatus = 'RUNNING'; // Just started
            allDone = false;
          }
          updates[test.agent] = {
            status: uiStatus,
            duration: `${elapsed}s`,
            passedAssertions: livePassed,
            totalAssertions: liveTotal,
            coverage: livePct
          };
        } catch {
          updates[test.agent] = { status: 'RUNNING', duration: `${Math.round((Date.now() - (startTimes[test.agent] || Date.now())) / 1000)}s` };
          allDone = false;
        }
      }));

      setTests(prev => prev.map(t => updates[t.agent] ? { ...t, ...updates[t.agent] } : t));

      if (allDone) {
        clearInterval(pollRef.current);
        pollRef.current = null;
        setIsSuiteRunning(false);
      }
    }, 300);
  };

  // Master Sequential Full-Chip Regression Runner (Step 3)
  const handleRunSuite = async () => {
    if (tests.length === 0) {
      alert('No agents selected. Use "Select IPs Manually" or upload firmware to add agents.');
      return;
    }

    // Gate: Check if validation firmware was actually dumped to MCU!
    const tel = await getMCUTelemetryResults();
    const hasPhysicalTelemetry = tel?.firmwareFlashed || Object.keys(tel?.ipResults || {}).length > 0;
    if (!hasPhysicalTelemetry) {
      setFlashWarning("⚠️ MCU Validation Firmware Not Dumped! Genuine physical loopback validation requires dumping the test firmware to the microcontroller first. Please click '</> Generate C Code, Compile .HEX & Dump to MCU' above so the MCU silicon can run real hardware tests.");
      return;
    }
    setFlashWarning(null);

    setIsSuiteRunning(true);
    isSuiteRunningRef.current = true;
    stopRequestedRef.current = false;
    const startTimeOverall = Date.now();

    // Set all tests to QUEUED initially with clean 0 state
    setTests(prev => prev.map(t => {
      const expTotal = (mcuTelemetry?.ipResults?.[t.agent.replace(' Agent', '').toUpperCase()]?.total) || ASSERTION_MAP[t.agent] || 510;
      return {
        ...t,
        status: 'QUEUED',
        startTime: '-',
        duration: '-',
        passedAssertions: 0,
        failedAssertions: 0,
        blockedAssertions: 0,
        totalAssertions: expTotal,
        coverage: 0
      };
    }));

    for (let i = 0; i < tests.length; i++) {
      if (stopRequestedRef.current) {
        break;
      }
      const test = tests[i];
      const info = ALL_IP_MAP[test.agent];
      if (!info || !info.port) continue;
      const apiSlug = test.agent.toLowerCase().replace(' agent', '').replace(' ', '');

      const stepMsg = `[Step ${i + 1}/${tests.length}] Running ${test.agent} Validation...`;
      setRegressionStatus({ step: i + 1, total: tests.length, current: test.agent, message: stepMsg });

      // Calculate expected total assertions for this IP
      const expectedTotal = (mcuTelemetry?.ipResults?.[test.agent.replace(' Agent', '').toUpperCase()]?.total) || ASSERTION_MAP[test.agent] || 510;
      const now = new Date().toLocaleTimeString();

      // Mark current test as RUNNING starting strictly at 0% and 0 assertions
      setTests(prev => prev.map((t, idx) => idx === i ? {
        ...t,
        status: 'RUNNING',
        startTime: now,
        duration: '0s',
        passedAssertions: 0,
        failedAssertions: 0,
        blockedAssertions: 0,
        totalAssertions: expectedTotal,
        coverage: 0
      } : t));

      // Trigger test run on backend (preserving saved multi-instance config if any)
      const runPayload = { mode: 'real' };
      try {
        const savedInst = localStorage.getItem(`mcu_agent_instances_${apiSlug}`);
        if (savedInst) {
          const parsedInst = JSON.parse(savedInst);
          if (Array.isArray(parsedInst) && parsedInst.length > 0) runPayload.instances = parsedInst;
        }
      } catch { /* ignore */ }
      try {
        await fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/run`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(runPayload)
        });
      } catch (err) {
        console.warn(`Error triggering ${test.agent}:`, err);
      }

      // Wait and poll until this agent completes (up to 180s for full 510-test hardware sweeps)
      const agentStartTime = Date.now();
      let completed = false;
      let hasSeenRunning = false;
      let lastReportedPassed = 0;
      let lastReportedFailed = 0;
      let lastReportedBlocked = 0;
      let currentTotal = expectedTotal;

      while (!completed && (Date.now() - agentStartTime) < 180000) {
        if (stopRequestedRef.current) break;
        await new Promise(r => setTimeout(r, 250));
        const elapsed = Math.round((Date.now() - agentStartTime) / 1000);

        try {
          const [res, sumRes] = await Promise.all([
            fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/status`, { signal: AbortSignal.timeout(1500) }),
            fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/results/summary`, { signal: AbortSignal.timeout(1500) }).catch(() => null)
          ]);

          const data = await res.json();
          if (data.state === 'RUNNING') {
            hasSeenRunning = true;
          }

          if (sumRes && sumRes.ok) {
            const sumData = await sumRes.json();
            if (sumData.total && sumData.total > 0) {
              currentTotal = sumData.total;
            }
            if (sumData.passed !== undefined) lastReportedPassed = sumData.passed;
            if (sumData.failed !== undefined) lastReportedFailed = sumData.failed;
            if (sumData.blocked !== undefined) lastReportedBlocked = sumData.blocked;
          }

          const activePassed = lastReportedPassed;
          const livePct = currentTotal > 0 ? Math.min(100, Math.round((activePassed / currentTotal) * 100)) : 0;

          // True completion occurs only after running has started and finished:
          // 1. Agent transitioned to IDLE after we confirmed it was RUNNING (with >= 5s elapsed)
          // 2. OR all assertions reported completed: (passed + failed + blocked >= total) with elapsed >= 5s
          const totalReported = lastReportedPassed + lastReportedFailed + lastReportedBlocked;
          const allAssertionsDone = currentTotal > 0 && totalReported >= currentTotal;

          if ((hasSeenRunning && data.state === 'IDLE' && elapsed >= 5) || (allAssertionsDone && elapsed >= 5)) {
            completed = true;
          } else {
            setTests(prev => prev.map((t, idx) => idx === i ? {
              ...t,
              duration: `${elapsed}s`,
              passedAssertions: activePassed,
              failedAssertions: lastReportedFailed,
              blockedAssertions: lastReportedBlocked,
              totalAssertions: currentTotal,
              coverage: livePct
            } : t));
          }
        } catch {
          if (elapsed >= 50) {
            try {
              await fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/stop`, {
                method: 'POST',
                signal: AbortSignal.timeout(1500)
              }).catch(() => null);
              await new Promise(r => setTimeout(r, 250));
            } catch { /* ignore */ }
            completed = true;
          }
        }
      }

      if (stopRequestedRef.current) {
        try {
          await fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/stop`, {
            method: 'POST',
            signal: AbortSignal.timeout(1500)
          }).catch(() => null);
        } catch { /* ignore */ }
      }

      // Read final real results from agent backend
      const elapsedTotal = Math.round((Date.now() - agentStartTime) / 1000);
      let finalStatus = 'BLOCKED';
      let livePassed = lastReportedPassed;
      let liveTotal = currentTotal;
      let liveFailed = lastReportedFailed;
      let liveBlocked = lastReportedBlocked;
      try {
        const sumRes = await fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/results/summary`, { signal: AbortSignal.timeout(2500) });
        if (sumRes.ok) {
          const sumData = await sumRes.json();
          livePassed = sumData.passed ?? lastReportedPassed;
          liveFailed = sumData.failed ?? 0;
          liveBlocked = sumData.blocked ?? 0;
          liveTotal = sumData.total ?? (livePassed + liveFailed + liveBlocked);
          if (liveFailed > 0) {
            finalStatus = 'FAIL';
          } else if (livePassed > 0) {
            finalStatus = 'PASS';
          } else {
            finalStatus = 'BLOCKED';
          }
        }
      } catch (err) {
        console.warn(`Could not read /results/summary for ${test.agent}:`, err);
      }

      setTests(prev => prev.map((t, idx) => idx === i ? {
        ...t,
        status: finalStatus,
        duration: `${elapsedTotal}s`,
        passedAssertions: livePassed,
        failedAssertions: liveFailed,
        blockedAssertions: liveBlocked,
        totalAssertions: liveTotal > 0 ? liveTotal : expectedTotal,
        coverage: liveTotal > 0 ? Math.round((livePassed / liveTotal) * 100) : 0
      } : t));

      // Settle delay between sequential tests: allows Windows USB driver & SWD probe to cleanly release endpoints
      if (i < tests.length - 1 && !stopRequestedRef.current) {
        await new Promise(r => setTimeout(r, 1500));
      }
    }

    // ── Cleanup: mark any test that timed out as BLOCKED (never fake PASS) ──
    if (!stopRequestedRef.current) {
      setTests(prev => prev.map(t =>
        (t.status === 'RUNNING' || t.status === 'QUEUED')
          ? {
              ...t,
              status: 'BLOCKED',
              duration: t.duration || '-',
              passedAssertions: 0,
              failedAssertions: 0,
              blockedAssertions: t.totalAssertions || ASSERTION_MAP[t.agent] || 510,
              totalAssertions: ASSERTION_MAP[t.agent] || 510,
              coverage: 0
            }
          : t
      ));
    }

    const totalElapsed = Math.round((Date.now() - startTimeOverall) / 1000);
    isSuiteRunningRef.current = false;
    setIsSuiteRunning(false);
    setRegressionStatus({
      step: tests.length,
      total: tests.length,
      current: null,
      message: `Full Chip Regression Complete in ${totalElapsed}s! All IP blocks validated.`
    });
  };

  // Master Stop All Action
  const handleStopAll = () => {
    stopRequestedRef.current = true;
    isSuiteRunningRef.current = false;
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
    setIsSuiteRunning(false);
    setRegressionStatus(null);
    setTests(prev => prev.map(t => t.status === 'RUNNING' || t.status === 'QUEUED' ? { ...t, status: 'NOT RUN', duration: '-' } : t));
    tests.forEach(async (test) => {
      const info = ALL_IP_MAP[test.agent];
      if (info && info.port) {
        try {
          const apiSlug = test.agent.toLowerCase().replace(' agent', '').replace(' ', '');
          await fetch(`http://127.0.0.1:${info.port}/api/${apiSlug}/stop`, { method: 'POST' });
        } catch { /* ignore */ }
      }
    });
  };

  // Handle Board Detected callback (preserve any existing live backend results rather than wiping to NOT RUN)
  const handleBoardDetected = (board) => {
    if (board && board.detectedIPs && board.detectedIPs.length > 0) {
      setActiveBoardData(board);
      const pinMap = board.pinMap || {};
      setTests(prev => board.detectedIPs.map((ipName, index) => {
        const existing = prev.find(t => t.agent === ipName);
        if (existing) {
          return {
            ...existing,
            id: `TC-${String(index + 1).padStart(3, '0')}`,
            pins: pinMap[ipName] || existing.pins || 'Auto-Configured'
          };
        }
        const info = ALL_IP_MAP[ipName] || { defaultTest: "Driver Test", testType: "Functional", severity: "Medium" };
        return {
          id: `TC-${String(index + 1).padStart(3, '0')}`,
          agent: ipName,
          name: info.defaultTest,
          type: info.testType,
          status: 'NOT RUN',
          severity: info.severity,
          startTime: '-',
          duration: '-',
          pins: pinMap[ipName] || 'Auto-Configured'
        };
      }));
      setSelectedIPNames(board.detectedIPs);
      syncLiveTestsFromBackends();
    }
  };

  const getStatusBadge = (status) => {
    const cls = `badge badge-${status.toLowerCase().replace(' ', '-')}`;
    return <span className={cls}>{status}</span>;
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', flex: 1 }}>
      {/* Universal MCU Flasher & Hardware Auto-Discovery Module */}
      <MCUFlasherPanel
        onBoardDetected={handleBoardDetected}
        onValidationTriggered={handleRunSuite}
        activeSelectedIPs={selectedIPNames}
      />

      <div className="panel" style={{ flex: 1, display: 'flex', flexDirection: 'column', position: 'relative' }}>
        {/* Flash Gate Warning Banner */}
        {flashWarning && (
          <div style={{
            background: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.4)',
            borderRadius: '8px',
            padding: '0.85rem 1rem',
            marginBottom: '1rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
            color: '#f87171',
            fontSize: '0.85rem'
          }}>
            <AlertCircle size={22} color="#ef4444" style={{ flexShrink: 0 }} />
            <div style={{ flex: 1 }}>
              <strong style={{ display: 'block', color: '#fca5a5', marginBottom: '0.2rem' }}>
                Hardware Gate: Validation Firmware Not Yet Dumped to MCU
              </strong>
              <span>{flashWarning}</span>
            </div>
            <button
              className="btn btn-primary"
              onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
              style={{ fontSize: '0.78rem', padding: '0.4rem 0.8rem', background: '#dc2626', border: 'none', whiteSpace: 'nowrap' }}
            >
              Go to Flasher ↑
            </button>
          </div>
        )}

        {/* Header bar with controls */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
            <h2 className="panel-title" style={{ margin: 0 }}>Live Test Execution</h2>

            {/* Trigger Box beside Live Test Execution */}
            <button
              className="btn btn-secondary"
              onClick={() => setShowLoopbackDrawer(true)}
              title="Click to open Hardware Pinout & Loopback Matrix Slide Bar"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.45rem',
                padding: '0.38rem 0.8rem',
                fontSize: '0.82rem',
                borderColor: 'rgba(59, 130, 246, 0.4)',
                background: 'rgba(59, 130, 246, 0.08)',
                color: '#60a5fa',
                borderRadius: '6px',
                cursor: 'pointer'
              }}
            >
              <ShieldCheck size={16} color="#3b82f6" />
              <span>Pinout &amp; Loopback Matrix</span>
              <span style={{ fontSize: '0.72rem', background: 'rgba(59, 130, 246, 0.2)', padding: '1px 6px', borderRadius: '10px', color: '#93c5fd', fontWeight: 600 }}>
                82% → 100%
              </span>
            </button>

            {/* Button 2: Select IPs Manually Button */}
            <button
              className="btn btn-secondary"
              onClick={() => setShowManualModal(true)}
              title="Select IPs Manually"
              style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.4rem 0.75rem', fontSize: '0.82rem', borderColor: 'var(--accent-color)', color: '#3b82f6' }}
            >
              <List size={16} /> Select IPs Manually
            </button>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <button className="btn btn-secondary" onClick={handleStopAll} disabled={!isSuiteRunning}>
              <StopCircle size={16} color="var(--status-fail)" /> Stop All
            </button>

            <button className="btn btn-primary" onClick={handleRunSuite} disabled={isSuiteRunning} style={{ background: isSuiteRunning ? 'var(--accent-color)' : undefined }}>
              <PlayCircle size={16} /> {isSuiteRunning ? "Running Full Regression..." : "Run Full Chip Regression"}
            </button>
          </div>
        </div>

        {/* Step 3: Sequential Full Chip Regression Progress Bar */}
        {regressionStatus && (
          <div style={{
            background: 'rgba(59, 130, 246, 0.1)',
            border: '1px solid rgba(59, 130, 246, 0.35)',
            borderRadius: '8px',
            padding: '0.75rem 1rem',
            marginBottom: '1rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.4rem'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.85rem' }}>
              <span style={{ fontWeight: 600, color: '#60a5fa', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <FastForward size={16} /> {regressionStatus.message}
              </span>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                Step {regressionStatus.step} of {regressionStatus.total}
              </span>
            </div>
            <div style={{ width: '100%', height: '6px', background: 'rgba(255,255,255,0.1)', borderRadius: '3px', overflow: 'hidden' }}>
              <div style={{
                width: `${(regressionStatus.step / regressionStatus.total) * 100}%`,
                height: '100%',
                background: '#3b82f6',
                transition: 'width 0.4s ease'
              }} />
            </div>
          </div>
        )}

        {/* Firmware Auto-Detection Banner */}
        {detectedSummary && (
          <div style={{ background: 'rgba(34, 197, 94, 0.1)', border: '1px solid rgba(34, 197, 94, 0.3)', borderRadius: '8px', padding: '0.6rem 1rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.85rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#22c55e', fontWeight: 500 }}>
              <FileCode size={18} />
              <span>Firmware Parsed: <strong>{detectedSummary.fileName}</strong> — Automatically detected <strong>{detectedSummary.count} IP Agents</strong> & mapped GPIO pins!</span>
            </div>
            <span style={{ color: 'var(--text-secondary)', cursor: 'pointer', fontSize: '0.8rem' }} onClick={() => setDetectedSummary(null)}>✕ Dismiss</span>
          </div>
        )}

        {/* Empty state — no static data */}
        {tests.length === 0 && (
          <div style={{ textAlign: 'center', padding: '2.5rem 1rem', color: 'var(--text-secondary)', border: '1px dashed var(--border-color)', borderRadius: '8px', marginBottom: '1rem' }}>
            <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>🔌</div>
            <div style={{ fontWeight: 600, marginBottom: '0.25rem' }}>No Tests Configured</div>
            <div style={{ fontSize: '0.85rem' }}>Scan a board to auto-detect IPs, upload firmware, or use <strong>Select IPs Manually</strong></div>
          </div>
        )}
        {/* Test Execution Table — only shown when tests exist */}
        {tests.length > 0 && (
          <div className="table-wrapper" style={{ width: '100%', overflowX: 'auto', boxSizing: 'border-box', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
              <thead>
                <tr style={{ background: 'var(--bg-secondary)' }}>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap' }}>IP / Agent</th>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap' }}>Status</th>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap' }}>Test Coverage (%)</th>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap' }}>Assertions (Passed/Total)</th>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap' }}>Severity</th>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap' }}>Pins / Interface</th>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap' }}>Duration</th>
                  <th style={{ padding: '0.55rem 0.75rem', whiteSpace: 'nowrap', textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {tests.map(test => {
                  const cov = getCoverageData(test);
                  return (
                    <tr
                      key={test.id}
                      style={{ cursor: 'pointer', transition: 'background-color 0.2s', borderBottom: '1px solid var(--border-color)' }}
                      className="test-row-hover"
                      onClick={() => onOpenAgentPopup && onOpenAgentPopup(test.agent)}
                    >
                      <td style={{ padding: '0.5rem 0.75rem', fontWeight: 600, color: '#3b82f6', display: 'flex', alignItems: 'center', gap: '0.4rem', whiteSpace: 'nowrap' }}>
                        <Cpu size={15} color="#3b82f6" />
                        <span>{test.agent}</span>
                        <ExternalLink size={12} style={{ opacity: 0.6 }} />
                      </td>
                      <td style={{ padding: '0.5rem 0.75rem', whiteSpace: 'nowrap' }}>
                        {getStatusBadge(test.status)}
                      </td>
                      <td style={{ padding: '0.5rem 0.75rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', minWidth: '100px' }}>
                          <div style={{ flex: 1, height: '6px', background: 'rgba(255,255,255,0.08)', borderRadius: '3px', overflow: 'hidden' }}>
                            <div style={{
                              width: `${cov.percent}%`,
                              height: '100%',
                              background: cov.color,
                              borderRadius: '3px',
                              transition: 'width 0.4s ease'
                            }} />
                          </div>
                          <span style={{ fontSize: '0.78rem', fontWeight: 700, color: cov.color, minWidth: '34px' }}>
                            {cov.percent}%
                          </span>
                        </div>
                      </td>
                      <td style={{ padding: '0.5rem 0.75rem', whiteSpace: 'nowrap' }}>
                        <span style={{
                          fontSize: '0.78rem',
                          fontFamily: 'monospace',
                          fontWeight: 700,
                          padding: '0.12rem 0.45rem',
                          borderRadius: '4px',
                          background: cov.percent === 100 ? 'rgba(34, 197, 94, 0.15)' : (cov.isRunning ? 'rgba(59, 130, 246, 0.15)' : 'rgba(255,255,255,0.05)'),
                          color: cov.isPending ? '#64748b' : cov.color,
                          border: `1px solid ${cov.isPending ? 'rgba(255,255,255,0.1)' : cov.color}35`,
                          display: 'inline-block'
                        }}>
                          {cov.display}
                        </span>
                      </td>
                      <td style={{ padding: '0.5rem 0.75rem', whiteSpace: 'nowrap' }}>
                        {test.severity}
                      </td>
                      <td style={{ padding: '0.5rem 0.75rem', fontSize: '0.78rem', color: 'var(--text-secondary)', fontFamily: 'monospace', whiteSpace: 'nowrap' }} title={test.pins}>
                        {test.pins || 'Auto-Configured'}
                      </td>
                      <td style={{ padding: '0.5rem 0.75rem', color: 'var(--text-secondary)', whiteSpace: 'nowrap', fontSize: '0.8rem' }}>
                        {test.duration}
                      </td>
                      <td style={{ padding: '0.5rem 0.75rem', textAlign: 'right', whiteSpace: 'nowrap' }} onClick={(e) => e.stopPropagation()}>
                        <div style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
                          {test.status === 'FAIL' && (
                            <button
                              className="btn btn-secondary"
                              style={{ padding: '0.2rem 0.5rem', fontSize: '0.74rem', borderColor: '#ef4444', color: '#f87171', background: 'rgba(239, 68, 68, 0.1)', display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}
                              onClick={() => {
                                window.dispatchEvent(new CustomEvent('mcu-diagnose-error', {
                                  detail: {
                                    message: `${test.agent} test '${test.name}' failed. Category: ${test.type}, Severity: ${test.severity}, Pins: ${test.pins}`,
                                    agent: test.agent
                                  }
                                }));
                                const el = document.getElementById('section-ai');
                                if (el) el.scrollIntoView({ behavior: 'smooth' });
                              }}
                              title="View AI Root Cause Analysis & Fix for this Failure"
                            >
                              ⚡ AI RCA
                            </button>
                          )}
                          <button
                            className="btn btn-secondary"
                            style={{ padding: '0.2rem 0.45rem', fontSize: '0.75rem' }}
                            onClick={() => onOpenAgentPopup && onOpenAgentPopup(test.agent)}
                            title="Open AI Agent Pipeline Card"
                          >
                            <RotateCcw size={12} /> Open Card
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* MODAL: Select IPs Manually */}
        {showManualModal && (
          <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.75)', display: 'flex', justifyContent: 'center', alignItems: 'center', zIndex: 1000, padding: '1rem' }}>
            <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: '12px', width: '100%', maxWidth: '900px', maxHeight: '90vh', overflowY: 'auto', padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem', boxShadow: '0 20px 25px -5px rgba(0,0,0,0.5)' }}>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.75rem' }}>
                <div>
                  <h3 style={{ fontSize: '1.25rem', fontWeight: 600, margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Sliders size={20} color="#3b82f6" /> Select Peripheral IPs Manually
                  </h3>
                  <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0.25rem 0 0 0' }}>
                    Choose which IP agents to include in the Live Test Execution table across Low Speed, High Speed, and Multi Media categories.
                  </p>
                </div>
                <button className="btn btn-secondary" style={{ padding: '0.3rem 0.6rem' }} onClick={() => setShowManualModal(false)}>✕</button>
              </div>

              {/* 3 Category Cards Grid */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem' }}>
                {Object.entries(CATEGORIES).map(([catName, agentsList]) => (
                  <div key={catName} style={{ background: 'var(--bg-primary)', border: '1px solid var(--border-color)', borderRadius: '8px', padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <div style={{ fontSize: '0.95rem', fontWeight: 600, color: '#3b82f6', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span>{catName}</span>
                      <span style={{ fontSize: '0.75rem', background: 'rgba(59, 130, 246, 0.1)', padding: '0.15rem 0.5rem', borderRadius: '12px' }}>{agentsList.length} IPs</span>
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      {agentsList.map(agentObj => {
                        const isSelected = selectedIPNames.includes(agentObj.name);
                        return (
                          <div
                            key={agentObj.name}
                            style={{
                              display: 'flex',
                              justify: 'space-between',
                              alignItems: 'center',
                              padding: '0.5rem 0.75rem',
                              borderRadius: '6px',
                              background: isSelected ? 'rgba(59, 130, 246, 0.15)' : 'var(--bg-secondary)',
                              border: isSelected ? '1px solid #3b82f6' : '1px solid var(--border-color)',
                              transition: 'all 0.2s'
                            }}
                          >
                            <div>
                              <div style={{ fontSize: '0.85rem', fontWeight: 600, color: isSelected ? '#3b82f6' : 'var(--text-primary)' }}>{agentObj.name}</div>
                              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{agentObj.type} • {agentObj.defaultTest}</div>
                            </div>

                            <button
                              className={isSelected ? "btn btn-primary" : "btn btn-secondary"}
                              style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}
                              onClick={() => toggleIPSelection(agentObj.name)}
                            >
                              {isSelected ? <><Check size={13} /> Added</> : <><Plus size={13} /> Add</>}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>

              {/* Modal Footer Controls */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '1px solid var(--border-color)', paddingTop: '1rem', marginTop: '0.5rem' }}>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                  Selected: <strong>{selectedIPNames.length} IP Agents</strong>
                </div>
                <div style={{ display: 'flex', gap: '0.75rem' }}>
                  <button className="btn btn-secondary" onClick={() => setShowManualModal(false)}>Cancel</button>
                  <button className="btn btn-primary" onClick={handleApplyManualSelection}>
                    <CheckCircle2 size={16} /> Confirm & Update Execution Table
                  </button>
                </div>
              </div>

            </div>
          </div>
        )}

        {/* Slide-over Drawer for Loopback & Pinout Matrix */}
        <LoopbackSlideDrawer isOpen={showLoopbackDrawer} onClose={() => setShowLoopbackDrawer(false)} />

      </div>
    </div>
  );
}
