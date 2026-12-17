import React from 'react';
import { runAgentTest, stopAgentTest } from '../services/api';
import { Play, Square, FileTerminal, Settings2 } from 'lucide-react';

export default function AgentCard({ agent, onClick }) {
  const getStatusColor = (status) => {
    const s = String(status || '').toUpperCase();
    if (s.includes('RUN') || s === 'CONNECTED') return 'var(--c-green)';
    if (s.includes('DISCONNECT') || s.includes('ERR') || s === 'OFFLINE') return 'var(--c-red)';
    if (s === 'READY' || s === 'PASS') return 'var(--c-blue)';
    return 'var(--text-secondary)';
  };

  const isRunning = agent.isRunning || String(agent.status || '').toUpperCase().includes('RUN');

  const handleLogsClick = (e) => {
    e.stopPropagation();
    window.dispatchEvent(new CustomEvent('mcu-filter-agent-logs', { detail: { agent: agent.name } }));
    const el = document.getElementById('section-logs');
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSettingsClick = (e) => {
    e.stopPropagation();
    if (onClick) onClick();
  };

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: '1rem', cursor: 'pointer', transition: 'border-color 0.2s' }} onClick={onClick}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h3 style={{ fontSize: '1.125rem', fontWeight: 'bold', margin: 0 }}>{agent.name}</h3>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{agent.type} IP</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
          <div style={{
            width: '8px', height: '8px', borderRadius: '50%',
            backgroundColor: getStatusColor(agent.status),
            boxShadow: isRunning ? '0 0 8px var(--c-green)' : 'none',
            animation: isRunning ? 'pulse 1.5s infinite' : 'none'
          }} />
          <span style={{ fontSize: '0.75rem', fontWeight: 600, color: getStatusColor(agent.status) }}>
            {isRunning ? 'RUNNING' : (agent.status || 'IDLE')}
          </span>
        </div>
      </div>

      <div style={{
        display: 'flex', justifyContent: 'space-around', alignItems: 'center',
        padding: '0.4rem 0', background: 'var(--bg-secondary)', borderRadius: '6px',
        border: '1px solid var(--border-color)'
      }}>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
          <span style={{ color: 'var(--status-pass)', fontWeight: 700, fontSize: '1.1rem' }}>
            {agent.pass ?? 0}
          </span>
          <span style={{ color: 'var(--text-secondary)', fontSize: '0.72rem', fontWeight: 500 }}>Pass</span>
        </div>
        <div style={{ width: '1px', height: '24px', background: 'var(--border-color)' }} />
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
          <span style={{ color: (agent.fail || 0) > 0 ? 'var(--status-fail)' : 'var(--text-secondary)', fontWeight: 700, fontSize: '1.1rem' }}>
            {agent.fail ?? 0}
          </span>
          <span style={{ color: 'var(--text-secondary)', fontSize: '0.72rem', fontWeight: 500 }}>Fail</span>
        </div>
        <div style={{ width: '1px', height: '24px', background: 'var(--border-color)' }} />
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
          <span style={{ color: (agent.blocked || 0) > 0 ? 'var(--status-blocked)' : 'var(--text-secondary)', fontWeight: 700, fontSize: '1.1rem' }}>
            {agent.blocked ?? 0}
          </span>
          <span style={{ color: 'var(--text-secondary)', fontSize: '0.72rem', fontWeight: 500 }}>Blocked</span>
        </div>
      </div>

      <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textAlign: 'center' }}>
        Last run: <strong style={{ color: 'var(--text-primary)' }}>{agent.lastRun || 'Not run yet'}</strong>
      </div>

      <div style={{ display: 'flex', gap: '0.5rem', marginTop: 'auto' }}>
        <button 
          className="btn btn-primary" 
          style={{ flex: 1, padding: '0.25rem', backgroundColor: agent.isRunning ? 'var(--status-fail)' : 'var(--accent-color)' }}
          onClick={(e) => { 
            e.stopPropagation(); 
            if (agent.isRunning) {
              stopAgentTest(agent.name);
            } else {
              runAgentTest(agent.name);
            }
          }}
          disabled={agent.status === 'Disconnected' && agent.name !== 'UART Agent'}
        >
          {agent.isRunning ? <><Square size={14} /> Stop</> : <><Play size={14} /> Run</>}
        </button>
        <button 
          className="btn btn-secondary" 
          style={{ flex: 1, padding: '0.25rem' }}
          onClick={handleLogsClick}
          title={`Filter console logs to ${agent.name}`}
        >
          <FileTerminal size={14} /> Logs
        </button>
        <button 
          className="btn btn-secondary" 
          style={{ padding: '0.25rem' }}
          onClick={handleSettingsClick}
          title={`Configure ${agent.name}`}
        >
          <Settings2 size={14} />
        </button>
      </div>
    </div>
  );
}
