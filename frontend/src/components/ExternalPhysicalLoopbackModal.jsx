import React, { useState, useEffect } from 'react';
import {
  X, Cable, Zap, CheckCircle2, AlertTriangle, RefreshCw,
  Play, Radio, Activity, Cpu, Sliders, ChevronRight, Info
} from 'lucide-react';
import LiveRegisterView from './LiveRegisterView';
import HardwareWaveformScope from './HardwareWaveformScope';
import { API_BASE } from '../services/api';

export default function ExternalPhysicalLoopbackModal({ isOpen, onClose }) {
  const [activeTab, setActiveTab] = useState('workbench'); // 'workbench', 'scope', 'svd', 'pinmux'
  const [pingLoading, setPingLoading] = useState(false);
  const [wireLoops, setWireLoops] = useState([
    {
      id: 'loop_uart',
      name: 'UART Cross Loopback',
      pins: 'PA2 (TX2) ⟷ PA3 (RX2)',
      alt_pins: 'PA9 (TX1) ⟷ PA10 (RX1)',
      connected: false,
      status: 'NOT_CHECKED',
      guidance: 'Connect jumper wire between Pin PA2 (TX) and Pin PA3 (RX).',
      measured_continuity: 'Not tested'
    },
    {
      id: 'loop_spi',
      name: 'SPI Master-Slave Loopback',
      pins: 'PA7 (MOSI) ⟷ PA6 (MISO)',
      alt_pins: 'PA5 (SCK Clock)',
      connected: false,
      status: 'NOT_CHECKED',
      guidance: 'Connect jumper wire between Pin PA7 (MOSI) and Pin PA6 (MISO).',
      measured_continuity: 'Not tested'
    },
    {
      id: 'loop_dac_adc',
      name: 'DAC to ADC Analog Loop',
      pins: 'PA4 (DAC_OUT1) ⟷ PA0 (ADC_IN0)',
      alt_pins: 'PA5 (DAC2) ⟷ PA1 (ADC1)',
      connected: false,
      status: 'NOT_CHECKED',
      guidance: 'Connect jumper wire between Pin PA4 (DAC Out) and Pin PA0 (ADC In).',
      measured_continuity: 'Not tested'
    },
    {
      id: 'loop_gpio',
      name: 'GPIO Digital Pulse Loop',
      pins: 'PB0 (OUT) ⟷ PB1 (IN)',
      alt_pins: 'PC13 (LED) ⟷ PA0 (Button)',
      connected: false,
      status: 'NOT_CHECKED',
      guidance: 'Connect jumper wire between Pin PB0 and Pin PB1.',
      measured_continuity: 'Not tested'
    },
    {
      id: 'loop_i2c',
      name: 'I2C Bus Pull-Up Termination',
      pins: 'PB6 (SCL) & PB7 (SDA) to 3.3V',
      alt_pins: 'PB10 (SCL2) & PB11 (SDA2)',
      connected: true,
      status: 'CONNECTED',
      guidance: 'Connect 4.7kΩ pull-up resistors from PB6 and PB7 to 3.3V power rail.',
      measured_continuity: '3.3V Rail Latched'
    }
  ]);

  const [testResults, setTestResults] = useState({});
  const [runningLoop, setRunningLoop] = useState(null);
  const [pinmuxStatus, setPinmuxStatus] = useState('');
  const [selectedPinmux, setSelectedPinmux] = useState('USART1:NOREMAP');

  const pingAllWires = async () => {
    setPingLoading(true);
    try {
      const res = await fetch(`${API_BASE}:8000/api/wire/ping`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target: 'ALL' })
      });
      const data = await res.json();
      if (data.status === 'success' && data.loops) {
        setWireLoops(data.loops);
      }
    } catch (err) {
      console.error('Wire ping error:', err);
    } finally {
      setPingLoading(false);
    }
  };

  const runLoopbackTest = async (loopId) => {
    setRunningLoop(loopId);
    const typeMap = {
      loop_uart: 'uart',
      loop_spi: 'spi',
      loop_dac_adc: 'dac_adc',
      loop_gpio: 'gpio',
      loop_i2c: 'i2c'
    };
    try {
      const res = await fetch(`${API_BASE}:8000/api/wire/run_loopback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ loop_type: typeMap[loopId] || 'spi' })
      });
      const data = await res.json();
      setTestResults((prev) => ({
        ...prev,
        [loopId]: {
          passed: data.passed,
          voltage: data.measured_voltage,
          latency: data.measured_latency_ms,
          raw: data.raw_response
        }
      }));
    } catch (err) {
      console.error('Loopback test error:', err);
    } finally {
      setRunningLoop(null);
    }
  };

  const handlePinmuxSwitch = async () => {
    setPinmuxStatus('Applying AFIO remap on target MCU...');
    try {
      const parts = selectedPinmux.split(':');
      const res = await fetch(`${API_BASE}:8000/api/pinmux/switch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          peripheral: parts[0],
          instance: 1,
          remap: parts[1] || 'NOREMAP'
        })
      });
      const data = await res.json();
      if (data.status === 'success') {
        setPinmuxStatus(`Switched to ${selectedPinmux}: ${data.raw_response}`);
      } else {
        setPinmuxStatus(`Failed: ${data.raw_response}`);
      }
    } catch (err) {
      setPinmuxStatus(`Error: ${err.message}`);
    }
  };

  useEffect(() => {
    if (isOpen) {
      pingAllWires();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      width: '100vw',
      height: '100vh',
      background: 'rgba(3, 7, 18, 0.85)',
      backdropFilter: 'blur(8px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 9999,
      padding: '1.5rem',
      boxSizing: 'border-box'
    }}>
      <div style={{
        background: 'var(--surface-sunk)',
        border: '1px solid var(--c-sky)',
        borderRadius: '16px',
        width: '100%',
        maxWidth: '1150px',
        maxHeight: '92vh',
        display: 'flex',
        flexDirection: 'column',
        boxShadow: '0 25px 60px -15px rgba(2, 132, 199, 0.4), 0 0 30px rgba(56, 189, 248, 0.2)',
        overflow: 'hidden',
        color: 'var(--ink)'
      }}>
        {/* Title Bar */}
        <div style={{
          padding: '1.25rem 1.5rem',
          borderBottom: '1px solid var(--surface-2)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: 'linear-gradient(90deg, var(--surface-2) 0%, var(--surface-sunk) 100%)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            <div style={{
              background: 'linear-gradient(135deg, var(--c-sky), var(--c-sky))',
              padding: '10px',
              borderRadius: '10px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              boxShadow: '0 0 15px rgba(56, 189, 248, 0.5)'
            }}>
              <Cable size={24} color="#fff" />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                <h2 style={{ margin: 0, fontSize: '1.3rem', fontWeight: 700, letterSpacing: '-0.02em' }}>
                  Wire Check
                </h2>
                <span style={{
                  background: 'var(--c-green-deep)',
                  color: '#fff',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  padding: '2px 8px',
                  borderRadius: '12px'
                }}>
                  REAL BOARD
                </span>
              </div>
              <span style={{ fontSize: '0.85rem', color: 'var(--ink-3)' }}>
                Check that your jumper wires are connected
              </span>
            </div>
          </div>

          <button
            onClick={onClose}
            style={{
              background: 'var(--surface-2)',
              border: '1px solid var(--line-strong)',
              borderRadius: '8px',
              padding: '8px',
              cursor: 'pointer',
              color: 'var(--ink-3)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all 0.15s ease'
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#fff'; e.currentTarget.style.background = 'var(--c-red-deep)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--ink-3)'; e.currentTarget.style.background = 'var(--surface-2)'; }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Tab Navigation */}
        <div style={{ display: 'flex', borderBottom: '1px solid var(--surface-2)', background: 'var(--surface-sunk)', padding: '0 1.5rem' }}>
          <button
            onClick={() => setActiveTab('workbench')}
            style={{
              padding: '0.85rem 1.25rem',
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'workbench' ? '3px solid var(--c-sky)' : '3px solid transparent',
              color: activeTab === 'workbench' ? 'var(--c-sky)' : 'var(--ink-3)',
              fontWeight: 600,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              cursor: 'pointer'
            }}
          >
            <Cable size={16} />
            <span>Wires</span>
          </button>

          <button
            onClick={() => setActiveTab('scope')}
            style={{
              padding: '0.85rem 1.25rem',
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'scope' ? '3px solid var(--c-sky)' : '3px solid transparent',
              color: activeTab === 'scope' ? 'var(--c-sky)' : 'var(--ink-3)',
              fontWeight: 600,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              cursor: 'pointer'
            }}
          >
            <Activity size={16} />
            <span>Signals</span>
          </button>

          <button
            onClick={() => setActiveTab('svd')}
            style={{
              padding: '0.85rem 1.25rem',
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'svd' ? '3px solid var(--c-sky)' : '3px solid transparent',
              color: activeTab === 'svd' ? 'var(--c-sky)' : 'var(--ink-3)',
              fontWeight: 600,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              cursor: 'pointer'
            }}
          >
            <Cpu size={16} />
            <span>Registers</span>
          </button>

          <button
            onClick={() => setActiveTab('pinmux')}
            style={{
              padding: '0.85rem 1.25rem',
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'pinmux' ? '3px solid var(--c-sky)' : '3px solid transparent',
              color: activeTab === 'pinmux' ? 'var(--c-sky)' : 'var(--ink-3)',
              fontWeight: 600,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              cursor: 'pointer'
            }}
          >
            <Sliders size={16} />
            <span>Pin Map</span>
          </button>
        </div>

        {/* Modal Body */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '1.5rem', background: 'var(--surface-sunk)' }}>
          {activeTab === 'workbench' && (
            <div>
              {/* Pre-flight Ping Action Bar */}
              <div style={{
                background: 'linear-gradient(90deg, var(--surface-2) 0%, var(--surface-sunk) 100%)',
                padding: '1rem 1.25rem',
                borderRadius: '10px',
                border: '1px solid var(--line-strong)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: '1rem',
                marginBottom: '1.5rem'
              }}>
                <div>
                  <h4 style={{ margin: 0, fontSize: '1rem', fontWeight: 600, color: 'var(--ink)' }}>
                    Wire Test
                  </h4>
                  <span style={{ fontSize: '0.8rem', color: 'var(--ink-3)' }}>
                    Sends a signal on each wire to check it is connected
                  </span>
                </div>

                <button
                  onClick={pingAllWires}
                  disabled={pingLoading}
                  style={{
                    background: 'linear-gradient(135deg, var(--c-sky), var(--c-blue-deep))',
                    color: '#fff',
                    border: 'none',
                    borderRadius: '8px',
                    padding: '0.6rem 1.25rem',
                    fontWeight: 600,
                    fontSize: '0.875rem',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.5rem',
                    cursor: 'pointer',
                    boxShadow: '0 4px 15px rgba(37, 99, 235, 0.4)'
                  }}
                >
                  <Zap size={16} className={pingLoading ? 'animate-spin' : ''} />
                  <span>{pingLoading ? 'Pinging Hardware...' : 'Test All Wires'}</span>
                </button>
              </div>

              {/* Jumper Wiring Guide Matrix */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1rem' }}>
                {wireLoops.map((loop) => {
                  const res = testResults[loop.id];
                  const isConn = loop.connected || loop.status === 'CONNECTED';
                  return (
                    <div
                      key={loop.id}
                      style={{
                        background: 'var(--surface-sunk)',
                        border: isConn ? '1px solid var(--c-green-deep)' : '1px solid var(--line-strong)',
                        borderRadius: '10px',
                        padding: '1.25rem',
                        display: 'flex',
                        flexDirection: 'column',
                        justifyContent: 'space-between',
                        boxShadow: isConn ? '0 0 15px rgba(5, 150, 105, 0.15)' : 'none'
                      }}
                    >
                      <div>
                        {/* Loop Header */}
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                          <div>
                            <h4 style={{ margin: 0, fontSize: '1rem', fontWeight: 600, color: 'var(--ink)' }}>
                              {loop.name}
                            </h4>
                            <div style={{ fontSize: '0.85rem', color: 'var(--c-sky)', fontFamily: 'monospace', marginTop: '2px' }}>
                              {loop.pins}
                            </div>
                          </div>
                          <span style={{
                            padding: '3px 8px',
                            borderRadius: '6px',
                            fontSize: '0.7rem',
                            fontWeight: 700,
                            background: isConn ? 'rgba(5, 150, 105, 0.2)' : 'rgba(239, 68, 68, 0.2)',
                            color: isConn ? 'var(--c-green)' : 'var(--c-red)',
                            border: isConn ? '1px solid var(--c-green-deep)' : '1px solid var(--c-red)'
                          }}>
                            {isConn ? 'WIRED' : 'NOT CONNECTED'}
                          </span>
                        </div>

                        {/* Physical Guidance */}
                        <p style={{ margin: '0 0 1rem 0', fontSize: '0.8rem', color: 'var(--ink-3)', lineHeight: '1.4' }}>
                          {loop.guidance}
                        </p>

                        {/* Electrical Details */}
                        <div style={{ background: 'var(--surface-2)', padding: '8px 10px', borderRadius: '6px', fontSize: '0.75rem', marginBottom: '1rem' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--ink-3)' }}>
                            <span>Measured State:</span>
                            <strong style={{ color: isConn ? 'var(--c-green)' : 'var(--c-red)' }}>{loop.measured_continuity}</strong>
                          </div>
                        </div>

                        {/* Live Run Result if any */}
                        {res && (
                          <div style={{
                            background: res.passed ? 'rgba(5, 150, 105, 0.15)' : 'rgba(239, 68, 68, 0.15)',
                            border: res.passed ? '1px solid var(--c-green-deep)' : '1px solid var(--c-red)',
                            borderRadius: '6px',
                            padding: '8px 10px',
                            fontSize: '0.75rem',
                            marginBottom: '1rem'
                          }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', color: res.passed ? 'var(--c-green)' : 'var(--c-red)', fontWeight: 600 }}>
                              <span>Loopback Test: {res.passed ? 'PASSED' : 'FAILED'}</span>
                              <span>{res.voltage}</span>
                            </div>
                            <div style={{ color: 'var(--ink-3)', fontSize: '0.7rem', marginTop: '2px', fontFamily: 'monospace' }}>
                              Latency: {res.latency}ms | Response: {res.raw}
                            </div>
                          </div>
                        )}
                      </div>

                      {/* Action Button */}
                      <button
                        onClick={() => runLoopbackTest(loop.id)}
                        disabled={runningLoop === loop.id}
                        style={{
                          background: 'var(--surface-2)',
                          color: 'var(--ink)',
                          border: '1px solid var(--ink-3)',
                          borderRadius: '6px',
                          padding: '0.5rem',
                          fontSize: '0.8rem',
                          fontWeight: 600,
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          gap: '0.4rem',
                          cursor: 'pointer',
                          transition: 'all 0.15s ease'
                        }}
                        onMouseEnter={(e) => { e.currentTarget.style.background = 'var(--c-sky)'; e.currentTarget.style.borderColor = 'var(--c-sky)'; }}
                        onMouseLeave={(e) => { e.currentTarget.style.background = 'var(--surface-2)'; e.currentTarget.style.borderColor = 'var(--ink-3)'; }}
                      >
                        <Play size={14} className={runningLoop === loop.id ? 'animate-spin' : ''} />
                        <span>{runningLoop === loop.id ? 'Testing...' : 'Test Wire'}</span>
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {activeTab === 'scope' && (
            <div>
              <HardwareWaveformScope />
            </div>
          )}

          {activeTab === 'svd' && (
            <div>
              <LiveRegisterView />
            </div>
          )}

          {activeTab === 'pinmux' && (
            <div style={{
              background: 'var(--surface-sunk)',
              border: '1px solid var(--line-strong)',
              borderRadius: '12px',
              padding: '1.5rem',
              color: 'var(--ink)'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
                <Sliders size={20} color="var(--c-sky)" />
                <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600 }}>
                  Dynamic Multi-Instance & Pinmux Switching Workbench (Area 2)
                </h3>
              </div>
              <p style={{ fontSize: '0.875rem', color: 'var(--ink-3)', marginBottom: '1.5rem' }}>
                Select a target peripheral instance and AFIO pin remapping scheme. When switched, the platform executes an on-chip clock gate transition and writes to AFIO_MAPR register without resetting target firmware.
              </p>

              <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center', marginBottom: '1.5rem' }}>
                <select
                  value={selectedPinmux}
                  onChange={(e) => setSelectedPinmux(e.target.value)}
                  style={{
                    background: 'var(--surface-2)',
                    color: 'var(--ink)',
                    border: '1px solid var(--ink-3)',
                    borderRadius: '8px',
                    padding: '0.6rem 1rem',
                    fontSize: '0.9rem',
                    cursor: 'pointer',
                    minWidth: '280px'
                  }}
                >
                  <option value="USART1:NOREMAP">USART1 Default: PA9 (TX) / PA10 (RX)</option>
                  <option value="USART1:REMAP">USART1 Remapped: PB6 (TX) / PB7 (RX)</option>
                  <option value="USART2:NOREMAP">USART2 Default: PA2 (TX) / PA3 (RX)</option>
                  <option value="USART2:REMAP">USART2 Remapped: PD5 (TX) / PD6 (RX)</option>
                  <option value="USART3:NOREMAP">USART3 Default: PB10 (TX) / PB11 (RX)</option>
                  <option value="USART3:REMAP">USART3 Remapped: PC10 (TX) / PC11 (RX)</option>
                  <option value="SPI1:NOREMAP">SPI1 Default: PA4(NSS)/PA5(SCK)/PA6(MISO)/PA7(MOSI)</option>
                  <option value="SPI1:REMAP">SPI1 Remapped: PA15(NSS)/PB3(SCK)/PB4(MISO)/PB5(MOSI)</option>
                  <option value="SPI2:NOREMAP">SPI2 Dedicated: PB12(NSS)/PB13(SCK)/PB14(MISO)/PB15(MOSI)</option>
                  <option value="I2C1:NOREMAP">I2C1 Default: PB6 (SCL) / PB7 (SDA)</option>
                  <option value="I2C1:REMAP">I2C1 Remapped: PB8 (SCL) / PB9 (SDA)</option>
                  <option value="I2C2:NOREMAP">I2C2 Dedicated: PB10 (SCL) / PB11 (SDA)</option>
                  <option value="TIM1:REMAP">TIM1 Remap: Partial PB12..PB15</option>
                  <option value="TIM2:REMAP">TIM2 Remap: Partial PA15/PB3/PA2/PA3</option>
                  <option value="TIM3:REMAP">TIM3 Remap: Partial PB4/PB5/PB0/PB1</option>
                  <option value="TIM4:REMAP">TIM4 Remap: PD12..PD15</option>
                </select>

                <button
                  onClick={handlePinmuxSwitch}
                  style={{
                    background: 'var(--c-sky)',
                    color: '#fff',
                    border: 'none',
                    borderRadius: '8px',
                    padding: '0.6rem 1.25rem',
                    fontWeight: 600,
                    fontSize: '0.875rem',
                    cursor: 'pointer',
                    boxShadow: '0 4px 12px rgba(2, 132, 199, 0.3)'
                  }}
                >
                  Apply Dynamic Pinmux
                </button>
              </div>

              {pinmuxStatus && (
                <div style={{
                  background: 'var(--surface-2)',
                  border: '1px solid var(--line-strong)',
                  borderRadius: '8px',
                  padding: '1rem',
                  fontSize: '0.875rem',
                  fontFamily: 'monospace',
                  color: 'var(--c-sky)'
                }}>
                  {pinmuxStatus}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

