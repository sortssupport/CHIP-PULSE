import React, { useEffect, useRef, useState } from 'react';
import { Check, ArrowRight, Usb, Upload, Play, BarChart3, Cpu, Sparkles, Server, FileCheck2, CircuitBoard } from 'lucide-react';
import { getAgents, scanConnectedBoard, getMCUTelemetryResults, getAIEngineStatus } from '../services/api';

const GROUPS = [
  { title: 'Basic connections', names: ['UART', 'SPI', 'I2C', 'CAN', 'GPIO', 'ADC', 'DAC', 'PWM'] },
  { title: 'Fast connections', names: ['Ethernet', 'USB', 'PCIe', 'eMMC'] },
  { title: 'Display', names: ['HDMI', 'eDP', 'TFT'] },
];

const go = (id) => (id === 'section-ai'
  ? window.dispatchEvent(new CustomEvent('cp-open-ai'))
  : document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }));

function useCountUp(target, ms = 900) {
  const [v, setV] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    const start = performance.now(), a = from.current, b = target || 0;
    let raf;
    const tick = (now) => {
      const t = Math.min(1, (now - start) / ms);
      const e = 1 - Math.pow(1 - t, 3);
      setV(Math.round(a + (b - a) * e));
      if (t < 1) raf = requestAnimationFrame(tick); else from.current = b;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}

function Ring({ value, tone }) {
  const r = 34, c = 2 * Math.PI * r;
  const shown = useCountUp(value);
  return (
    <div className="cp-ring">
      <svg viewBox="0 0 84 84" width="84" height="84">
        <circle cx="42" cy="42" r={r} className="cp-ring-track" />
        <circle cx="42" cy="42" r={r} className={`cp-ring-bar tone-${tone}`}
          strokeDasharray={c} strokeDashoffset={c * (1 - (value || 0) / 100)} />
      </svg>
      <span className="cp-ring-num">{shown}<small>%</small></span>
    </div>
  );
}

function Kpi({ label, value, hint, tone = 'ink', children }) {
  const n = useCountUp(value);
  return (
    <div className="cp-kpi">
      <div className="cp-kpi-label">{label}</div>
      <div className="cp-kpi-body">
        {children || <div className={`cp-kpi-num tone-${tone}`}>{n}</div>}
      </div>
      <div className="cp-kpi-hint">{hint}</div>
    </div>
  );
}

export default function ClientDashboard({ onAgentClick }) {
  const [d, setD] = useState(null);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      const [agents, board, tel, ai] = await Promise.all([
        getAgents().catch(() => []),
        scanConnectedBoard().catch(() => null),
        getMCUTelemetryResults().catch(() => ({})),
        getAIEngineStatus().catch(() => null),
      ]);
      if (alive) setD({ agents, board, tel, ai });
    };
    load();
    const id = setInterval(load, 5000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const agents = d?.agents || [];
  const byName = Object.fromEntries(agents.map((a) => [a.name.replace(' Agent', ''), a]));
  const pass = agents.reduce((s, a) => s + (a.pass || 0), 0);
  const fail = agents.reduce((s, a) => s + (a.fail || 0), 0);
  const blocked = agents.reduce((s, a) => s + (a.blocked || 0), 0);
  const total = pass + fail + blocked;
  const rate = total ? Math.round((pass / total) * 100) : 0;
  const tested = agents.filter((a) => (a.pass || 0) + (a.fail || 0) + (a.blocked || 0) > 0).length;

  const flasherUp = !!d?.board && d.board.status !== 'BACKEND_OFFLINE';
  const servicesUp = agents.filter((a) => a.status !== 'OFFLINE').length + (flasherUp ? 1 : 0);
  const boardOn = d?.board?.status === 'HARDWARE_DETECTED';
  const flashed = !!d?.tel?.firmwareFlashed;

  // One clear sentence + one next action
  let hero;
  if (!d) hero = { tone: 'idle', title: 'Checking your setup...', text: 'One moment.', action: null };
  else if (servicesUp === 0) hero = { tone: 'idle', title: 'The services are off', text: 'Start the backend services to begin testing.', action: ['Open Settings', 'section-settings'] };
  else if (!boardOn) hero = { tone: 'idle', title: 'Connect your board', text: 'Plug the board in with a USB cable, then press Scan Board.', action: ['Connect Board', 'section-execution'] };
  else if (!flashed) hero = { tone: 'warn', title: 'Board connected. Load the test code.', text: `${d.board.boardName} is ready. Load the test code to start.`, action: ['Load Test Code', 'section-execution'] };
  else if (!total) hero = { tone: 'warn', title: 'Ready to test', text: 'Run the tests to check every part of the chip.', action: ['Run Tests', 'section-execution'] };
  else if (!fail) hero = { tone: 'good', title: 'All tests passed', text: `${pass} of ${total} checks passed across ${tested} parts of the chip.`, action: ['See Results', 'section-results'] };
  else hero = { tone: 'bad', title: `${fail} problem${fail > 1 ? 's' : ''} found`, text: `${pass} of ${total} checks passed. AI can explain what went wrong.`, action: ['Ask AI Why', 'section-ai'] };

  const steps = [
    { label: 'Connect board', icon: Usb, done: boardOn },
    { label: 'Load test code', icon: Upload, done: flashed },
    { label: 'Run tests', icon: Play, done: total > 0 },
    { label: 'See results', icon: BarChart3, done: total > 0 && fail === 0 },
  ];
  const current = steps.findIndex((s) => !s.done);

  const tileState = (a) => {
    if (!a || a.status === 'OFFLINE') return ['off', 'Service off'];
    if (a.isRunning) return ['run', 'Testing now'];
    if (a.fail > 0) return ['bad', `${a.fail} failed`];
    if (a.pass > 0) return ['good', `${a.pass} passed`];
    if (a.blocked > 0) return ['warn', 'Blocked'];
    return ['idle', 'Not tested'];
  };

  return (
    <>
      {/* 1. Status */}
      <div className={`cp-hero tone-${hero.tone}`}>
        <div className="cp-hero-main">
          <span className="cp-hero-eyebrow"><span className="cp-hero-dot" /> Status</span>
          <h2 className="cp-hero-title">{hero.title}</h2>
          <p className="cp-hero-text">{hero.text}</p>
          {hero.action && (
            <button className="btn btn-primary cp-hero-btn" onClick={() => go(hero.action[1])}>
              {hero.action[0]} <ArrowRight size={16} />
            </button>
          )}
        </div>
        <ol className="cp-steps">
          {steps.map((s, i) => {
            const Icon = s.icon;
            const state = s.done ? 'done' : i === current ? 'now' : 'todo';
            return (
              <li key={s.label} className={`cp-step ${state}`}>
                <span className="cp-step-icon">{s.done ? <Check size={18} /> : <Icon size={18} />}</span>
                <span className="cp-step-num">Step {i + 1}</span>
                <span className="cp-step-label">{s.label}</span>
              </li>
            );
          })}
        </ol>
      </div>

      {/* 2. Key numbers */}
      <Kpi label="Pass rate" hint={total ? `${pass} of ${total} checks passed` : 'No tests run yet'}>
        <Ring value={rate} tone={!total ? 'idle' : fail ? 'bad' : 'good'} />
      </Kpi>
      <Kpi label="Tests run" value={total} hint={blocked ? `${blocked} could not run` : 'Checks done on the board'} />
      <Kpi label="Problems found" value={fail} tone={fail ? 'bad' : 'good'} hint={fail ? 'Open AI Help to see why' : 'Nothing failed'} />
      <Kpi label="Parts tested" value={tested} hint={`out of ${agents.length || 15} chip parts`} />

      {/* 3. Chip health map */}
      <div className="cp-map">
        <div className="cp-card-head">
          <h3><CircuitBoard size={18} /> Chip health map</h3>
          <div className="cp-legend">
            <span className="good">Passed</span><span className="bad">Failed</span><span className="idle">Not tested</span><span className="off">Service off</span>
          </div>
        </div>
        {GROUPS.map((g) => (
          <div key={g.title} className="cp-map-group">
            <div className="cp-map-title">{g.title}</div>
            <div className="cp-map-tiles">
              {g.names.map((n) => {
                const a = byName[n];
                const [st, txt] = tileState(a);
                return (
                  <button key={n} className={`cp-tile ${st}`} onClick={() => onAgentClick?.(`${n} Agent`)} title={`Open ${n}`}>
                    <span className="cp-tile-name">{n}</span>
                    <span className="cp-tile-state">{txt}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* 4. System at a glance */}
      <div className="cp-sys">
        <div className="cp-card-head"><h3><Cpu size={18} /> Your setup</h3></div>
        <ul className="cp-sys-list">
          <li><CircuitBoard size={16} /><span>Board</span><b className={boardOn ? 'good' : 'muted'}>{boardOn ? d.board.boardName : 'Not connected'}</b></li>
          <li><Cpu size={16} /><span>Chip</span><b className={boardOn ? '' : 'muted'}>{boardOn ? d.board.targetMcu : '—'}</b></li>
          <li><FileCheck2 size={16} /><span>Test code</span><b className={flashed ? 'good' : 'muted'}>{flashed ? 'Loaded' : 'Not loaded'}</b></li>
          <li><Sparkles size={16} /><span>AI</span><b className={d?.ai?.isOnline ? 'good' : 'muted'}>{d?.ai ? (d.ai.isOnline ? 'Online' : 'Offline (local)') : '—'}</b></li>
          <li><Server size={16} /><span>Services</span><b className={servicesUp === 16 ? 'good' : servicesUp ? 'warn' : 'bad'}>{servicesUp} of 16 running</b></li>
        </ul>
        <button className="btn btn-secondary cp-sys-btn" onClick={() => go('section-settings')}>Open Settings</button>
      </div>
    </>
  );
}
