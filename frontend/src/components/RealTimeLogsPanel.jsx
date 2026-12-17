import React, { useEffect, useState, useRef, useCallback } from 'react';
import { Terminal, Filter, Search, Circle, Wifi, WifiOff, Cpu, Send, Trash2, ArrowDownCircle } from 'lucide-react';
import { API_BASE } from '../services/api';

// All 16 agents with their ports and WS slugs
const ALL_AGENTS = [
  { name: 'UART Agent',     port: 8000, slug: 'uart',     ip: 'UART'     },
  { name: 'SPI Agent',      port: 8001, slug: 'spi',      ip: 'SPI'      },
  { name: 'I2C Agent',      port: 8002, slug: 'i2c',      ip: 'I2C'      },
  { name: 'CAN Agent',      port: 8003, slug: 'can',      ip: 'CAN'      },
  { name: 'GPIO Agent',     port: 8004, slug: 'gpio',     ip: 'GPIO'     },
  { name: 'Ethernet Agent', port: 8005, slug: 'ethernet', ip: 'ETH'      },
  { name: 'USB Agent',      port: 8006, slug: 'usb',      ip: 'USB'      },
  { name: 'PCIe Agent',     port: 8007, slug: 'pcie',     ip: 'PCIe'     },
  { name: 'eMMC Agent',     port: 8008, slug: 'emmc',     ip: 'eMMC'     },
  { name: 'HDMI Agent',     port: 8009, slug: 'hdmi',     ip: 'HDMI'     },
  { name: 'EDP Agent',      port: 8010, slug: 'edp',      ip: 'EDP'      },
  { name: 'TFT Agent',      port: 8011, slug: 'tft',      ip: 'TFT'      },
  { name: 'Flasher Agent',  port: 8012, slug: 'flasher',  ip: 'FLASH'    },
  { name: 'ADC Agent',      port: 8013, slug: 'adc',      ip: 'ADC'      },
  { name: 'DAC Agent',      port: 8014, slug: 'dac',      ip: 'DAC'      },
  { name: 'PWM Agent',      port: 8015, slug: 'pwm',      ip: 'PWM'      },
];

const LEVEL_COLORS = {
  INFO:  'var(--c-sky)',
  DEBUG: 'var(--ink-3)',
  WARN:  'var(--c-amber)',
  ERROR: 'var(--c-red)',
  PASS:  'var(--c-green)',
  FAIL:  'var(--c-red)',
};

function parsePipelineMessage(data) {
  const stage    = (data.stage    || 'pipeline').toUpperCase();
  const substage = data.substage  || '';
  const status   = (data.status   || 'info').toUpperCase();
  const d        = data.data;

  let level = 'INFO';
  if (status === 'RUNNING' || status === 'DEBUG') level = 'DEBUG';
  else if (status === 'WARN')                     level = 'WARN';
  else if (status === 'FAIL' || status === 'ERROR') level = 'FAIL';
  else if (status === 'BLOCKED')                  level = 'WARN';
  else if (status === 'PASS')                     level = 'PASS';
  else if (status === 'DONE')                     level = 'INFO';

  if (d && typeof d === 'object') {
    const failedCount  = Number(d.failed ?? d.fail_count ?? d.report?.failed ?? 0);
    const blockedCount = Number(d.blocked ?? d.blocked_count ?? d.report?.blocked ?? 0);
    const passedCount  = Number(d.passed ?? d.pass_count ?? d.report?.passed ?? 0);
    const totalCount   = Number(d.total ?? d.total_tests ?? d.report?.total_tests ?? 0);
    const innerStatus  = String(d.verdict || d.status || '').toUpperCase();

    // STRICT: Never allow PASS if any test failed or if 0 passed when total > 0
    if (failedCount > 0 || innerStatus === 'FAIL' || innerStatus === 'ERROR' || status === 'FAIL' || (totalCount > 0 && passedCount === 0 && failedCount > 0)) {
      level = 'FAIL';
    } else if ((blockedCount > 0 && passedCount === 0) || innerStatus === 'BLOCKED' || status === 'BLOCKED') {
      level = 'WARN';
    } else if (passedCount > 0 && failedCount === 0 && blockedCount === 0) {
      level = 'PASS';
    } else if (innerStatus === 'PASS' && failedCount === 0) {
      level = 'PASS';
    }
  }

  let msg = `${stage}${substage ? ' [' + substage + ']' : ''}: `;
  if (d && typeof d === 'object') {
    if (d.summary)            msg += d.summary;
    else if (d.message)       msg += d.message;
    else if (d.current_test_name) msg += `Executing ${d.current_test_name}`;
    else if (d.raw_output)    msg += d.raw_output.slice(0, 140);
    else                      msg += JSON.stringify(d).slice(0, 140);
  } else if (typeof data.data === 'string') {
    msg += data.data.slice(0, 140);
  } else {
    msg += status;
  }
  return { level, msg };
}

