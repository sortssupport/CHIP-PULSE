import React, { useEffect, useState } from 'react';
import { getSystemInfo, scanConnectedBoard } from '../services/api';
import { Cpu } from 'lucide-react';

export default function SystemInfoPanel() {
  const [info, setInfo] = useState(null);

  const fetchInfo = async () => {
    try {
      const [sys, board] = await Promise.all([
        getSystemInfo().catch(() => ({})),
        scanConnectedBoard().catch(() => null),
      ]);
      const connected = board?.status === 'HARDWARE_DETECTED';
      const backendOffline = !board || board?.status === 'BACKEND_OFFLINE';
      setInfo({
        connected,
        backendOffline,
        boardName: board?.boardName || sys?.boardName || 'No Hardware Connected',
        socName: board?.targetMcu || sys?.socName || 'None Detected',
        connectionType: board?.interface || sys?.connectionType || 'Disconnected',
        comPort: board?.comPort || sys?.comPort || 'None',
        detectionSource: board?.detectionMethod || (connected ? 'USB / PyOCD SWD Probe' : 'No Probe'),
        uniqueId: board?.uniqueId || board?.probeId || 'N/A',
      });
    } catch {
      setInfo({
        connected: false,
        backendOffline: true,
        boardName: 'Backend Offline',
        socName: 'Unavailable',
        connectionType: 'Disconnected',
        comPort: 'None',
        detectionSource: 'Service Unreachable',
        uniqueId: 'N/A',
      });
    }
  };

  useEffect(() => {
    fetchInfo();
    const pollMs = info?.backendOffline ? 1500 : 5000;
    const interval = setInterval(fetchInfo, pollMs);
    const offReady = window.electronAPI?.onBackendReady?.(fetchInfo);
    window.addEventListener('mcu-board-updated', fetchInfo);
    return () => {
      clearInterval(interval);
      if (offReady) offReady();
      window.removeEventListener('mcu-board-updated', fetchInfo);
    };
  }, [info?.backendOffline]);

  if (!info) return <div className="panel" style={{ height: '100%' }}>Probing hardware interfaces...</div>;

  const badgeColor = info.connected ? '#22c55e' : info.backendOffline ? '#f59e0b' : '#ef4444';
  const badgeText = info.connected ? 'Hardware Attached' : info.backendOffline ? 'Backend Offline' : 'No Board Connected';

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', height: '100%', boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.4rem' }}>
        <h2 className="panel-title" style={{ fontSize: '0.95rem', margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Cpu size={18} color="var(--accent-color)" /> Hardware System Info
        </h2>
        <span style={{ fontSize: '0.72rem', color: badgeColor, fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: badgeColor, display: 'inline-block' }} />
          {badgeText}
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', flex: 1, alignItems: 'center' }}>
        <div style={{ background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Target MCU</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: info.connected ? '#3b82f6' : 'var(--text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.socName}>
            {info.socName}
          </div>
        </div>

        <div style={{ background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Detected Board</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.boardName}>
            {info.boardName}
          </div>
        </div>

        <div style={{ background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Interface &amp; Link</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: info.connected ? '#10b981' : '#f87171' }}>
            {info.connectionType}
          </div>
        </div>

        <div style={{ background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Serial / Channel</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: '#f59e0b' }}>
            {info.comPort}
          </div>
        </div>

        <div style={{ background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Probe Source</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.detectionSource}>
            {info.detectionSource}
          </div>
        </div>

        <div style={{ background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Probe Serial / ID</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 500, fontFamily: 'monospace', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.uniqueId}>
            {info.uniqueId}
          </div>
        </div>
      </div>
    </div>
  );
}
