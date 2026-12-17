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
        boardName: backendOffline ? 'Service offline' : (board?.boardName || sys?.boardName || 'No board'),
        socName: backendOffline ? 'Start the service to find your board' : (board?.targetMcu || sys?.socName || 'Not found'),
        connectionType: board?.interface || sys?.connectionType || 'Disconnected',
        comPort: board?.comPort || sys?.comPort || 'None',
        detectionSource: board?.detectionMethod || (connected ? 'USB / PyOCD SWD Probe' : 'No Probe'),
        uniqueId: board?.uniqueId || board?.probeId || 'N/A',
      });
    } catch {
      setInfo({
        connected: false,
        backendOffline: true,
        boardName: 'Service offline',
        socName: 'Start the service to find your board',
        connectionType: 'Disconnected',
        comPort: 'None',
        detectionSource: 'Service Unreachable',
        uniqueId: 'N/A',
      });
    }
  };

  useEffect(() => {
    fetchInfo();
    const pollMs = info?.backendOffline ? 5000 : 8000;
    const interval = setInterval(fetchInfo, pollMs);
    const offReady = window.electronAPI?.onBackendReady?.(fetchInfo);
    window.addEventListener('mcu-board-updated', fetchInfo);
    return () => {
      clearInterval(interval);
      if (offReady) offReady();
      window.removeEventListener('mcu-board-updated', fetchInfo);
    };
  }, [info?.backendOffline]);

  if (!info) return <div className="panel" style={{ height: '100%' }}>Looking for your board...</div>;

  const badgeColor = info.connected ? 'var(--c-green)' : info.backendOffline ? 'var(--c-amber)' : 'var(--c-red)';
  const badgeText = info.connected ? 'Board Connected' : info.backendOffline ? 'Service Offline' : 'No Board';

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', height: '100%', boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.4rem' }}>
        <h2 className="panel-title" style={{ fontSize: '0.95rem', margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Cpu size={18} color="var(--accent-color)" /> Board Info
        </h2>
        <span style={{ fontSize: '0.72rem', color: badgeColor, fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: badgeColor, display: 'inline-block' }} />
          {badgeText}
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: '0.5rem', flex: 1, alignItems: 'center' }}>
        <div style={{ minWidth: 0, background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Chip</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: info.connected ? 'var(--c-blue)' : 'var(--text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.socName}>
            {info.socName}
          </div>
        </div>

        <div style={{ minWidth: 0, background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Board</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.boardName}>
            {info.boardName}
          </div>
        </div>

        <div style={{ minWidth: 0, background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Connection</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: info.connected ? 'var(--c-green)' : 'var(--c-red)' }}>
            {info.connectionType}
          </div>
        </div>

        <div style={{ minWidth: 0, background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Port</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--c-amber)' }}>
            {info.comPort}
          </div>
        </div>

        <div style={{ minWidth: 0, background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Debugger</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.detectionSource}>
            {info.detectionSource}
          </div>
        </div>

        <div style={{ minWidth: 0, background: 'var(--bg-primary)', padding: '0.4rem 0.6rem', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>Debugger ID</div>
          <div style={{ fontSize: '0.82rem', fontWeight: 500, fontFamily: 'monospace', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={info.uniqueId}>
            {info.uniqueId}
          </div>
        </div>
      </div>
    </div>
  );
}
