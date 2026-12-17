import React, { useEffect, useMemo, useState } from 'react';
import {
  X, Cpu, Cable, AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert, ArrowRightLeft, Layers, Play
} from 'lucide-react';
import { scanConnectedBoard, getIPInstances, getPinmuxSchedule, startAgentTest } from '../services/api';

const MULTI_INSTANCE_SLUGS = ['uart', 'spi', 'i2c', 'can', 'adc', 'dac', 'pwm', 'gpio'];

const LOOPBACK_WIRING_GUIDE = [
  { protocol: 'UART', color: '#38bdf8', jumper: 'PA9 (TX)  <--->  PA10 (RX)', note: 'USART1 cross/loopback or USB-TTL RX/TX swap; GND common' },
  { protocol: 'SPI',  color: '#a855f7', jumper: 'PA7 (MOSI) <---> PA6 (MISO)', note: 'SPI1 full-duplex MISO/MOSI short; SCK=PA5, NSS=PA4' },
  { protocol: 'I2C',  color: '#22c55e', jumper: 'PB6 (SCL), PB7 (SDA) + 4.7kΩ pull-ups', note: 'Requires real I2C slave / EEPROM ACK on bus (2.2k-4.7k pull-up to 3.3V)' },
  { protocol: 'CAN',  color: '#f59e0b', jumper: 'PB8 (CAN_RX), PB9 (CAN_TX) via Transceiver', note: 'Loopback mode or 120Ω CANH-CANL terminated bus with TJA1050/SN65HVD230' },
  { protocol: 'GPIO', color: '#ec4899', jumper: 'PC13 (LED Out), PA0 (Input/Trigger)', note: 'Connect digital test output pin to interrupt input pin if doing ext-loopback' },
  { protocol: 'ADC/DAC', color: '#14b8a6', jumper: 'PA4 (DAC_OUT1) <---> PA0 (ADC_IN0)', note: 'Analog loopback verifies DAC linearity against 12-bit ADC readings' },
  { protocol: 'PWM',  color: '#eab308', jumper: 'PA8 (TIM1_CH1) <---> PA1 (TIM2_CH2)', note: 'Feed PWM generator output into Input Capture timer channel' },
  { protocol: 'SWD',  color: '#ef4444', jumper: 'PA13 (SWDIO), PA14 (SWCLK), NRST, GND', note: 'Reserved hardware debug lines — never overwrite AFIO_MAPR/GPIOA_CRH!' }
];

const LQFP48_LEFT = ['PB9', 'PB8', 'PB7', 'PB6', 'PB5', 'PB4', 'PB3', 'PA15', 'PA14', 'PA13', 'PA12', 'PA11'];
const LQFP48_BOTTOM = ['PA0', 'PA1', 'PA2', 'PA3', 'PA4', 'PA5', 'PA6', 'PA7', 'PB0', 'PB1', 'PB10', 'PB11'];
const LQFP48_RIGHT = ['PA8', 'PA9', 'PA10', 'PB12', 'PB13', 'PB14', 'PB15', 'PC13', 'PC14', 'PC15', 'NRST', 'BOOT0'];

const PIN_PATTERN = /\b(P[A-Z]\d{1,2}|NRST|BOOT0)\b/gi;

