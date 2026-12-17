import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Activity, Play, Pause, RefreshCw, Radio, Zap } from 'lucide-react';
import { API_BASE } from '../services/api';

export default function HardwareWaveformScope() {
  const canvasRef = useRef(null);
  const inFlightRef = useRef(false);
  const [isRunning, setIsRunning] = useState(true);
  const [activeChannel, setActiveChannel] = useState('both'); // 'adc', 'pwm', 'both'
  const [loading, setLoading] = useState(false);
  const [targetConnected, setTargetConnected] = useState(true);
  
  const [metrics, setMetrics] = useState({
    trigger_status: 'AUTO',
    trigger_badge: 'AUTO (DC / FLAT)',
    trigger_color: '#d97706',
    adc_vpp: '0.00 V',
    adc_vavg: '0.00 V',
    adc_vmin: '0.00 V',
    adc_vmax: '0.00 V',
    pwm_freq: '0.0 Hz (Off)',
    pwm_duty: '0.0%',
    signal_health: 'Initializing Hardware Scope...',
    tim1_running: false
  });

  const [waveData, setWaveData] = useState({
    adc: [],
    pwm: []
  });

  // Fetch real physical hardware sampling burst from backend (non-overlapping)
  const fetchWaveformData = useCallback(async () => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    try {
      const res = await fetch(`${API_BASE}:8000/api/diagnostics/waveform?samples=64`, {
        signal: AbortSignal.timeout(6000)
      });
      if (!res.ok) {
        setTargetConnected(false);
        return;
      }
      const data = await res.json();
      if (data.status === 'success') {
        setTargetConnected(data.target_connected);
        if (data.metrics) {
          setMetrics(data.metrics);
        }
        setWaveData({
          adc: data.adc_channel_0?.data || [],
          pwm: data.pwm_channel_1?.data || []
        });
      } else if (data.status === 'busy') {
        // Keep current connection badge when SWD probe is busy with test suite or register read
        setTargetConnected(true);
      } else {
        setTargetConnected(false);
      }
    } catch (err) {
      setTargetConnected(false);
    } finally {
      inFlightRef.current = false;
    }
  }, []);

  // Polling loop when scope is in Run mode
  useEffect(() => {
    fetchWaveformData();
    if (!isRunning) return;

    const interval = setInterval(() => {
      if (typeof document === 'undefined' || !document.hidden) {
        fetchWaveformData();
      }
    }, 3000);

    return () => clearInterval(interval);
  }, [isRunning, fetchWaveformData]);

  // Render actual hardware waveforms on canvas
  const drawScope = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;

    // 1. Scope Background
    ctx.fillStyle = '#0b1120';
    ctx.fillRect(0, 0, width, height);

    // 2. Oscilloscope Grid
    ctx.strokeStyle = '#1e293b';
    ctx.lineWidth = 1;

    const numDivsX = 10;
    const numDivsY = 8;
    const stepX = width / numDivsX;
    const stepY = height / numDivsY;

    ctx.beginPath();
    for (let x = 0; x <= width; x += stepX) {
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
    }
    for (let y = 0; y <= height; y += stepY) {
      ctx.moveTo(0, y);
      ctx.lineTo(width, y);
    }
    ctx.stroke();

    // Center Crosshairs
    ctx.strokeStyle = '#334155';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(0, height / 2);
    ctx.lineTo(width, height / 2);
    ctx.moveTo(width / 2, 0);
    ctx.lineTo(width / 2, height);
    ctx.stroke();

    const adcSamples = waveData.adc;
    const pwmSamples = waveData.pwm;

    // 3. Render CH1: Real ADC Analog Trace (Cyan)
    if ((activeChannel === 'adc' || activeChannel === 'both') && adcSamples.length > 0) {
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 2.5;
      ctx.shadowColor = 'rgba(56, 189, 248, 0.4)';
      ctx.shadowBlur = 6;
      ctx.beginPath();

      const count = adcSamples.length;
      for (let i = 0; i < count; i++) {
        const x = (i / (count - 1)) * (width - 20) + 10;
        // Map 0V .. 3.3V to canvas height with padding
        const v = Math.max(0.0, Math.min(3.3, adcSamples[i].voltage));
        const normalized = v / 3.3; // 0..1
        const y = height * 0.85 - normalized * (height * 0.70);

        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.shadowBlur = 0; // reset
    }

    // 4. Render CH2: Real PWM Square Logic Trace (Yellow)
    if ((activeChannel === 'pwm' || activeChannel === 'both') && pwmSamples.length > 0) {
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 2.0;
      ctx.shadowColor = 'rgba(250, 204, 21, 0.4)';
      ctx.shadowBlur = 4;
      ctx.beginPath();

      const count = pwmSamples.length;
      const basePWM = height * 0.92;
      const highPWM = height * 0.65;

      for (let i = 0; i < count; i++) {
        const x = (i / (count - 1)) * (width - 20) + 10;
        const y = pwmSamples[i].level ? highPWM : basePWM;

        if (i === 0) {
          ctx.moveTo(x, y);
        } else {
          const prevLevel = pwmSamples[i - 1].level;
          const prevY = prevLevel ? highPWM : basePWM;
          if (prevY !== y) {
            ctx.lineTo(x, prevY);
            ctx.lineTo(x, y);
          } else {
            ctx.lineTo(x, y);
          }
        }
      }
      ctx.stroke();
      ctx.shadowBlur = 0;
    }
  }, [waveData, activeChannel]);

  useEffect(() => {
    drawScope();
  }, [drawScope]);

  const handleSingleCapture = async () => {
    setLoading(true);
    await fetchWaveformData();
    setLoading(false);
  };

  const currentBadgeText = !targetConnected
    ? 'DISCONNECTED'
    : !isRunning
    ? 'HOLD'
    : metrics.trigger_badge;

  const currentBadgeColor = !targetConnected
    ? '#dc2626'
    : !isRunning
    ? '#0284c7'
    : metrics.trigger_color;

  return (
    <div style={{
      background: 'rgba(15, 23, 42, 0.95)',
      border: '1px solid #334155',
      borderRadius: '12px',
      padding: '1.25rem',
      color: '#f8fafc',
      fontFamily: 'Inter, system-ui, sans-serif'
    }}>
      {/* Scope Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            background: 'linear-gradient(135deg, #059669, #10b981)',
            padding: '8px',
            borderRadius: '8px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}>
            <Activity size={20} color="#fff" />
          </div>
          <div>
            <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              Real-Time Hardware Waveform & Logic Scope
              <span style={{
                fontSize: '0.75rem',
                padding: '2px 8px',
                borderRadius: '10px',
                background: currentBadgeColor,
                color: '#fff',
                fontWeight: 600,
                letterSpacing: '0.5px'
              }}>
                {currentBadgeText}
              </span>
            </h3>
            <span style={{ fontSize: '0.8rem', color: '#94a3b8' }}>
              Live Silicon Burst: CH1: ADC Analog In (PA0) | CH2: PWM Logic Out (PA8)
            </span>
          </div>
        </div>

        {/* Controls */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', background: '#1e293b', borderRadius: '6px', padding: '2px', border: '1px solid #334155' }}>
            <button
              onClick={() => setActiveChannel('both')}
              style={{
                background: activeChannel === 'both' ? '#0284c7' : 'transparent',
                color: '#fff',
                border: 'none',
                borderRadius: '4px',
                padding: '4px 10px',
                fontSize: '0.75rem',
                cursor: 'pointer'
              }}
            >
              CH1 + CH2
            </button>
            <button
              onClick={() => setActiveChannel('adc')}
              style={{
                background: activeChannel === 'adc' ? '#0284c7' : 'transparent',
                color: '#38bdf8',
                border: 'none',
                borderRadius: '4px',
                padding: '4px 10px',
                fontSize: '0.75rem',
                cursor: 'pointer'
              }}
            >
              ADC (CH1)
            </button>
            <button
              onClick={() => setActiveChannel('pwm')}
              style={{
                background: activeChannel === 'pwm' ? '#0284c7' : 'transparent',
                color: '#facc15',
                border: 'none',
                borderRadius: '4px',
                padding: '4px 10px',
                fontSize: '0.75rem',
                cursor: 'pointer'
              }}
            >
              PWM (CH2)
            </button>
          </div>

          <button
            onClick={handleSingleCapture}
            disabled={loading}
            style={{
              background: '#334155',
              color: '#f8fafc',
              border: '1px solid #475569',
              borderRadius: '6px',
              padding: '0.4rem 0.75rem',
              fontSize: '0.8rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              cursor: 'pointer'
            }}
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            <span>Single</span>
          </button>

          <button
            onClick={() => setIsRunning(!isRunning)}
            style={{
              background: isRunning ? '#dc2626' : '#059669',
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
            {isRunning ? <Pause size={14} /> : <Play size={14} />}
            <span>{isRunning ? 'Hold' : 'Run'}</span>
          </button>
        </div>
      </div>

      {/* Screen Canvas */}
      <div style={{ position: 'relative', width: '100%', borderRadius: '8px', overflow: 'hidden', border: '2px solid #334155' }}>
        <canvas
          ref={canvasRef}
          width={800}
          height={320}
          style={{ width: '100%', height: '320px', display: 'block' }}
        />

        {/* Live Channel Badges inside the Scope Screen */}
        <div style={{ position: 'absolute', top: '10px', left: '12px', display: 'flex', gap: '8px' }}>
          {(activeChannel === 'adc' || activeChannel === 'both') && (
            <span style={{
              background: 'rgba(2, 132, 199, 0.85)',
              color: '#fff',
              fontSize: '0.75rem',
              padding: '2px 8px',
              borderRadius: '4px',
              fontWeight: 600,
              boxShadow: '0 0 10px rgba(56, 189, 248, 0.5)'
            }}>
              CH1: 1.00 V/div (PA0 ADC) {metrics.adc_vavg}
            </span>
          )}
          {(activeChannel === 'pwm' || activeChannel === 'both') && (
            <span style={{
              background: 'rgba(202, 138, 4, 0.85)',
              color: '#fff',
              fontSize: '0.75rem',
              padding: '2px 8px',
              borderRadius: '4px',
              fontWeight: 600,
              boxShadow: '0 0 10px rgba(250, 204, 21, 0.5)'
            }}>
              CH2: 3.3V Logic (TIM1_CH1) {metrics.pwm_freq}
            </span>
          )}
        </div>

        <div style={{ position: 'absolute', bottom: '10px', right: '12px', background: 'rgba(15, 23, 42, 0.85)', padding: '4px 10px', borderRadius: '4px', fontSize: '0.75rem', color: '#94a3b8' }}>
          Burst Rate: <strong>64 Samples / 10 µs</strong>
        </div>
      </div>

      {/* Metrics Bar */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.75rem', marginTop: '1rem' }}>
        <div style={{ background: '#1e293b', padding: '0.75rem', borderRadius: '8px', border: '1px solid #334155' }}>
          <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>ADC Signal Vpp (PA0)</div>
          <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#38bdf8' }}>{metrics.adc_vpp}</div>
        </div>
        <div style={{ background: '#1e293b', padding: '0.75rem', borderRadius: '8px', border: '1px solid #334155' }}>
          <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>PWM Frequency (PA8)</div>
          <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#facc15' }}>{metrics.pwm_freq}</div>
        </div>
        <div style={{ background: '#1e293b', padding: '0.75rem', borderRadius: '8px', border: '1px solid #334155' }}>
          <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>PWM Duty Cycle</div>
          <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#4ade80' }}>{metrics.pwm_duty}</div>
        </div>
        <div style={{ background: '#1e293b', padding: '0.75rem', borderRadius: '8px', border: '1px solid #334155' }}>
          <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>Signal Status</div>
          <div style={{ fontSize: '0.95rem', fontWeight: 700, color: metrics.trigger_color }}>
            {metrics.signal_health}
          </div>
        </div>
      </div>
    </div>
  );
}
