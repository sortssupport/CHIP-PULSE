import React, { useCallback, useEffect, useState } from 'react';
import { Settings, RefreshCw, Server, Copy, Check } from 'lucide-react';
import SystemInfoPanel from './SystemInfoPanel';
import { API_BASE, getAgentsList } from '../services/api';

const SERVICES = [
  { name: 'Flasher', port: 8012, path: '/health' },
  ...getAgentsList().map((a) => ({ name: a.name.replace(' Agent', ''), port: a.port, path: `/api/${a.slug}/status` })),
];

const START_CMD = 'start_all_agents.bat';

// up: service answered | busy: another program holds the port | down: nothing listening
async function probe(svc) {
  try {
    const r = await fetch(`${API_BASE}:${svc.port}${svc.path}`, { signal: AbortSignal.timeout(1500) });
    if (r.ok) return 'up';
  } catch { /* fall through */ }
  try {
    await fetch(`${API_BASE}:${svc.port}/`, { mode: 'no-cors', signal: AbortSignal.timeout(1200) });
    return 'busy';
  } catch {
    return 'down';
  }
}

const STATE = {
  up: { label: 'Running', color: 'var(--c-green)', bg: 'rgba(19,133,74,0.08)' },
  busy: { label: 'Port used by another program', color: 'var(--c-amber)', bg: 'rgba(183,112,10,0.09)' },
  down: { label: 'Not running', color: 'var(--c-red)', bg: 'rgba(200,50,43,0.07)' },
  wait: { label: 'Checking...', color: 'var(--ink-3)', bg: 'transparent' },
};

export default function SettingsPanel() {
  const [status, setStatus] = useState({});
  const [checking, setChecking] = useState(false);
  const [copied, setCopied] = useState(false);

  const check = useCallback(async () => {
    setChecking(true);
    const results = await Promise.all(SERVICES.map(probe));
    setStatus(Object.fromEntries(SERVICES.map((s, i) => [s.port, results[i]])));
    setChecking(false);
  }, []);

  useEffect(() => {
    check();
    const id = setInterval(check, 15000);
    return () => clearInterval(id);
  }, [check]);

  const counts = Object.values(status).reduce((c, s) => ({ ...c, [s]: (c[s] || 0) + 1 }), {});
  const busy = SERVICES.filter((s) => status[s.port] === 'busy');
  const allDown = Object.keys(status).length > 0 && !counts.up;

  const copy = () => {
    navigator.clipboard?.writeText(START_CMD).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '1rem', flexWrap: 'wrap' }}>
        <h2 className="panel-title" style={{ margin: 0 }}>
          <Settings size={20} /> Settings
        </h2>
        <span style={{ fontSize: '0.8rem', color: 'var(--ink-3)' }}>
          {counts.up || 0} of {SERVICES.length} services running
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1.25rem', alignItems: 'start' }}>
        {/* Board */}
        <SystemInfoPanel />

        {/* Services */}
        <div style={{ border: '1px solid var(--line-strong)', borderRadius: 'var(--radius-md)', padding: '1rem', background: 'var(--surface-2)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
            <h3 style={{ fontSize: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Server size={17} /> Services
            </h3>
            <button className="btn btn-secondary" onClick={check} disabled={checking} style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}>
              <RefreshCw size={14} style={checking ? { animation: 'cp-spin 1s linear infinite' } : undefined} />
              Check again
            </button>
          </div>

          {allDown && (
            <div style={{ fontSize: '0.8rem', color: 'var(--ink-2)', background: 'var(--amber-soft)', border: '1px solid rgba(183,112,10,0.25)', borderRadius: '10px', padding: '0.65rem 0.8rem', marginBottom: '0.75rem', lineHeight: 1.5 }}>
              The services are not running. Double-click
              <button onClick={copy} title="Copy" style={{ margin: '0 0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.78rem', background: '#fff', border: '1px solid var(--line-strong)', borderRadius: '6px', padding: '0.05rem 0.45rem', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '0.3rem', color: 'var(--ink)' }}>
                {START_CMD} {copied ? <Check size={12} /> : <Copy size={12} />}
              </button>
              in the project folder, then wait about 20 seconds.
            </div>
          )}

          {busy.length > 0 && (
            <div style={{ fontSize: '0.8rem', color: 'var(--ink-2)', background: 'rgba(183,112,10,0.08)', border: '1px solid rgba(183,112,10,0.25)', borderRadius: '10px', padding: '0.65rem 0.8rem', marginBottom: '0.75rem', lineHeight: 1.5 }}>
              Another program is using port {busy.map((b) => b.port).join(', ')}. Close that program, then start the services again.
            </div>
          )}

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: '0.4rem' }}>
            {SERVICES.map((s) => {
              const st = STATE[status[s.port] || 'wait'];
              return (
                <div key={s.port} title={`${s.name} · port ${s.port} · ${st.label}`}
                  style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.45rem 0.6rem', borderRadius: '9px', border: '1px solid var(--line)', background: st.bg, minWidth: 0 }}>
                  <span style={{ width: 8, height: 8, borderRadius: '50%', background: st.color, flex: 'none' }} />
                  <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--ink)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.name}</span>
                  <span style={{ marginLeft: 'auto', fontSize: '0.7rem', color: 'var(--ink-3)', fontFamily: 'var(--font-mono)' }}>{s.port}</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