export default function LoopbackSlideDrawer({ isOpen, onClose }) {
  const [boardInfo, setBoardInfo] = useState(null);
  const [scanning, setScanning] = useState(false);
  const [activeProtocol, setActiveProtocol] = useState('ALL');
  const [selectedPin, setSelectedPin] = useState('PA9');
  const [availableInstances, setAvailableInstances] = useState({});
  const [selectedInstances, setSelectedInstances] = useState(() => {
    const init = {};
    MULTI_INSTANCE_SLUGS.forEach((slug) => {
      try {
        const raw = typeof window !== 'undefined' ? localStorage.getItem(`mcu_agent_instances_${slug}`) : null;
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed) && parsed.length > 0) init[slug] = parsed;
        }
      } catch (e) {}
    });
    return init;
  });
  const [scheduleReport, setScheduleReport] = useState(null);
  const [scheduleLoading, setScheduleLoading] = useState(false);
  const [scheduleError, setScheduleError] = useState('');
  const [runFeedback, setRunFeedback] = useState('');

  const loadInstancesForMcu = async (mcuName) => {
    const mcu = mcuName || 'STM32F103xE';
    const results = await Promise.all(
      MULTI_INSTANCE_SLUGS.map(async (slug) => {
        const res = await getIPInstances(slug, mcu);
        return [slug, res];
      })
    );
    const nextMap = {};
    results.forEach(([slug, res]) => {
      nextMap[slug] = Array.isArray(res?.instances) ? res.instances : [];
    });
    setAvailableInstances(nextMap);
  };

  const refreshBoard = async () => {
    setScanning(true);
    try {
      const info = await scanConnectedBoard();
      setBoardInfo(info);
      const mcu = (info?.targetMcu && !String(info.targetMcu).includes('Offline') && !String(info.targetMcu).includes('Disconnected'))
        ? info.targetMcu
        : 'STM32F103xE';
      await loadInstancesForMcu(mcu);
    } catch (e) {
      setBoardInfo(null);
    } finally {
      setScanning(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      refreshBoard();
    }
  }, [isOpen]);

  const toggleInstance = (slug, inst) => {
    setSelectedInstances((prev) => {
      const current = Array.isArray(prev[slug]) ? prev[slug] : [];
      const exists = current.includes(inst);
      const nextList = exists ? current.filter((x) => x !== inst) : [...current, inst];
      const next = { ...prev, [slug]: nextList };
      try {
        if (typeof window !== 'undefined') {
          localStorage.setItem(`mcu_agent_instances_${slug}`, JSON.stringify(nextList));
        }
      } catch (e) {}
      return next;
    });
  };

  const selectedTargetsList = useMemo(() => {
    const out = [];
    MULTI_INSTANCE_SLUGS.forEach((slug) => {
      const chosen = selectedInstances[slug];
      if (Array.isArray(chosen) && chosen.length > 0) {
        chosen.forEach((inst) => out.push(inst));
      } else {
        const avail = availableInstances[slug];
        if (Array.isArray(avail) && avail.length > 0) {
          out.push(avail[0]);
        }
      }
    });
    return out;
  }, [selectedInstances, availableInstances]);

  const computeSchedule = async () => {
    const mcu = (boardInfo?.targetMcu && !String(boardInfo.targetMcu).includes('Offline') && !String(boardInfo.targetMcu).includes('Disconnected'))
      ? boardInfo.targetMcu
      : 'STM32F103xE';
    const targets = selectedTargetsList.length > 0 ? selectedTargetsList : ['uart', 'spi', 'i2c', 'can', 'adc', 'dac', 'pwm', 'gpio'];
    setScheduleLoading(true);
    setScheduleError('');
    try {
      const rep = await getPinmuxSchedule(targets, mcu);
      setScheduleReport(rep);
    } catch (e) {
      setScheduleError(e.message);
    } finally {
      setScheduleLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      computeSchedule();
    }
  }, [isOpen, selectedTargetsList.join(','), boardInfo?.targetMcu]);

  const handleRunAgentWithInstances = async (slug) => {
    const chosen = selectedInstances[slug];
    const fallback = availableInstances[slug]?.[0] ? [availableInstances[slug][0]] : [];
    const insts = (Array.isArray(chosen) && chosen.length > 0) ? chosen : fallback;
    setRunFeedback(`Starting ${slug.toUpperCase()} pipeline (${insts.join(', ') || 'default'})...`);
    const res = await startAgentTest(slug, { mode: 'real', instances: insts });
    if (res?.status === 'started') {
      setRunFeedback(`Started ${slug.toUpperCase()} validation across [${insts.join(', ')}]`);
    } else {
      setRunFeedback(res?.message || `Failed to start ${slug.toUpperCase()}`);
    }
  };

  // Parse live pinMap into per-pin assignments & detect shared-pin / SWD conflicts
  const { pinAssignments, conflicts } = useMemo(() => {
    const assignments = new Map();
    const addAssign = (pin, agent, signal) => {
      const norm = String(pin).toUpperCase();
      if (!assignments.has(norm)) assignments.set(norm, []);
      assignments.get(norm).push({ agent, signal });
    };

    // Reserve SWD debug pins on ARM Cortex-M targets
    const mcuStr = String(boardInfo?.targetMcu || '').toUpperCase();
    if (!mcuStr || mcuStr.includes('STM32') || mcuStr.includes('CORTEX') || mcuStr.includes('NRF') || mcuStr.includes('RP2040')) {
      addAssign('PA13', 'SWD Debug Probe', 'SWDIO (Reserved)');
      addAssign('PA14', 'SWD Debug Probe', 'SWCLK (Reserved)');
    }

    const pinMap = boardInfo?.pinMap;
    if (pinMap && typeof pinMap === 'object') {
      Object.entries(pinMap).forEach(([agentName, desc]) => {
        const strDesc = String(desc || '');
        const segments = strDesc.split(',');
        segments.forEach((seg) => {
          const matches = seg.match(PIN_PATTERN) || [];
          matches.forEach((p) => {
            addAssign(p, agentName, seg.trim());
          });
        });
      });
    }

    const conflictList = [];
    assignments.forEach((entries, pin) => {
      if (entries.length > 1) {
        const distinctAgents = Array.from(new Set(entries.map((e) => e.agent)));
        if (distinctAgents.length > 1) {
          conflictList.push({
            pin,
            severity: (pin === 'PA13' || pin === 'PA14') ? 'critical' : 'warning',
            agents: entries
          });
        }
      }
    });

    return { pinAssignments: assignments, conflicts: conflictList };
  }, [boardInfo]);

  if (!isOpen) return null;

  const pinBadgeColor = (pin) => {
    const entries = pinAssignments.get(pin) || [];
    const distinctAgents = new Set(entries.map((e) => e.agent));
    if (distinctAgents.size > 1) return '#ef4444';
    if (entries.length === 1) {
      const ag = entries[0].agent.toUpperCase();
      if (ag.includes('SWD')) return '#f59e0b';
      if (ag.includes('UART')) return '#38bdf8';
      if (ag.includes('SPI')) return '#a855f7';
      if (ag.includes('I2C')) return '#22c55e';
      if (ag.includes('CAN')) return '#f97316';
      return '#3b82f6';
    }
    return '#334155';
  };

  const renderPinChip = (pin) => {
    const entries = pinAssignments.get(pin) || [];
    const color = pinBadgeColor(pin);
    const isConflict = new Set(entries.map((e) => e.agent)).size > 1;
    const isSelected = selectedPin === pin;
    const isFilteredMatch =
      activeProtocol === 'ALL' ||
      entries.some((e) => e.agent.toUpperCase().includes(activeProtocol) || e.signal.toUpperCase().includes(activeProtocol));

    return (
      <button
        key={pin}
        onClick={() => setSelectedPin(pin)}
        style={{
          padding: '0.25rem 0.45rem',
          borderRadius: '4px',
          border: `1px solid ${isSelected ? '#ffffff' : color}`,
          background: entries.length > 0 ? `${color}22` : '#0f172a',
          color: entries.length > 0 ? '#f8fafc' : '#64748b',
          fontSize: '0.7rem',
          fontFamily: 'monospace',
          fontWeight: entries.length > 0 ? 700 : 400,
          cursor: 'pointer',
          opacity: isFilteredMatch ? 1 : 0.35,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.25rem'
        }}
        title={entries.length > 0 ? entries.map((e) => `${e.agent}: ${e.signal}`).join(' | ') : `${pin}: Unassigned`}
      >
        <span>{pin}</span>
        {isConflict && <AlertTriangle size={10} color="#ef4444" />}
      </button>
    );
  };

  const selectedEntries = pinAssignments.get(selectedPin) || [];
  const filteredGuide = activeProtocol === 'ALL'
    ? LOOPBACK_WIRING_GUIDE
    : LOOPBACK_WIRING_GUIDE.filter((g) => g.protocol.includes(activeProtocol));

  return (
    <div
      style={{
        position: 'fixed', inset: 0, background: 'rgba(2, 6, 23, 0.72)', zIndex: 1200,
        display: 'flex', justifyContent: 'flex-end', backdropFilter: 'blur(3px)'
      }}
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: 'min(560px, 95vw)', height: '100%', background: '#0f172a',
          borderLeft: '1px solid #334155', display: 'flex', flexDirection: 'column',
          color: '#f8fafc', boxShadow: '-8px 0 30px rgba(0,0,0,0.5)'
        }}
      >
        {/* Header */}
        <div style={{
          padding: '0.9rem 1.1rem', borderBottom: '1px solid #1e293b',
          display: 'flex', justifyContent: 'space-between', alignItems: 'center'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <ArrowRightLeft size={20} color="#38bdf8" />
            <div>
              <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700 }}>
                Hardware Loopback & Pinout Conflict Visualizer
              </h3>
              <span style={{ fontSize: '0.72rem', color: '#94a3b8' }}>
                Live Probe Topology + Physical Jumper Mapping
              </span>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <button
              onClick={refreshBoard}
              disabled={scanning}
              style={{
                display: 'flex', alignItems: 'center', gap: '0.3rem',
                padding: '0.3rem 0.6rem', borderRadius: '6px', border: '1px solid #334155',
                background: '#1e293b', color: '#e2e8f0', fontSize: '0.75rem', cursor: 'pointer'
              }}
            >
              <RefreshCw size={13} className={scanning ? 'spin' : ''} /> Scan
            </button>
            <button
              onClick={onClose}
              style={{
                background: 'transparent', border: 'none', color: '#94a3b8',
                cursor: 'pointer', padding: '0.25rem'
              }}
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Body */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '1rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {/* Live Hardware Identity Card */}
          <div style={{
            background: '#161f33', border: `1px solid ${boardInfo?.connected ? '#22c55e66' : '#334155'}`,
            borderRadius: '8px', padding: '0.75rem'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
              <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.82rem', fontWeight: 700 }}>
                <Cpu size={15} color={boardInfo?.connected ? '#22c55e' : '#64748b'} />
                {boardInfo?.connected ? (boardInfo.boardName || boardInfo.targetMcu) : 'No Physical Target Detected'}
              </span>
              <span style={{
                fontSize: '0.7rem', padding: '0.12rem 0.45rem', borderRadius: '10px', fontWeight: 600,
                background: boardInfo?.connected ? 'rgba(34,197,94,0.15)' : 'rgba(100,116,139,0.2)',
                color: boardInfo?.connected ? '#4ade80' : '#94a3b8'
              }}>
                {boardInfo?.connected ? `${boardInfo.interface || 'SWD'} • ${boardInfo.comPort || 'Connected'}` : 'Disconnected'}
              </span>
            </div>
            <div style={{ fontSize: '0.74rem', color: '#94a3b8' }}>
              MCU: <strong style={{ color: '#e2e8f0' }}>{boardInfo?.targetMcu || 'Not connected'}</strong>
              {boardInfo?.serialNumber && <> • Serial: <code>{boardInfo.serialNumber}</code></>}
              {' '}• Active Mapped Agents: <strong>{boardInfo?.pinMap ? Object.keys(boardInfo.pinMap).length : 0}</strong>
            </div>
          </div>

          {/* Conflict Alert Banner */}
          {conflicts.length > 0 ? (
            <div style={{
              background: 'rgba(239, 68, 68, 0.12)', border: '1px solid #ef4444',
              borderRadius: '8px', padding: '0.7rem'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#f87171', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                <ShieldAlert size={15} /> Detected {conflicts.length} Pin Multiplexing Conflict(s)
              </div>
              {conflicts.map((c, idx) => (
                <div key={idx} style={{ fontSize: '0.74rem', color: '#fecaca', marginTop: '0.2rem' }}>
                  <strong>{c.pin}</strong> claimed by: {c.agents.map((a) => `${a.agent} (${a.signal})`).join(' AND ')}
                </div>
              ))}
            </div>
          ) : (
            <div style={{
              background: 'rgba(34, 197, 94, 0.08)', border: '1px solid rgba(34, 197, 94, 0.35)',
              borderRadius: '8px', padding: '0.55rem 0.75rem', display: 'flex', alignItems: 'center', gap: '0.45rem',
              fontSize: '0.75rem', color: '#4ade80'
            }}>
              <CheckCircle2 size={14} /> Zero pin conflicts detected in active target pin map (PA13/PA14 SWD protected).
            </div>
          )}

          {/* Protocol Filter Pills */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
            {['ALL', 'UART', 'SPI', 'I2C', 'CAN', 'GPIO', 'ADC', 'PWM', 'SWD'].map((proto) => (
              <button
                key={proto}
                onClick={() => setActiveProtocol(proto)}
                style={{
                  padding: '0.2rem 0.55rem', borderRadius: '12px', fontSize: '0.7rem', fontWeight: 600,
                  border: `1px solid ${activeProtocol === proto ? '#38bdf8' : '#334155'}`,
                  background: activeProtocol === proto ? 'rgba(56,189,248,0.18)' : '#1e293b',
                  color: activeProtocol === proto ? '#38bdf8' : '#94a3b8', cursor: 'pointer'
                }}
              >
                {proto}
              </button>
            ))}
          </div>

          {/* Interactive LQFP MCU Pinout Visualizer */}
          <div style={{ background: '#111827', border: '1px solid #1e293b', borderRadius: '8px', padding: '0.8rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#e2e8f0' }}>
                Interactive Target Package Pinout (Click any pin)
              </span>
              {!boardInfo?.pinMap && (
                <span style={{ fontSize: '0.68rem', color: '#f59e0b' }}>
                  No live pinMap yet — showing SWD reservation
                </span>
              )}
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.2fr 1fr', gap: '0.5rem', alignItems: 'center' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                {LQFP48_LEFT.map(renderPinChip)}
              </div>

              <div style={{
                background: '#0b1120', border: '2px solid #334155', borderRadius: '8px',
                padding: '0.75rem', textAlign: 'center', display: 'flex', flexDirection: 'column', gap: '0.45rem'
              }}>
                <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#38bdf8', fontFamily: 'monospace' }}>
                  {boardInfo?.targetMcu || 'TARGET MCU'}
                </div>
                <div style={{ fontSize: '0.68rem', color: '#94a3b8', borderTop: '1px solid #1e293b', paddingTop: '0.4rem' }}>
                  Selected Pin: <strong style={{ color: '#fff' }}>{selectedPin}</strong>
                </div>
                {selectedEntries.length > 0 ? (
                  selectedEntries.map((ent, idx) => (
                    <div key={idx} style={{
                      fontSize: '0.68rem', background: '#1e293b', borderRadius: '4px', padding: '0.25rem 0.35rem', color: '#e2e8f0'
                    }}>
                      <strong>{ent.agent}</strong>
                      <div style={{ color: '#94a3b8' }}>{ent.signal}</div>
                    </div>
                  ))
                ) : (
                  <div style={{ fontSize: '0.68rem', color: '#64748b' }}>Unassigned GPIO / Available</div>
                )}
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                {LQFP48_RIGHT.map(renderPinChip)}
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.25rem', marginTop: '0.5rem' }}>
              {LQFP48_BOTTOM.map(renderPinChip)}
            </div>
          </div>

          {/* Physical Loopback Jumper Wiring Table */}
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.82rem', fontWeight: 700, marginBottom: '0.5rem' }}>
              <Cable size={15} color="#38bdf8" /> Hardware Loopback Jumper & Bus Connections
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
              {filteredGuide.map((item) => (
                <div
                  key={item.protocol}
                  style={{
                    background: '#161f33', border: '1px solid #1e293b',
                    borderLeft: `3px solid ${item.color}`, borderRadius: '6px', padding: '0.55rem 0.7rem'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ fontWeight: 700, fontSize: '0.76rem', color: item.color }}>{item.protocol}</span>
                    <code style={{ fontSize: '0.72rem', color: '#f8fafc', background: '#0b1120', padding: '0.1rem 0.4rem', borderRadius: '4px' }}>
                      {item.jumper}
                    </code>
                  </div>
                  <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginTop: '0.25rem' }}>{item.note}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Multi-Instance IP Selector & Graph-Colored Pinmux Phase Scheduler */}
          <div style={{ background: '#111827', border: '1px solid #1e293b', borderRadius: '8px', padding: '0.8rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.55rem', gap: '0.4rem', flexWrap: 'wrap' }}>
              <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.82rem', fontWeight: 700, color: '#e2e8f0' }}>
                <Layers size={15} color="#a855f7" /> Multi-Instance Selector & Pinmux Phase Scheduler
              </span>
              <button
                onClick={computeSchedule}
                disabled={scheduleLoading}
                style={{
                  padding: '0.22rem 0.55rem', borderRadius: '6px', border: '1px solid #334155',
                  background: '#1e293b', color: '#e2e8f0', fontSize: '0.7rem', cursor: 'pointer'
                }}
              >
                {scheduleLoading ? 'Scheduling...' : 'Recompute Phases'}
              </button>
            </div>

            <div style={{ fontSize: '0.71rem', color: '#94a3b8', marginBottom: '0.5rem' }}>
              Select multiple hardware IP instances (e.g. USART1/2/3, SPI1/2, I2C1/2). Selections persist for pipeline runs and resolve pin contention via CMD:DEINIT / CMD:MUX phases.
            </div>

            {runFeedback && (
              <div style={{ fontSize: '0.72rem', color: '#38bdf8', marginBottom: '0.45rem', background: 'rgba(56,189,248,0.1)', padding: '0.35rem 0.5rem', borderRadius: '4px' }}>
                {runFeedback}
              </div>
            )}

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginBottom: '0.7rem' }}>
              {MULTI_INSTANCE_SLUGS.map((slug) => {
                const instList = availableInstances[slug] || [];
                const activeList = selectedInstances[slug] || [];
                return (
                  <div key={slug} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem', background: '#161f33', padding: '0.4rem 0.55rem', borderRadius: '6px' }}>
                    <span style={{ fontSize: '0.72rem', fontWeight: 700, color: '#cbd5e1', minWidth: '48px' }}>{slug.toUpperCase()}</span>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', flex: 1 }}>
                      {instList.length > 0 ? instList.map((inst) => {
                        const checked = activeList.includes(inst);
                        return (
                          <button
                            key={inst}
                            onClick={() => toggleInstance(slug, inst)}
                            style={{
                              padding: '0.15rem 0.45rem', borderRadius: '4px', fontSize: '0.68rem', fontFamily: 'monospace',
                              border: `1px solid ${checked ? '#a855f7' : '#334155'}`,
                              background: checked ? 'rgba(168,85,247,0.22)' : '#0f172a',
                              color: checked ? '#e9d5ff' : '#94a3b8', cursor: 'pointer'
                            }}
                          >
                            {inst}
                          </button>
                        );
                      }) : (
                        <span style={{ fontSize: '0.68rem', color: '#64748b' }}>Agent backend offline</span>
                      )}
                    </div>
                    {instList.length > 0 && (
                      <button
                        onClick={() => handleRunAgentWithInstances(slug)}
                        title={`Run ${slug.toUpperCase()} validation across selected instances`}
                        style={{
                          display: 'inline-flex', alignItems: 'center', gap: '0.2rem',
                          padding: '0.18rem 0.45rem', borderRadius: '4px', border: '1px solid #22c55e66',
                          background: 'rgba(34,197,94,0.12)', color: '#4ade80', fontSize: '0.68rem', cursor: 'pointer'
                        }}
                      >
                        <Play size={10} /> Run
                      </button>
                    )}
                  </div>
                );
              })}
            </div>

            {scheduleError && (
              <div style={{ fontSize: '0.72rem', color: '#f87171', marginBottom: '0.4rem' }}>
                Pinmux scheduler unavailable: {scheduleError}
              </div>
            )}

            {scheduleReport && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                <div style={{ fontSize: '0.72rem', color: '#cbd5e1', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.3rem' }}>
                  <span>Graph-Colored Phases: <strong>{scheduleReport.total_phases}</strong></span>
                  <span>Targets: <strong>{scheduleReport.total_targets}</strong></span>
                  <span>Contested Pins: <strong>{scheduleReport.conflicts?.length || 0}</strong></span>
                </div>

                {Array.isArray(scheduleReport.conflicts) && scheduleReport.conflicts.length > 0 && (
                  <div style={{ background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.35)', borderRadius: '6px', padding: '0.45rem 0.6rem' }}>
                    <div style={{ fontSize: '0.72rem', fontWeight: 700, color: '#fbbf24', marginBottom: '0.2rem' }}>
                      Shared-Pin Contention Isolated Automatically
                    </div>
                    {scheduleReport.conflicts.map((c, ci) => (
                      <div key={ci} style={{ fontSize: '0.69rem', color: '#fde68a' }}>
                        <strong>{c.pin}</strong> shared by {Array.isArray(c.owners) ? c.owners.join(' / ') : ''}
                      </div>
                    ))}
                  </div>
                )}

                {Array.isArray(scheduleReport.phases) && scheduleReport.phases.map((ph) => (
                  <div key={ph.phase} style={{ background: '#0b1120', border: '1px solid #1e293b', borderRadius: '6px', padding: '0.5rem 0.6rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' }}>
                      <span style={{ fontSize: '0.74rem', fontWeight: 700, color: '#38bdf8' }}>Phase {ph.phase}</span>
                      <span style={{ fontSize: '0.68rem', fontFamily: 'monospace', color: '#94a3b8' }}>
                        {(ph.instances || []).join(', ')}
                      </span>
                    </div>
                    {Array.isArray(ph.deinit_before) && ph.deinit_before.length > 0 && (
                      <div style={{ fontSize: '0.68rem', color: '#f87171', fontFamily: 'monospace', marginBottom: '0.2rem' }}>
                        Pre-phase De-init: {ph.deinit_before.map((d) => `${d.cmd} [${(d.shared_pins || []).join(',')}]`).join(' | ')}
                      </div>
                    )}
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                      {(ph.pin_mux_actions || []).map((act, ai) => (
                        <span
                          key={ai}
                          style={{
                            fontSize: '0.66rem', fontFamily: 'monospace', background: '#161f33',
                            border: '1px solid #334155', color: '#e2e8f0', borderRadius: '4px', padding: '0.12rem 0.35rem'
                          }}
                          title={Object.entries(act.pins || {}).map(([p, sig]) => `${p}=${sig}`).join(', ')}
                        >
                          {act.cmd} ({Object.keys(act.pins || {}).join('/') || 'auto'})
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
