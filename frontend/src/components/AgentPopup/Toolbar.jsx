import React, { useRef, useState } from 'react';
import { Play, Square, Settings, RefreshCw, Cpu, Activity, Upload, X, ShieldCheck } from 'lucide-react';

export default function Toolbar({ onRun, onStop, isRunning, mode, setMode, connected, title = "UART Validation Engine", onFileUpload, uploadedFileName }) {
  const fileInputRef = useRef(null);
  const [showSettings, setShowSettings] = useState(false);

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      onFileUpload(e.target.files[0]);
    }
    e.target.value = null;
  };

  return (
    <>
      <div className="agent-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <div style={{ background: 'rgba(59, 130, 246, 0.1)', padding: '0.5rem', borderRadius: '8px' }}>
            <Cpu size={24} color="var(--accent-color)" />
          </div>
          <div>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 600, margin: 0 }}>{title}</h2>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>AI testing</span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.85rem', borderRadius: 'var(--radius-md)', background: 'rgba(34,197,94,0.1)', color: 'var(--c-green)', border: '1px solid rgba(34,197,94,0.3)', fontWeight: 600, fontSize: '0.825rem' }}>
            <span style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--c-green)', display: 'inline-block' }} />
            <span>Real board</span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'var(--bg-primary)', padding: '0.5rem 1rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)' }}>
            <Activity size={16} color={connected ? "var(--status-pass)" : "var(--status-fail)"} />
            <span style={{ fontSize: '0.875rem' }}>{connected ? "Active Telemetry" : "Connecting..."}</span>
          </div>

          {onFileUpload && (
            <div>
              <input 
                type="file" 
                ref={fileInputRef} 
                style={{ display: 'none' }} 
                accept=".pdf,.txt,.c,.h" 
                onChange={handleFileChange} 
              />
              <button 
                className="btn btn-secondary" 
                onClick={() => fileInputRef.current?.click()}
                title="Upload Specification Document"
              >
                <Upload size={16} /> {uploadedFileName ? uploadedFileName : "Add File"}
              </button>
            </div>
          )}

          <button 
            className="btn btn-primary" 
            onClick={isRunning ? onStop : onRun}
            disabled={!connected && !isRunning}
            style={{ 
              backgroundColor: isRunning ? 'var(--status-fail)' : 'var(--accent-color)',
              opacity: (!connected && !isRunning) ? 0.5 : 1,
              cursor: (!connected && !isRunning) ? 'not-allowed' : 'pointer'
            }}
          >
            {!connected && !isRunning ? <><RefreshCw size={16} className="spin" /> Connecting...</> :
             isRunning ? <><Square size={16} /> Stop Pipeline</> : <><Play size={16} /> Run Pipeline</>}
          </button>

          <button 
            className="btn btn-secondary" 
            onClick={() => setShowSettings(!showSettings)}
            title="Agent Hardware & Pipeline Settings"
          >
            <Settings size={16} />
          </button>
        </div>
      </div>

      {showSettings && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(14, 22, 38, 0.27)',
          zIndex: 9999,
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          padding: '1rem'
        }}>
          <div style={{
            background: 'var(--bg-secondary)',
            border: '1px solid var(--border-color)',
            borderRadius: '12px',
            padding: '1.5rem',
            maxWidth: '500px',
            width: '100%',
            boxShadow: '0 20px 25px -5px rgba(14, 22, 38, 0.225)'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Settings size={18} color="var(--accent-color)" /> {title} Settings
              </h3>
              <button className="btn btn-secondary" style={{ padding: '0.2rem 0.5rem' }} onClick={() => setShowSettings(false)}>
                <X size={16} />
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.85rem' }}>
              <div style={{ background: 'var(--bg-primary)', padding: '0.75rem', borderRadius: '8px', border: '1px solid var(--border-color)' }}>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>Operating Mode</div>
                <div style={{ fontWeight: 600, color: 'var(--c-green)', marginTop: '2px' }}>Real Hardware Connected Mode</div>
              </div>

              <div style={{ background: 'var(--bg-primary)', padding: '0.75rem', borderRadius: '8px', border: '1px solid var(--border-color)' }}>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>Telemetry Link &amp; State</div>
                <div style={{ fontWeight: 600, color: connected ? 'var(--c-green)' : 'var(--c-amber)', marginTop: '2px' }}>
                  {connected ? 'WebSocket & Serial Bridge Connected' : 'Awaiting Agent Connection'}
                </div>
              </div>

              <div style={{ background: 'var(--bg-primary)', padding: '0.75rem', borderRadius: '8px', border: '1px solid var(--border-color)' }}>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>Rule Engine Heuristics</div>
                <div style={{ fontWeight: 500, color: 'var(--text-primary)', marginTop: '2px' }}>
                  Active Silicon Telemetry Parsing (STATUS=PASS/FAIL Verification)
                </div>
              </div>
            </div>

            <div style={{ marginTop: '1.25rem', display: 'flex', justifyContent: 'flex-end' }}>
              <button className="btn btn-primary" onClick={() => setShowSettings(false)}>
                Done / Save
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