export default function RealTimeLogsPanel() {
  const [viewMode, setViewMode] = useState('telemetry'); // 'telemetry' (Raw Board) or 'pipeline' (Agent Events)
  
  // Pipeline Events Logs
  const [pipelineLogs, setPipelineLogs] = useState([{
    timestamp: new Date().toLocaleTimeString(),
    agent: 'System', ip: 'CORE', level: 'INFO',
    message: `Connecting to all ${ALL_AGENTS.length} agent pipeline WebSocket streams...`
  }]);

  // Raw Board Telemetry Lines (Directly from physical MCU over SWD-RTT / Serial)
  const [boardTelemetry, setBoardTelemetry] = useState([]);
  const [commandInput, setCommandInput] = useState('');
  const [sendingCmd, setSendingCmd] = useState(false);
  const [lastTelemetryId, setLastTelemetryId] = useState(0);

  const [serialConfig, setSerialConfig] = useState({
    port: 'COM5',
    baudrate: 9600,
    connected: false,
    available_ports: []
  });

  const [filterText,   setFilterText]   = useState('');
  const [filterAgent,  setFilterAgent]  = useState('ALL');
  const [connectedMap, setConnectedMap] = useState({});
  const wsRefs  = useRef({});
  const mounted = useRef(true);
  const termEndRef = useRef(null);
  const [autoScroll, setAutoScroll] = useState(true);

  // Poll live hardware board telemetry
  const fetchBoardTelemetry = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}:8000/api/telemetry/live?limit=200`);
      const data = await res.json();
      if (data.status === 'success' && Array.isArray(data.lines)) {
        setBoardTelemetry(data.lines);
        if (data.lines.length > 0) {
          setLastTelemetryId(data.lines[data.lines.length - 1].id);
        }
      }
    } catch (e) {
      // offline / backend initializing
    }
  }, []);

  const fetchSerialStatus = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}:8000/api/telemetry/serial_status`);
      const data = await res.json();
      if (data.status === 'success') {
        setSerialConfig(data);
      }
    } catch (e) {}
  }, []);

  const updateSerialPort = async (port, baudrate) => {
    try {
      const res = await fetch(`${API_BASE}:8000/api/telemetry/serial_config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ port, baudrate })
      });
      const data = await res.json();
      if (data.status === 'success') {
        setSerialConfig(data);
      }
    } catch (e) {}
  };

  // Polling loop for board telemetry & serial status
  useEffect(() => {
    fetchBoardTelemetry();
    fetchSerialStatus();
    const interval = setInterval(() => {
      fetchBoardTelemetry();
      fetchSerialStatus();
    }, 600);
    return () => clearInterval(interval);
  }, [fetchBoardTelemetry, fetchSerialStatus]);

  // Send arbitrary raw command to STM32 board
  const handleSendCommand = async (cmdToSend) => {
    const cmd = cmdToSend || commandInput;
    if (!cmd.trim() || sendingCmd) return;
    setSendingCmd(true);
    try {
      await fetch(`${API_BASE}:8000/api/telemetry/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command: cmd.trim() })
      });
      setCommandInput('');
      fetchBoardTelemetry();
    } catch (err) {
      console.error('Failed to send telemetry command:', err);
    } finally {
      setSendingCmd(false);
    }
  };

  const handleClearTelemetry = async () => {
    try {
      await fetch(`${API_BASE}:8000/api/telemetry/clear`, { method: 'POST' });
      setBoardTelemetry([]);
    } catch (e) {}
  };

  const addPipelineLog = (agent, ip, level, message) => {
    if (!mounted.current) return;
    setPipelineLogs(prev => [{
      timestamp: new Date().toLocaleTimeString(),
      agent, ip, level, message
    }, ...prev].slice(0, 500));
  };

  const connectAgent = (agentCfg) => {
    const { name, port, slug, ip } = agentCfg;
    const existing = wsRefs.current[name];
    if (existing && existing.readyState < 2) existing.close();

    try {
      const wsBase = API_BASE.replace(/^http/, 'ws');
      const ws = new WebSocket(`${wsBase}:${port}/ws/pipeline`);
      wsRefs.current[name] = ws;

      ws.onopen = () => {
        if (!mounted.current) return;
        setConnectedMap(prev => ({ ...prev, [name]: true }));
      };

      ws.onmessage = (event) => {
        if (!mounted.current) return;
        try {
          const data = JSON.parse(event.data);
          const { level, msg } = parsePipelineMessage(data);
          addPipelineLog(name, ip, level, msg);
        } catch {
          if (event.data && event.data.trim()) {
            addPipelineLog(name, ip, 'INFO', event.data.slice(0, 160));
          }
        }
      };

      ws.onclose = () => {
        if (!mounted.current) return;
        setConnectedMap(prev => ({ ...prev, [name]: false }));
      };

      ws.onerror = () => {
        if (!mounted.current) return;
        setConnectedMap(prev => ({ ...prev, [name]: false }));
      };
    } catch {
      setConnectedMap(prev => ({ ...prev, [name]: false }));
    }
  };

  useEffect(() => {
    mounted.current = true;
    ALL_AGENTS.forEach(ag => connectAgent(ag));

    const reconnectTimer = setInterval(() => {
      ALL_AGENTS.forEach(ag => {
        const ws = wsRefs.current[ag.name];
        if (!ws || ws.readyState === WebSocket.CLOSED || ws.readyState === WebSocket.CLOSING) {
          connectAgent(ag);
        }
      });
    }, 6000);

    return () => {
      mounted.current = false;
      clearInterval(reconnectTimer);
      Object.values(wsRefs.current).forEach(ws => {
        try { ws.close(); } catch {}
      });
    };
  }, []);

  const connectedCount = Object.values(connectedMap).filter(Boolean).length;
  const totalAgents    = ALL_AGENTS.length;
  const anyConnected   = connectedCount > 0;

  const filteredPipelineLogs = pipelineLogs.filter(log => {
    const matchText  = !filterText || log.message.toLowerCase().includes(filterText.toLowerCase()) || log.agent.toLowerCase().includes(filterText.toLowerCase());
    const matchAgent = filterAgent === 'ALL' || log.agent === filterAgent || log.agent === 'System';
    return matchText && matchAgent;
  });

  const filteredTelemetry = boardTelemetry.filter(entry => {
    if (!filterText) return true;
    const lower = filterText.toLowerCase();
    return (entry.line && entry.line.toLowerCase().includes(lower)) ||
           (entry.source && entry.source.toLowerCase().includes(lower));
  });

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>

      {/* ── Top Header & Mode Switcher ───────────────────────────────────── */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            background: viewMode === 'telemetry' ? 'var(--c-green-deep)' : 'var(--c-sky)',
            padding: '6px',
            borderRadius: '6px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}>
            <Terminal size={16} color="#fff" />
          </div>
          <div>
            <h2 className="panel-title" style={{ marginBottom: 0, fontSize: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              Live Logs
            </h2>
            <span style={{ fontSize: '0.72rem', color: 'var(--ink-3)' }}>
              {viewMode === 'telemetry' ? 'Text sent by your board' : 'AI Validation Agent pipeline execution events'}
            </span>
          </div>
        </div>

        {/* View Switcher Tabs */}
        <div style={{ display: 'flex', background: 'var(--surface-2)', borderRadius: '8px', padding: '3px', border: '1px solid var(--line-strong)' }}>
          <button
            onClick={() => setViewMode('telemetry')}
            style={{
              background: viewMode === 'telemetry' ? 'var(--c-green-deep)' : 'transparent',
              color: '#fff',
              border: 'none',
              borderRadius: '6px',
              padding: '4px 12px',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem'
            }}
          >
            <Cpu size={13} />
            <span>Board Output ({boardTelemetry.length})</span>
          </button>
          <button
            onClick={() => setViewMode('pipeline')}
            style={{
              background: viewMode === 'pipeline' ? 'var(--c-sky)' : 'transparent',
              color: viewMode === 'pipeline' ? '#fff' : 'var(--ink-2)',
              border: 'none',
              borderRadius: '6px',
              padding: '4px 12px',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem'
            }}
          >
            <Terminal size={13} />
            <span>Agent Steps</span>
          </button>
        </div>

        {/* Search & Actions */}
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          {viewMode === 'pipeline' && (
            <select
              value={filterAgent}
              onChange={e => setFilterAgent(e.target.value)}
              style={{
                padding: '0.25rem 0.5rem', borderRadius: '6px',
                border: '1px solid var(--border-color)',
                background: 'var(--bg-tertiary)', color: 'var(--text-primary)',
                fontSize: '0.75rem', cursor: 'pointer'
              }}
            >
              <option value="ALL">All Agents</option>
              {ALL_AGENTS.map(ag => (
                <option key={ag.name} value={ag.name}>
                  {connectedMap[ag.name] ? '' : '⚪'} {ag.name}
                </option>
              ))}
            </select>
          )}

          <div style={{ position: 'relative' }}>
            <Search size={12} style={{ position: 'absolute', left: '0.5rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-secondary)' }} />
            <input
              type="text"
              placeholder={viewMode === 'telemetry' ? 'Filter telemetry...' : 'Search logs...'}
              value={filterText}
              onChange={e => setFilterText(e.target.value)}
              style={{
                padding: '0.25rem 0.5rem 0.25rem 1.6rem',
                borderRadius: '6px', border: '1px solid var(--border-color)',
                background: 'var(--bg-tertiary)', color: 'var(--text-primary)',
                fontSize: '0.75rem', width: '130px'
              }}
            />
          </div>

          <button
            onClick={viewMode === 'telemetry' ? handleClearTelemetry : () => setPipelineLogs([])}
            style={{
              padding: '0.25rem 0.6rem', borderRadius: '6px', border: '1px solid var(--ink-3)',
              background: 'var(--surface-2)', color: 'var(--ink-2)',
              fontSize: '0.72rem', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.25rem'
            }}
          >
            <Trash2 size={12} />
            Clear
          </button>
        </div>
      </div>

      {/* ── Mode 1: RAW BOARD TELEMETRY STREAM ────────────────────────────── */}
      {viewMode === 'telemetry' ? (
        <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: '280px' }}>
          {/* Active Serial Monitor Channel Bar */}
          <div style={{
            display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.5rem', flexWrap: 'wrap',
            background: 'rgba(255, 255, 255, 0.6)', padding: '5px 10px', borderRadius: '6px', border: '1px solid var(--line-strong)'
          }}>
            <span style={{ fontSize: '0.72rem', color: 'var(--ink-3)', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
              <Cpu size={13} color="var(--c-sky)" />
              Port:
            </span>
            <select
              value={serialConfig.port}
              onChange={(e) => updateSerialPort(e.target.value, serialConfig.baudrate)}
              style={{
                background: 'var(--surface-sunk)', color: 'var(--ink)', border: '1px solid var(--ink-3)',
                borderRadius: '4px', padding: '2px 8px', fontSize: '0.75rem', cursor: 'pointer'
              }}
            >
              {serialConfig.available_ports && serialConfig.available_ports.length > 0 ? (
                serialConfig.available_ports.map((p) => (
                  <option key={p.port} value={p.port}>{p.port} ({p.description})</option>
                ))
              ) : (
                <option value={serialConfig.port || 'COM5'}>{serialConfig.port || 'COM5'} (CH340)</option>
              )}
            </select>

            <span style={{ fontSize: '0.72rem', color: 'var(--ink-3)', fontWeight: 600 }}>Baud:</span>
            <select
              value={serialConfig.baudrate}
              onChange={(e) => updateSerialPort(serialConfig.port, Number(e.target.value))}
              style={{
                background: 'var(--surface-sunk)', color: 'var(--ink)', border: '1px solid var(--ink-3)',
                borderRadius: '4px', padding: '2px 8px', fontSize: '0.75rem', cursor: 'pointer'
              }}
            >
              <option value={9600}>9600 baud</option>
              <option value={115200}>115200 baud</option>
              <option value={57600}>57600 baud</option>
              <option value={38400}>38400 baud</option>
              <option value={19200}>19200 baud</option>
            </select>

            <span style={{
              fontSize: '0.7rem', padding: '2px 8px', borderRadius: '4px',
              background: serialConfig.connected ? 'rgba(34, 197, 94, 0.2)' : 'rgba(239, 68, 68, 0.2)',
              color: serialConfig.connected ? 'var(--c-green)' : 'var(--c-red)',
              fontWeight: 600, border: `1px solid ${serialConfig.connected ? 'rgba(34, 197, 94, 0.4)' : 'rgba(239, 68, 68, 0.4)'}`
            }}>
              {serialConfig.connected ? 'LISTENING ' : 'SEARCHING ⚪'}
            </span>
          </div>

          {/* Quick Hardware Action Bar */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.72rem', color: 'var(--ink-3)', fontWeight: 600 }}>Quick:</span>
            <button
              onClick={() => handleSendCommand('CMD:WIRE:PING:ALL')}
              disabled={sendingCmd}
              style={{ background: 'var(--surface-2)', border: '1px solid var(--line-strong)', color: 'var(--c-sky)', padding: '2px 8px', borderRadius: '4px', fontSize: '0.72rem', cursor: 'pointer' }}
            >
              Check Wires
            </button>
            <button
              onClick={() => handleSendCommand('CMD:SCOPE:CAPTURE')}
              disabled={sendingCmd}
              style={{ background: 'var(--surface-2)', border: '1px solid var(--line-strong)', color: 'var(--c-amber)', padding: '2px 8px', borderRadius: '4px', fontSize: '0.72rem', cursor: 'pointer' }}
            >
              Scope ADC Burst
            </button>
            <button
              onClick={() => handleSendCommand('ADC_RAW:CH0')}
              disabled={sendingCmd}
              style={{ background: 'var(--surface-2)', border: '1px solid var(--line-strong)', color: 'var(--c-green)', padding: '2px 8px', borderRadius: '4px', fontSize: '0.72rem', cursor: 'pointer' }}
            >
              ADC PA0 Raw
            </button>
            <button
              onClick={() => handleSendCommand('SPI_BURST:64')}
              disabled={sendingCmd}
              style={{ background: 'var(--surface-2)', border: '1px solid var(--line-strong)', color: 'var(--ink-2)', padding: '2px 8px', borderRadius: '4px', fontSize: '0.72rem', cursor: 'pointer' }}
            >
              SPI 64B Loop
            </button>
            <button
              onClick={() => handleSendCommand('UART_PATTERN:0x55')}
              disabled={sendingCmd}
              style={{ background: 'var(--surface-2)', border: '1px solid var(--line-strong)', color: 'var(--ink-2)', padding: '2px 8px', borderRadius: '4px', fontSize: '0.72rem', cursor: 'pointer' }}
            >
              UART Echo 0x55
            </button>
          </div>

          {/* Raw Terminal Box */}
          <div style={{
            flex: 1, background: 'var(--surface-sunk)', borderRadius: '8px',
            padding: '0.75rem', overflowY: 'auto', maxHeight: '280px',
            fontFamily: 'Consolas, Monaco, "Courier New", monospace', fontSize: '0.78rem',
            border: '1px solid var(--surface-2)', color: 'var(--ink)',
            lineHeight: 1.45
          }}>
            {filteredTelemetry.length === 0 ? (
              <div style={{ color: 'var(--ink-3)', textAlign: 'center', padding: '2rem' }}>
                Waiting for data from the board...
              </div>
            ) : (
              filteredTelemetry.map((item) => {
                const isPass = item.level === 'PASS' || item.line.includes('STATUS=PASS') || item.line.includes('CONNECTED');
                const isFail = item.level === 'FAIL' || item.line.includes('FAIL') || item.line.includes('ERROR');
                const isCmd  = item.source === 'CONSOLE' || item.line.startsWith('TX >>');
                
                return (
                  <div key={item.id} style={{
                    display: 'flex', gap: '0.6rem', padding: '2px 0',
                    borderBottom: '1px solid rgba(14, 22, 38, 0.017)'
                  }}>
                    <span style={{ color: 'var(--ink-3)', minWidth: '60px', flexShrink: 0 }}>
                      {item.timestamp}
                    </span>
                    <span style={{
                      color: isCmd ? 'var(--c-amber)' : 'var(--c-sky)',
                      fontWeight: 600, minWidth: '76px', flexShrink: 0
                    }}>
                      [{item.source}]
                    </span>
                    <span style={{
                      color: isPass ? 'var(--c-green)' : isFail ? 'var(--c-red)' : isCmd ? 'var(--c-amber)' : 'var(--ink)',
                      wordBreak: 'break-all', flex: 1
                    }}>
                      {item.line}
                    </span>
                  </div>
                );
              })
            )}
            <div ref={termEndRef} />
          </div>

          {/* Interactive Command Input Box */}
          <form
            onSubmit={(e) => { e.preventDefault(); handleSendCommand(); }}
            style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem' }}
          >
            <input
              type="text"
              placeholder="Send raw ASCII command to MCU (e.g. CMD:WIRE:PING:ALL, ADC_RAW:CH0, PING)..."
              value={commandInput}
              onChange={(e) => setCommandInput(e.target.value)}
              style={{
                flex: 1, background: 'var(--surface-2)', border: '1px solid var(--ink-3)',
                borderRadius: '6px', padding: '0.4rem 0.8rem', color: 'var(--ink)',
                fontSize: '0.8rem', fontFamily: 'monospace'
              }}
            />
            <button
              type="submit"
              disabled={sendingCmd || !commandInput.trim()}
              style={{
                background: 'var(--c-green-deep)', color: '#fff', border: 'none',
                borderRadius: '6px', padding: '0.4rem 1rem', fontSize: '0.8rem',
                fontWeight: 600, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem'
              }}
            >
              <Send size={13} />
              <span>Send</span>
            </button>
          </form>
        </div>
      ) : (
        /* ── Mode 2: AGENT PIPELINE EVENTS ───────────────────────────────── */
        <div style={{ display: 'flex', flexDirection: 'column', flex: 1 }}>
          {/* Connection status bar */}
          <div style={{ display: 'flex', gap: '0.3rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
            {ALL_AGENTS.map(ag => (
              <span key={ag.name} style={{
                fontSize: '0.65rem', padding: '0.1rem 0.4rem', borderRadius: '8px',
                background: connectedMap[ag.name] ? 'rgba(34,197,94,0.12)' : 'rgba(14, 22, 38, 0.022)',
                color: connectedMap[ag.name] ? 'var(--c-green)' : 'var(--ink-3)',
                border: `1px solid ${connectedMap[ag.name] ? 'rgba(34,197,94,0.3)' : 'rgba(14, 22, 38, 0.044)'}`,
              }}>
                {ag.ip}
              </span>
            ))}
          </div>

          {/* Pipeline Log terminal */}
          <div style={{
            flex: 1, background: 'var(--surface-sunk)', borderRadius: '6px',
            padding: '0.5rem', overflowY: 'auto', maxHeight: '300px',
            fontFamily: 'monospace', fontSize: '0.78rem',
            border: '1px solid rgba(14, 22, 38, 0.044)'
          }}>
            {filteredPipelineLogs.length === 0 ? (
              <div style={{ color: 'var(--ink-3)', textAlign: 'center', padding: '1rem' }}>
                Nothing yet. Run tests to see the steps here.
              </div>
            ) : (
              filteredPipelineLogs.map((log, idx) => (
                <div key={idx} style={{
                  display: 'flex', gap: '0.6rem', padding: '0.2rem 0',
                  borderBottom: '1px solid rgba(14, 22, 38, 0.022)',
                  alignItems: 'flex-start'
                }}>
                  <span style={{ color: 'var(--ink-3)', minWidth: '72px', fontSize: '0.72rem', flexShrink: 0 }}>
                    {log.timestamp}
                  </span>
                  <span style={{
                    color: 'var(--c-blue)', minWidth: '88px', fontSize: '0.72rem',
                    fontWeight: 600, flexShrink: 0, overflow: 'hidden',
                    textOverflow: 'ellipsis', whiteSpace: 'nowrap'
                  }}>
                    [{log.agent.replace(' Agent', '')}]
                  </span>
                  <span style={{ color: 'var(--line-strong)', minWidth: '42px', fontSize: '0.7rem', flexShrink: 0 }}>
                    {log.ip}
                  </span>
                  <span style={{
                    color: LEVEL_COLORS[log.level] || 'var(--ink)',
                    minWidth: '42px', fontWeight: 700, fontSize: '0.7rem', flexShrink: 0
                  }}>
                    {log.level}
                  </span>
                  <span style={{
                    color: LEVEL_COLORS[log.level] || 'var(--ink-3)',
                    flex: 1, wordBreak: 'break-all', lineHeight: 1.4
                  }}>
                    {log.message}
                    {(log.level === 'FAIL' || log.level === 'ERROR' || log.level === 'WARN') && (
                      <button
                        onClick={() => {
                          window.dispatchEvent(new CustomEvent('mcu-diagnose-error', {
                            detail: { message: log.message, agent: log.agent }
                          }));
                          document.getElementById('section-ai')?.scrollIntoView({ behavior: 'smooth' });
                        }}
                        style={{
                          marginLeft: '0.5rem',
                          padding: '0.1rem 0.4rem',
                          borderRadius: '4px',
                          border: '1px solid rgba(239, 68, 68, 0.4)',
                          background: 'rgba(239, 68, 68, 0.18)',
                          color: 'var(--c-red)',
                          fontSize: '0.65rem',
                          fontWeight: 700,
                          cursor: 'pointer',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.2rem',
                          verticalAlign: 'middle'
                        }}
                        title="Run AI Root Cause Analysis on this error"
                      >
                        Ask AI
                      </button>
                    )}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
