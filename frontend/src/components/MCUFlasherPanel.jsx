import React, { useState, useEffect, useRef } from 'react';
import { scanConnectedBoard, flashFirmwareFile, generateAndDumpTestSuite, subscribeBoardUpdates, fetchConnectedProbes } from '../services/api';
import {
  Cpu, Zap, Upload, CheckCircle2, RefreshCw, Terminal,
  HardDrive, ShieldCheck, Code2, Wifi, WifiOff, ChevronDown,
  ChevronUp, Activity, Clock, AlertCircle, FileText
} from 'lucide-react';

// Status badge colours
const STATUS_STYLES = {
  HARDWARE_DETECTED: { bg: 'rgba(34,197,94,0.08)',  border: 'rgba(34,197,94,0.35)',  dot: '#22c55e', label: '🟢 LIVE HARDWARE DETECTED',   labelColor: '#4ade80' },
  HARDWARE_ERROR:    { bg: 'rgba(239,68,68,0.08)',  border: 'rgba(239,68,68,0.35)',  dot: '#ef4444', label: '🔴 NO BOARD DETECTED',           labelColor: '#f87171' },
  BACKEND_OFFLINE:   { bg: 'rgba(251,191,36,0.08)', border: 'rgba(251,191,36,0.3)',  dot: '#f59e0b', label: '⚠️ BACKEND OFFLINE',            labelColor: '#fbbf24' },
};

