import React, { useState, useEffect } from 'react';
import { Cpu, RefreshCw, Layers, CheckCircle2, AlertTriangle, Eye, Activity, Search } from 'lucide-react';
import { API_BASE } from '../services/api';

const PERIPHERALS = [
  'RCC', 'GPIOA', 'GPIOB', 'GPIOC',
  'USART1', 'USART2', 'USART3',
  'SPI1', 'SPI2', 'I2C1', 'I2C2',
  'TIM1', 'TIM2', 'TIM3', 'TIM4',
  'ADC1', 'DAC1', 'CAN1', 'AFIO'
];

export default function LiveRegisterView() {
  const [selectedPeriph, setSelectedPeriph] = useState('RCC');
  const [registers, setRegisters] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [coreRegs, setCoreRegs] = useState({});
  const [scbRegs, setScbRegs] = useState({});
  const [loading, setLoading] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [expandedReg, setExpandedReg] = useState(null);
  const [targetConnected, setTargetConnected] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  const fetchRegisters = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await fetch(`${API_BASE}:8000/api/swd/registers?peripheral=${selectedPeriph}`, {
        signal: AbortSignal.timeout(8000)
      });
      const rawText = await res.text();
      let data = null;
      try {
        data = JSON.parse(rawText);
      } catch {
        throw new Error(rawText || `HTTP ${res.status}`);
      }
      if (!res.ok) {
        setTargetConnected(false);
        setErrorMsg(data?.message || data?.detail || `HTTP ${res.status}`);
        return;
      }
      if (data.status === 'success') {
        setRegisters(data.registers || []);
        setCoreRegs(data.core_registers || {});
        setScbRegs(data.scb_registers || {});
        setTargetConnected(data.target_connected);
        setLastUpdated(new Date().toLocaleTimeString());
      } else {
        setTargetConnected(false);
        setErrorMsg(data.message || 'Debug probe disconnected');
      }
    } catch (err) {
      setErrorMsg(err.message || 'Failed to fetch registers');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRegisters();
  }, [selectedPeriph]);

  useEffect(() => {
    let interval = null;
    if (autoRefresh) {
      interval = setInterval(fetchRegisters, 2000);
    }
    return () => clearInterval(interval);
  }, [autoRefresh, selectedPeriph]);

  return (
    <div style={{
      background: 'rgba(255, 255, 255, 0.95)',
      border: '1px solid var(--line-strong)',
      borderRadius: '12px',
      padding: '1.25rem',
      color: 'var(--ink)',
      fontFamily: 'Inter, system-ui, sans-serif'
    }}>
      {/* Header & Controls */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            background: 'linear-gradient(135deg, var(--c-sky), var(--c-sky))',
            padding: '8px',
            borderRadius: '8px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}>
            <Cpu size={20} color="#fff" />
          </div>
          <div>
            <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              Chip Registers
              <span style={{
                fontSize: '0.75rem',
                padding: '2px 8px',
                borderRadius: '10px',
                background: targetConnected ? 'var(--c-green-deep)' : 'var(--c-red-deep)',
                color: '#fff'
              }}>
                {targetConnected ? 'SWD LIVE' : 'DISCONNECTED'}
              </span>
            </h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--ink-3)' }}>
              See your chip's register values live
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <select
            value={selectedPeriph}
            onChange={(e) => setSelectedPeriph(e.target.value)}
            style={{
              background: 'var(--surface-2)',
              color: 'var(--ink)',
              border: '1px solid var(--ink-3)',
              borderRadius: '6px',
              padding: '0.4rem 0.8rem',
              fontSize: '0.875rem',
              cursor: 'pointer'
            }}
          >
            {PERIPHERALS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>

          <div style={{ position: 'relative' }}>
            <Search size={14} style={{ position: 'absolute', left: '8px', top: '50%', transform: 'translateY(-50%)', color: 'var(--ink-3)' }} />
            <input
              type="text"
              placeholder="Filter registers..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{
                background: 'var(--surface-2)',
                color: 'var(--ink)',
                border: '1px solid var(--ink-3)',
                borderRadius: '6px',
                padding: '0.4rem 0.6rem 0.4rem 1.8rem',
                fontSize: '0.85rem',
                width: '140px'
              }}
            />
          </div>

          <button
            onClick={fetchRegisters}
            disabled={loading}
            style={{
              background: 'var(--c-sky)',
              color: '#fff',
              border: 'none',
              borderRadius: '6px',
              padding: '0.4rem 0.8rem',
              fontSize: '0.875rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              cursor: 'pointer'
            }}
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            <span>Read</span>
          </button>

          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem', color: 'var(--ink-2)', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              style={{ cursor: 'pointer' }}
            />
            Auto (2s)
          </label>
        </div>
      </div>

      {errorMsg && (
        <div style={{
          background: 'rgba(239, 68, 68, 0.15)',
          border: '1px solid var(--c-red)',
          borderRadius: '8px',
          padding: '0.75rem',
          color: 'var(--c-red)',
          marginBottom: '1rem',
          fontSize: '0.875rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.5rem'
        }}>
          <AlertTriangle size={16} />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Registers Table / Grid */}
      {(() => {
        const filteredRegisters = registers.filter((r) =>
          !searchTerm ||
          r.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
          (r.address && r.address.toLowerCase().includes(searchTerm.toLowerCase()))
        );

        return (
          <div style={{ overflowX: 'auto', border: '1px solid var(--line-strong)', borderRadius: '8px' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
              <thead>
                <tr style={{ background: 'var(--surface-2)', borderBottom: '1px solid var(--line-strong)', color: 'var(--ink-3)' }}>
                  <th style={{ padding: '0.75rem 1rem' }}>Register</th>
                  <th style={{ padding: '0.75rem 1rem' }}>Address</th>
                  <th style={{ padding: '0.75rem 1rem' }}>Hex Value</th>
                  <th style={{ padding: '0.75rem 1rem' }}>Bits</th>
                  <th style={{ padding: '0.75rem 1rem', textAlign: 'center' }}>Fields</th>
                </tr>
              </thead>
              <tbody>
                {filteredRegisters.length === 0 ? (
                  <tr>
                    <td colSpan={5} style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--ink-3)' }}>
                      {loading ? 'Reading peripheral registers over SWD...' : `No registers found matching "${searchTerm || selectedPeriph}"`}
                    </td>
                  </tr>
                ) : (
                  filteredRegisters.map((r) => {
                    const isExpanded = expandedReg === r.name;
                    return (
                      <React.Fragment key={r.name}>
                        <tr style={{
                          borderBottom: '1px solid var(--surface-2)',
                          background: isExpanded ? 'rgba(255, 255, 255, 0.7)' : 'transparent',
                          transition: 'background 0.15s ease'
                        }}>
                          <td style={{ padding: '0.65rem 1rem', fontWeight: 600, color: 'var(--c-sky)' }}>
                            {r.name}
                          </td>
                          <td style={{ padding: '0.65rem 1rem', fontFamily: 'monospace', color: 'var(--ink-3)' }}>
                            {r.address}
                          </td>
                          <td style={{ padding: '0.65rem 1rem', fontFamily: 'monospace', color: 'var(--c-green)', fontWeight: 600 }}>
                            {r.value}
                          </td>
                          <td style={{ padding: '0.65rem 1rem', fontFamily: 'monospace', color: 'var(--ink-2)', letterSpacing: '1px', fontSize: '0.75rem' }}>
                            {r.binary ? `${r.binary.slice(0, 8)} ${r.binary.slice(8, 16)} ${r.binary.slice(16, 24)} ${r.binary.slice(24, 32)}` : 'N/A'}
                          </td>
                          <td style={{ padding: '0.65rem 1rem', textAlign: 'center' }}>
                            <button
                              onClick={() => setExpandedReg(isExpanded ? null : r.name)}
                              style={{
                                background: isExpanded ? 'var(--line-strong)' : 'rgba(56, 189, 248, 0.1)',
                                color: 'var(--c-sky)',
                                border: '1px solid rgba(56, 189, 248, 0.3)',
                                borderRadius: '4px',
                                padding: '3px 8px',
                                fontSize: '0.75rem',
                                cursor: 'pointer'
                              }}
                            >
                              {isExpanded ? 'Hide' : 'Inspect'}
                            </button>
                          </td>
                        </tr>
                        {isExpanded && (
                          <tr style={{ background: 'var(--surface-sunk)', borderBottom: '1px solid var(--line-strong)' }}>
                            <td colSpan={5} style={{ padding: '0.75rem 1.5rem' }}>
                              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: '0.5rem' }}>
                                {r.field_details && r.field_details.length > 0 ? (
                                  r.field_details.map((f) => (
                                    <div key={f.name} style={{
                                      background: f.value > 0 ? 'rgba(34, 197, 94, 0.08)' : 'var(--surface-2)',
                                      padding: '8px 10px',
                                      borderRadius: '6px',
                                      border: f.value > 0 ? '1px solid rgba(34, 197, 94, 0.3)' : '1px solid var(--line-strong)'
                                    }}>
                                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem' }}>
                                        <span style={{ fontWeight: 600, color: f.value > 0 ? 'var(--c-green)' : 'var(--c-sky)' }}>{f.name}</span>
                                        <span style={{ color: 'var(--ink-3)' }}>[{f.bit_offset + f.bit_width - 1}:{f.bit_offset}]</span>
                                      </div>
                                      <div style={{ fontSize: '0.85rem', fontFamily: 'monospace', color: f.value > 0 ? 'var(--c-green)' : 'var(--ink-3)', marginTop: '2px', fontWeight: 600 }}>
                                        {f.hex} ({f.value})
                                      </div>
                                      {f.description && (
                                        <div style={{ fontSize: '0.7rem', color: 'var(--ink-3)', marginTop: '4px', lineHeight: 1.3 }}>
                                          {f.description}
                                        </div>
                                      )}
                                      {f.enum_name && (
                                        <div style={{ fontSize: '0.7rem', color: 'var(--c-amber)', marginTop: '2px' }}>{f.enum_name}</div>
                                      )}
                                    </div>
                                  ))
                                ) : (
                                  <div style={{ color: 'var(--ink-3)', fontSize: '0.8rem' }}>
                                    Value: <strong style={{ color: 'var(--c-green)' }}>{r.value}</strong> | Binary: <code style={{ color: 'var(--ink-2)' }}>{r.binary}</code>
                                  </div>
                                )}
                              </div>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        );
      })()}

      {lastUpdated && (
        <div style={{ marginTop: '0.75rem', fontSize: '0.75rem', color: 'var(--ink-3)', textAlign: 'right' }}>
          Last refreshed from hardware: {lastUpdated}
        </div>
      )}
    </div>
  );
}