export default function MCUFlasherPanel({ onBoardDetected, onValidationTriggered, activeSelectedIPs = [] }) {
  const [boardInfo,      setBoardInfo]      = useState(null);
  const [isScanning,     setIsScanning]     = useState(false);
  const [lastScanned,    setLastScanned]    = useState(null);
  const [showDetLog,     setShowDetLog]     = useState(false);
  const [liveConnected,  setLiveConnected]  = useState(false);
  const [probesList,     setProbesList]     = useState([]);
  const [selectedProbeId, setSelectedProbeId] = useState('auto');
  const [isScanningProbes, setIsScanningProbes] = useState(false);

  const [selectedFile,       setSelectedFile]       = useState(null);
  const [selectedSpecFiles,  setSelectedSpecFiles]  = useState([]);
  const [isDraggingSpec,     setIsDraggingSpec]     = useState(false);
  const [isDraggingBin,      setIsDraggingBin]      = useState(false);
  const [isFlashing,         setIsFlashing]         = useState(false);
  const [isGenerating,       setIsGenerating]       = useState(false);
  const [flashProgress,      setFlashProgress]      = useState(0);
  const [flashLogs,          setFlashLogs]          = useState([]);
  const [flashResult,        setFlashResult]        = useState(null);
  const fileInputRef     = useRef(null);
  const specFileInputRef = useRef(null);
  const logsEndRef       = useRef(null);

  // ── Auto-scroll flash log terminal ─────────────────────────────────────────
  useEffect(() => {
    if (logsEndRef.current) logsEndRef.current.scrollIntoView({ behavior: 'smooth' });
  }, [flashLogs]);

  // ── Initial scan ────────────────────────────────────────────────────────────
  useEffect(() => {
    handleScanBoard(false);
    loadProbes();
  }, []);

  const loadProbes = async () => {
    setIsScanningProbes(true);
    try {
      const p = await fetchConnectedProbes();
      setProbesList(p || []);
    } catch {
      setProbesList([]);
    } finally {
      setIsScanningProbes(false);
    }
  };

  // ── SSE live subscription (hot-plug detection) ───────────────────────────────
  useEffect(() => {
    const unsubscribe = subscribeBoardUpdates((board) => {
      setBoardInfo(board);
      setLastScanned(new Date().toLocaleTimeString());
      setLiveConnected(true);
      loadProbes();
      if (onBoardDetected) onBoardDetected(board);
    });

    return () => {
      unsubscribe();
      setLiveConnected(false);
    };
  }, []);

  // ── Auto-retry scan every 1s when backend is offline + listen for Electron backend-ready ──
  useEffect(() => {
    const offReady = window.electronAPI?.onBackendReady?.(() => {
      handleScanBoard(false);
    });
    if (!boardInfo || boardInfo.status === 'BACKEND_OFFLINE') {
      const timer = setInterval(() => handleScanBoard(false), 1000);
      return () => {
        clearInterval(timer);
        if (offReady) offReady();
      };
    }
    return () => {
      if (offReady) offReady();
    };
  }, [boardInfo?.status]);


  // ── Manual scan ─────────────────────────────────────────────────────────────
  const handleScanBoard = async (force = true) => {
    setIsScanning(true);
    try {
      const board = await scanConnectedBoard(force);
      setBoardInfo(board);
      setLastScanned(new Date().toLocaleTimeString());
      if (board && board.status !== 'BACKEND_OFFLINE') {
        setLiveConnected(true);
      }
      await loadProbes();
      if (onBoardDetected) onBoardDetected(board);
    } catch (err) {
      console.error('Board scan error:', err);
    } finally {
      setIsScanning(false);
    }
  };

  const handleFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      setFlashResult(null);
      setFlashLogs([]);
      setFlashProgress(0);
    }
  };

  const handleStartFlash = async () => {
    if (!selectedFile) return;
    setIsFlashing(true);
    setFlashProgress(5);
    setFlashLogs(['[5%] Initializing Universal Flashing Engine...']);
    try {
      const res = await flashFirmwareFile(selectedFile);
      if (res?.logs) setFlashLogs(res.logs);
      setFlashProgress(100);
      setFlashResult(res?.result || { status: 'SUCCESS', message: 'Flashing Complete!' });
    } catch (err) {
      setFlashLogs(prev => [...prev, `[ERROR] ${err.message}`]);
      setFlashResult({ status: 'ERROR', message: err.message });
    } finally {
      setIsFlashing(false);
    }
  };

  const handleGenerateAndDump = async () => {
    setIsGenerating(true);
    setIsFlashing(true);
    setFlashProgress(10);
    setFlashResult(null);
    setFlashLogs([
      '[10%] Generating AI C Test Firmware Source Code...',
      ...(selectedSpecFiles.length > 0
        ? [`[AI DOC PARSER] Parsing ${selectedSpecFiles.length} uploaded file(s): ${selectedSpecFiles.map(f => f.name).join(', ')}...`]
        : [])
    ]);
    try {
      const selectedIPs = (activeSelectedIPs && activeSelectedIPs.length > 0)
        ? activeSelectedIPs 
        : (boardInfo?.detectedIPs || ['UART Agent', 'SPI Agent', 'I2C Agent', 'GPIO Agent']);
      const res = await generateAndDumpTestSuite(selectedIPs, selectedSpecFiles);
      if (res?.logs) setFlashLogs(res.logs);
      setFlashProgress(100);
      setFlashResult(res?.flashResult || { status: 'SUCCESS', message: 'Dynamic AI Test Suite Generated & Dumped!' });

      if (res?.assertionCounts) {
        localStorage.setItem('mcu_assertion_counts', JSON.stringify(res.assertionCounts));
        window.dispatchEvent(new CustomEvent('mcu-assertion-counts-updated', { detail: res.assertionCounts }));
      }
      if (res?.docContext?.targetMcu && onBoardDetected) {
        onBoardDetected({
          ...boardInfo,
          targetMcu: res.docContext.targetMcu,
          detectedIPs: res.docContext.detectedIPs || boardInfo.detectedIPs,
          pinMap: res.docContext.pinMap || boardInfo.pinMap
        });
      }
    } catch (err) {
      setFlashLogs(prev => [...prev, `[ERROR] ${err.message}`]);
      setFlashResult({ status: 'ERROR', message: err.message });
    } finally {
      setIsFlashing(false);
      setIsGenerating(false);
    }
  };

  // ── Computed status style ────────────────────────────────────────────────────
  const statusKey = boardInfo?.status || 'BACKEND_OFFLINE';
  const style     = STATUS_STYLES[statusKey] || STATUS_STYLES['BACKEND_OFFLINE'];
  const detLog    = boardInfo?.detectionLog || [];

  return (
    <div className="panel" style={{ marginBottom: '1.5rem', border: `1px solid ${style.border}`, transition: 'border-color 0.4s ease' }}>

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', paddingBottom: '0.75rem', borderBottom: '1px solid var(--border-color)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <Zap size={24} color="#3b82f6" />
          <div>
            <h2 style={{ fontSize: '1.15rem', fontWeight: 'bold', margin: 0 }}>
              Universal MCU / SoC Flasher &amp; Auto-Discovery
            </h2>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
              STM32 · ESP32 · RP2040 · Arduino · nRF52 · NXP · TI · Renesas · RISC-V · SAMD
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {/* Live SSE indicator */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.75rem', color: liveConnected ? '#4ade80' : '#94a3b8' }}>
            {liveConnected
              ? <><Activity size={12} /><span>Live</span></>
              : <><WifiOff size={12} /><span>Offline</span></>}
          </div>

          {lastScanned && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              <Clock size={11} /> {lastScanned}
            </div>
          )}

          <button
            className="btn btn-primary"
            onClick={() => handleScanBoard(true)}
            disabled={isScanning}
            style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: '#2563eb', minWidth: '170px' }}
          >
            <RefreshCw size={16} className={isScanning ? 'spin' : ''} />
            {isScanning ? 'Scanning Hardware...' : 'Scan Connected Board'}
          </button>
        </div>
      </div>

      {/* ── Board Info Card ─────────────────────────────────────────────────── */}
      {boardInfo && statusKey === 'HARDWARE_ERROR' && (
        <div style={{ background: style.bg, borderRadius: '8px', padding: '1rem', marginBottom: '1.25rem', border: `1px solid ${style.border}` }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', color: '#f87171' }}>
            <ShieldCheck size={24} color="#ef4444" />
            <div>
              <strong style={{ fontSize: '1rem', display: 'block' }}>🔴 No Board Detected</strong>
              <span style={{ fontSize: '0.82rem', color: '#fca5a5' }}>
                No USB debug probe (ST-Link / J-Link / DAPLink / CMSIS-DAP) or Serial COM port found.
                Plug in your board via USB and click <strong>[Scan Connected Board]</strong>.
              </span>
            </div>
          </div>
          {detLog.length > 0 && (
            <div style={{ marginTop: '0.75rem', background: 'rgba(0,0,0,0.25)', borderRadius: '6px', padding: '0.6rem', fontFamily: 'monospace', fontSize: '0.74rem', color: '#94a3b8' }}>
              {detLog.map((l, i) => <div key={i}>{l}</div>)}
            </div>
          )}
        </div>
      )}

      {boardInfo && statusKey === 'BACKEND_OFFLINE' && (
        <div style={{ background: style.bg, borderRadius: '8px', padding: '1rem', marginBottom: '1.25rem', border: `1px solid ${style.border}` }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem', flexWrap: 'wrap', color: '#fbbf24' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <AlertCircle size={24} />
              <div>
                <strong style={{ display: 'block', fontSize: '1rem' }}>
                  {window.electronAPI ? '⏳ Initializing Standalone Hardware Backend...' : '⚠️ Flasher Backend Offline'}
                </strong>
                <span style={{ fontSize: '0.82rem', color: '#fde68a' }}>
                  {window.electronAPI
                    ? 'Starting internal multi-agent backend services automatically (retrying every 1s)...'
                    : (
                      <>
                        Start the backend: <code style={{ background: 'rgba(0,0,0,0.3)', padding: '0.1rem 0.4rem', borderRadius: '4px' }}>
                          python flasher-ai-agent/backend/main.py --mode real
                        </code>
                        &nbsp;— auto-retrying every 1s...
                      </>
                    )}
                </span>
              </div>
            </div>
            {window.electronAPI?.restartBackend && (
              <button
                className="btn btn-secondary"
                onClick={async () => {
                  setIsScanning(true);
                  await window.electronAPI.restartBackend();
                  await handleScanBoard(false);
                }}
                style={{ fontSize: '0.8rem', padding: '0.4rem 0.85rem' }}
              >
                <RefreshCw size={14} /> Restart Internal Backend
              </button>
            )}
          </div>
        </div>
      )}

      {boardInfo && statusKey === 'HARDWARE_DETECTED' && (
        <div style={{ background: style.bg, borderRadius: '10px', padding: '1rem', marginBottom: '1.25rem', border: `1px solid ${style.border}`, transition: 'all 0.4s ease' }}>

          {/* Status badge row */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ width: 10, height: 10, borderRadius: '50%', background: style.dot, display: 'inline-block',
                             boxShadow: statusKey === 'HARDWARE_DETECTED' ? `0 0 8px ${style.dot}` : 'none',
                             animation: statusKey === 'HARDWARE_DETECTED' ? 'pulse-dot 2s infinite' : 'none' }} />
              <strong style={{ fontSize: '0.85rem', color: style.labelColor }}>{style.label}</strong>
            </div>
            {boardInfo.mcuIdCode && (
              <span style={{ fontSize: '0.72rem', color: '#94a3b8', fontFamily: 'monospace' }}>
                DEV_ID={boardInfo.mcuIdCode.devId} | REV_ID={boardInfo.mcuIdCode.revId}
              </span>
            )}
          </div>

          {/* Main info grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '1rem', marginBottom: '0.75rem' }}>
            <div>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.2rem' }}>Detected Board</span>
              <strong style={{ fontSize: '1rem', color: '#60a5fa' }}>{boardInfo.boardName}</strong>
            </div>
            <div>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.2rem' }}>Target MCU / SoC</span>
              <strong style={{ fontSize: '0.95rem', color: '#e2e8f0' }}>{boardInfo.targetMcu}</strong>
            </div>
            <div>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.2rem' }}>Programmer / Interface</span>
              <strong style={{ fontSize: '0.88rem', color: '#34d399' }}>{boardInfo.interface}</strong>
            </div>
            <div>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.2rem' }}>COM / Serial Port</span>
              <strong style={{ fontSize: '0.88rem', color: '#f59e0b' }}>{boardInfo.comPort}</strong>
            </div>
          </div>

          {/* Board candidates */}
          {boardInfo.boardCandidates?.length > 0 && (
            <div style={{ marginBottom: '0.6rem', display: 'flex', gap: '0.4rem', flexWrap: 'wrap', alignItems: 'center' }}>
              <span style={{ fontSize: '0.72rem', fontWeight: 600, color: '#94a3b8' }}>Possible Boards:</span>
              {boardInfo.boardCandidates.slice(0, 4).map((b, i) => (
                <span key={i} style={{ fontSize: '0.72rem', background: 'rgba(251,191,36,0.12)', color: '#fbbf24', padding: '0.15rem 0.5rem', borderRadius: '10px', border: '1px solid rgba(251,191,36,0.25)' }}>
                  {b}
                </span>
              ))}
            </div>
          )}

          {/* Detected IP Agents */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', paddingTop: '0.5rem', borderTop: '1px dashed rgba(255,255,255,0.1)' }}>
            <span style={{ fontSize: '0.72rem', fontWeight: 700, color: '#94a3b8' }}>Mapped IP Agents:</span>
            {boardInfo.detectedIPs?.map((ip, idx) => (
              <span key={idx} style={{ background: 'rgba(34,197,94,0.12)', color: '#4ade80', fontSize: '0.72rem', padding: '0.2rem 0.55rem', borderRadius: '12px', border: '1px solid rgba(34,197,94,0.3)' }}>
                {ip}
              </span>
            ))}
          </div>

          {/* Detection Log accordion */}
          {detLog.length > 0 && (
            <div style={{ marginTop: '0.75rem', borderTop: '1px solid rgba(255,255,255,0.06)', paddingTop: '0.5rem' }}>
              <button
                onClick={() => setShowDetLog(!showDetLog)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#64748b', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.3rem', padding: 0 }}
              >
                {showDetLog ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                Detection Log ({detLog.length} steps)
              </button>
              {showDetLog && (
                <div style={{ marginTop: '0.5rem', background: 'rgba(0,0,0,0.3)', borderRadius: '6px', padding: '0.6rem', fontFamily: 'monospace', fontSize: '0.73rem', color: '#94a3b8', maxHeight: '120px', overflowY: 'auto' }}>
                  {detLog.map((l, i) => <div key={i} style={{ lineHeight: 1.5 }}>{l}</div>)}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ── Hardware Debug Probe Mesh Selector ─────────────────────────────── */}
      <div style={{
        background: 'var(--bg-secondary)',
        border: '1px solid var(--border-color)',
        borderRadius: '8px',
        padding: '0.65rem 0.9rem',
        marginBottom: '1rem',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '0.75rem'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <Zap size={16} color="#38bdf8" />
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <span style={{ fontSize: '0.82rem', fontWeight: 700, color: '#f1f5f9' }}>Unified Multi-Probe Mesh</span>
              <span style={{
                fontSize: '0.68rem',
                background: probesList.length > 0 ? 'rgba(34,197,94,0.15)' : 'rgba(148,163,184,0.15)',
                color: probesList.length > 0 ? '#4ade80' : '#94a3b8',
                border: `1px solid ${probesList.length > 0 ? 'rgba(34,197,94,0.3)' : 'rgba(148,163,184,0.3)'}`,
                padding: '0.1rem 0.45rem',
                borderRadius: '10px'
              }}>
                {probesList.length} probe{probesList.length === 1 ? '' : 's'} available
              </span>
            </div>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>
              Hardware interface routing (PyOCD ST-Link/CMSIS-DAP, SEGGER J-Link, ESPTool, OpenOCD)
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <select
            value={selectedProbeId}
            onChange={(e) => setSelectedProbeId(e.target.value)}
            style={{
              background: 'rgba(15,23,42,0.85)',
              color: '#f8fafc',
              border: '1px solid rgba(255,255,255,0.15)',
              borderRadius: '6px',
              padding: '0.35rem 0.75rem',
              fontSize: '0.78rem',
              cursor: 'pointer',
              outline: 'none',
              minWidth: '240px'
            }}
          >
            <option value="auto">⚡ Auto-Select Best Probe (Universal Mesh)</option>
            {probesList.map((pr) => (
              <option key={pr.probe_id} value={pr.probe_id}>
                {pr.name} [{pr.backend?.toUpperCase()} / {pr.transport}]
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={loadProbes}
            disabled={isScanningProbes}
            className="btn btn-secondary"
            style={{ fontSize: '0.75rem', padding: '0.35rem 0.6rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}
            title="Rescan hardware debug probes"
          >
            <RefreshCw size={12} className={isScanningProbes ? 'animate-spin' : ''} />
            <span>Rescan</span>
          </button>
        </div>
      </div>

      {/* ── Firmware Controls ───────────────────────────────────────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.25rem' }}>
        {/* Upload Column: 2 Compact Stacked Sections (Datasheet at TOP, Binary at BOTTOM) */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
          
          {/* Top Section: MCU Datasheet / IP Spec / Source Code */}
          <div 
            onClick={() => specFileInputRef.current?.click()}
            onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); setIsDraggingSpec(true); }}
            onDragLeave={(e) => { e.preventDefault(); e.stopPropagation(); setIsDraggingSpec(false); }}
            onDrop={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setIsDraggingSpec(false);
              const files = Array.from(e.dataTransfer.files || []);
              if (files.length > 0) {
                setSelectedSpecFiles(prev => {
                  const existingNames = new Set(prev.map(f => f.name));
                  const newFiles = files.filter(f => !existingNames.has(f.name));
                  return [...prev, ...newFiles];
                });
              }
            }}
            style={{
              border: isDraggingSpec 
                ? '2px dashed #60a5fa' 
                : selectedSpecFiles.length > 0 
                  ? '1px solid #3b82f6' 
                  : '1px dashed var(--border-color)',
              borderRadius: '8px',
              padding: '0.75rem 0.9rem',
              background: isDraggingSpec 
                ? 'rgba(59,130,246,0.18)' 
                : selectedSpecFiles.length > 0 
                  ? 'rgba(59,130,246,0.06)' 
                  : 'var(--bg-secondary)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              cursor: 'pointer',
              transition: 'all 0.2s ease'
            }}
          >
            <input
              type="file"
              ref={specFileInputRef}
              multiple
              onChange={(e) => {
                const files = Array.from(e.target.files || []);
                if (files.length > 0) {
                  setSelectedSpecFiles(prev => {
                    const existingNames = new Set(prev.map(f => f.name));
                    const newFiles = files.filter(f => !existingNames.has(f.name));
                    return [...prev, ...newFiles];
                  });
                }
                e.target.value = null;
              }}
              accept=".pdf,.txt,.c,.cpp,.h,.hpp,.svd,.json,.xml,.md,.dts,.config"
              style={{ display: 'none' }}
            />
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <FileText size={16} color="#60a5fa" />
                <h4 style={{ margin: 0, fontSize: '0.85rem', fontWeight: 600 }}>MCU Datasheet / IP Spec / Code</h4>
              </div>
              <span style={{ fontSize: '0.68rem', color: '#93c5fd', background: 'rgba(59,130,246,0.2)', padding: '0.12rem 0.45rem', borderRadius: '4px', fontWeight: 600 }}>
                Multi-File (.PDF, .C, .H, .SVD)
              </span>
            </div>
            <p style={{ fontSize: '0.72rem', color: isDraggingSpec ? '#93c5fd' : 'var(--text-secondary)', margin: '0 0 0.45rem', lineHeight: 1.25 }}>
              {isDraggingSpec ? 'Drop multiple files here...' : 'Drag & drop or click to select multiple specs/code files. AI generates combined test cases.'}
            </p>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={(e) => { e.stopPropagation(); specFileInputRef.current?.click(); }}
                  style={{ fontSize: '0.75rem', padding: '0.25rem 0.55rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}
                >
                  <Upload size={13} /> {selectedSpecFiles.length > 0 ? '+ Add More Files' : 'Browse Multiple Files'}
                </button>
                {selectedSpecFiles.length > 1 && (
                  <button
                    type="button"
                    onClick={(e) => { e.stopPropagation(); setSelectedSpecFiles([]); }}
                    style={{ background: 'none', border: 'none', color: '#f87171', fontSize: '0.7rem', cursor: 'pointer', textDecoration: 'underline', padding: 0 }}
                  >
                    Clear All
                  </button>
                )}
              </div>
              {selectedSpecFiles.length > 0 && (
                <span style={{ fontSize: '0.72rem', color: '#93c5fd', fontWeight: 600 }}>
                  📁 {selectedSpecFiles.length} file{selectedSpecFiles.length > 1 ? 's' : ''} ({(selectedSpecFiles.reduce((acc, f) => acc + f.size, 0) / 1024).toFixed(1)} KB)
                </span>
              )}
            </div>

            {/* List of uploaded files */}
            {selectedSpecFiles.length > 0 && (
              <div style={{ marginTop: '0.45rem', display: 'flex', flexWrap: 'wrap', gap: '0.35rem', maxHeight: '75px', overflowY: 'auto' }}>
                {selectedSpecFiles.map((file, idx) => (
                  <div
                    key={idx}
                    onClick={(e) => e.stopPropagation()}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.3rem',
                      background: 'rgba(59,130,246,0.18)',
                      padding: '0.15rem 0.45rem',
                      borderRadius: '4px',
                      fontSize: '0.72rem',
                      color: '#bfdbfe'
                    }}
                  >
                    <span title={file.name}>📄 {file.name.length > 20 ? file.name.slice(0, 18) + '...' : file.name}</span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedSpecFiles(prev => prev.filter((_, i) => i !== idx));
                      }}
                      style={{ background: 'none', border: 'none', color: '#f87171', cursor: 'pointer', padding: 0, fontSize: '0.8rem', fontWeight: 'bold', lineHeight: 1 }}
                      title="Remove this file"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Bottom Section: Pre-Compiled Firmware Binary (.HEX / .BIN) */}
          <div 
            onClick={() => fileInputRef.current?.click()}
            onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); setIsDraggingBin(true); }}
            onDragLeave={(e) => { e.preventDefault(); e.stopPropagation(); setIsDraggingBin(false); }}
            onDrop={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setIsDraggingBin(false);
              const files = Array.from(e.dataTransfer.files || []);
              if (files.length > 0) {
                setSelectedFile(files[0]);
                setFlashResult(null);
                setFlashLogs([]);
                setFlashProgress(0);
              }
            }}
            style={{
              border: isDraggingBin 
                ? '2px dashed #34d399' 
                : selectedFile 
                  ? '1px solid #10b981' 
                  : '1px dashed var(--border-color)',
              borderRadius: '8px',
              padding: '0.75rem 0.9rem',
              background: isDraggingBin 
                ? 'rgba(16,185,129,0.18)' 
                : selectedFile 
                  ? 'rgba(16,185,129,0.06)' 
                  : 'var(--bg-secondary)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              cursor: 'pointer',
              transition: 'all 0.2s ease'
            }}
          >
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileSelect}
              accept=".hex,.bin,.elf"
              style={{ display: 'none' }}
            />
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <HardDrive size={16} color="#34d399" />
                <h4 style={{ margin: 0, fontSize: '0.85rem', fontWeight: 600 }}>Compiled Firmware Binary</h4>
              </div>
              <span style={{ fontSize: '0.68rem', color: '#94a3b8', background: 'rgba(255,255,255,0.06)', padding: '0.1rem 0.35rem', borderRadius: '4px' }}>
                .HEX, .BIN, .ELF
              </span>
            </div>
            <p style={{ fontSize: '0.72rem', color: isDraggingBin ? '#6ee7b7' : 'var(--text-secondary)', margin: '0 0 0.45rem', lineHeight: 1.25 }}>
              {isDraggingBin ? 'Drop firmware binary here...' : 'Pre-compiled binary payload ready to flash directly to MCU flash memory.'}
            </p>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={(e) => { e.stopPropagation(); fileInputRef.current?.click(); }}
                style={{ fontSize: '0.75rem', padding: '0.25rem 0.55rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}
              >
                <Upload size={13} /> {selectedFile ? 'Change Binary' : 'Browse .HEX / .BIN File'}
              </button>
              {selectedFile && (
                <div 
                  onClick={(e) => e.stopPropagation()}
                  style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', background: 'rgba(16,185,129,0.15)', padding: '0.2rem 0.45rem', borderRadius: '4px', fontSize: '0.74rem', color: '#6ee7b7', maxWidth: '60%', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                >
                  <span>💾 {selectedFile.name} ({(selectedFile.size / 1024).toFixed(1)} KB)</span>
                  <button
                    type="button"
                    onClick={(e) => { e.stopPropagation(); setSelectedFile(null); }}
                    style={{ background: 'none', border: 'none', color: '#f87171', cursor: 'pointer', padding: '0 2px', fontSize: '0.8rem', fontWeight: 'bold' }}
                    title="Remove file"
                  >
                    ×
                  </button>
                </div>
              )}
            </div>
          </div>

        </div>

        {/* Flashing Actions */}
        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', background: 'var(--bg-secondary)', padding: '1.25rem', borderRadius: '8px' }}>
          <div>
            <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.95rem' }}>AI Test Generator &amp; Flashing Dispatcher</h4>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '1rem' }}>
              Generates dynamic C test firmware, compiles to .HEX binary, dumps into MCU Flash via SWD / UART Bootloader, and starts real-time telemetry.
            </p>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            <button
              className="btn btn-primary"
              onClick={handleGenerateAndDump}
              disabled={isFlashing || isGenerating}
              style={{ width: '100%', padding: '0.75rem', fontSize: '0.9rem', fontWeight: 'bold', background: '#2563eb', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.5rem' }}
            >
              <Code2 size={18} />
              {isGenerating ? 'Compiling & Flashing AI Test Suite...' : 'Generate C Code, Compile .HEX & Dump to MCU'}
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                const el = document.getElementById('section-ide');
                if (el) el.scrollIntoView({ behavior: 'smooth' });
              }}
              style={{ width: '100%', padding: '0.6rem', fontSize: '0.85rem', fontWeight: 600, display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.5rem', background: 'linear-gradient(135deg, rgba(168,85,247,0.15) 0%, rgba(99,102,241,0.15) 100%)', borderColor: '#a855f7', color: '#c084fc' }}
              title="Open the Embedded C/C++ & Python IDE to edit, compile, optimize and dump code"
            >
              <Code2 size={16} />
              Open in Embedded Studio IDE (Write, Optimize & Dump)
            </button>

            <button
              className="btn btn-secondary"
              onClick={handleStartFlash}
              disabled={!selectedFile || isFlashing}
              style={{ width: '100%', padding: '0.6rem', fontSize: '0.85rem', background: selectedFile ? '#16a34a' : 'transparent', color: selectedFile ? '#fff' : 'var(--text-secondary)', border: '1px solid var(--border-color)', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.5rem' }}
            >
              <Zap size={16} />
              {isFlashing && !isGenerating ? 'Flashing Custom Binary...' : 'Flash Custom Uploaded .HEX / .BIN File'}
            </button>
          </div>
        </div>
      </div>

      {/* ── Flash Progress & Terminal ─────────────────────────────────────────── */}
      {(isFlashing || flashLogs.length > 0) && (
        <div style={{ marginTop: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', marginBottom: '0.25rem' }}>
            <span>Flashing Progress</span>
            <span>{flashProgress}%</span>
          </div>
          <div style={{ width: '100%', height: '8px', background: 'rgba(255,255,255,0.1)', borderRadius: '4px', overflow: 'hidden', marginBottom: '0.75rem' }}>
            <div style={{ width: `${flashProgress}%`, height: '100%', background: '#34d399', transition: 'width 0.3s ease' }} />
          </div>

          <div style={{ background: '#0f172a', color: '#38bdf8', padding: '0.75rem', borderRadius: '6px', fontFamily: 'monospace', fontSize: '0.78rem', maxHeight: '160px', overflowY: 'auto' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#94a3b8', borderBottom: '1px solid #1e293b', paddingBottom: '0.25rem', marginBottom: '0.5rem' }}>
              <Terminal size={14} /> Flasher Output Log Console
            </div>
            {flashLogs.map((log, idx) => <div key={idx} style={{ lineHeight: 1.4 }}>{log}</div>)}
            <div ref={logsEndRef} />
          </div>
        </div>
      )}

      {/* ── Flash Success Banner ──────────────────────────────────────────────── */}
      {flashResult?.status === 'SUCCESS' && (
        <div style={{ marginTop: '1rem', background: 'rgba(34,197,94,0.15)', border: '1px solid #22c55e', borderRadius: '6px', padding: '0.75rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#4ade80' }}>
            <CheckCircle2 size={20} />
            <div>
              <strong>MCU Code Dumped Successfully!</strong>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                Target reset and running. Board profile updated across all AI agents.
              </div>
            </div>
          </div>
          {onValidationTriggered && (
            <button className="btn btn-primary" onClick={onValidationTriggered} style={{ background: '#2563eb', fontSize: '0.8rem' }}>
              Start AI Driver Validation
            </button>
          )}
        </div>
      )}

      {flashResult?.status === 'ERROR' && (
        <div style={{ marginTop: '1rem', background: 'rgba(239,68,68,0.12)', border: '1px solid rgba(239,68,68,0.4)', borderRadius: '6px', padding: '0.75rem', color: '#fca5a5', fontSize: '0.85rem' }}>
          ❌ <strong>Flash Failed:</strong> {flashResult.message}
        </div>
      )}

      {/* Pulse animation for live dot */}
      <style>{`
        @keyframes pulse-dot {
          0%, 100% { opacity: 1; transform: scale(1); }
          50% { opacity: 0.6; transform: scale(1.3); }
        }
        .spin { animation: spin 1s linear infinite; }
        @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
      `}</style>
    </div>
  );
}
