import React, { useEffect, useState, useRef } from 'react';
import {
  Sparkles, Zap, AlertTriangle, Lightbulb, MessageSquare, Send,
  RefreshCw, Check, Copy, Code, Terminal, Bot, User, ChevronRight,
  ShieldAlert, Activity, ArrowRight, CornerDownLeft
} from 'lucide-react';
import {
  getAIAnalysis, analyzeRealtimeError, sendAIChatMessage,
  getAIRCAStatus, setAIRCAMode, scanConnectedBoard,
  compileIDECode, dumpIDEFirmware, getAgentsList, API_BASE
} from '../services/api';

export default function AIAnalysisPanel() {
  const [activeTab, setActiveTab] = useState('rca'); // 'rca' | 'chat'
  const [analysis, setAnalysis] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [copiedCode, setCopiedCode] = useState(false);
  
  // Custom error input in RCA tab
  const [customError, setCustomError] = useState('');
  const [showCustomInput, setShowCustomInput] = useState(false);

  // AI Chat state
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: "Hello! I am your real-time **MCU AI Root Cause & Debugging Assistant**.\n\nI can diagnose validation errors, explain telemetry logs, and provide copyable firmware fixes or CLI commands.\n\nAsk me anything or click **'Analyze with AI'** on any error in the logs!"
    }
  ]);
  const [inputMessage, setInputMessage] = useState('');
  const [isChatSending, setIsChatSending] = useState(false);
  const chatBottomRef = useRef(null);

  const [isPinned, setIsPinned] = useState(false);
  const isPinnedRef = useRef(false);
  const activeErrorRef = useRef(null);

  // Engine status
  const [engineInfo, setEngineInfo] = useState({
    mode: 'auto',
    active_provider: 'offline',
    active_model: 'Checking...',
    groq: { available: false },
    ollama: { available: false }
  });
  const [detectedBoard, setDetectedBoard] = useState(null);
  const [showDiffView, setShowDiffView] = useState(false);
  const [closedLoopBusy, setClosedLoopBusy] = useState(false);
  const [closedLoopLogs, setClosedLoopLogs] = useState([]);

  // Fetch initial analysis and keep it synchronized with real-time test failures
  useEffect(() => {
    getAIRCAStatus().then(info => {
      if (info) setEngineInfo(info);
    });
    scanConnectedBoard().then(b => {
      if (b) setDetectedBoard(b);
    }).catch(() => {});

    const refreshAnalysis = () => {
      // Do NOT overwrite if user has clicked an error to diagnose
      if (isPinnedRef.current) return;

      getAIAnalysis().then(res => {
        if (isPinnedRef.current) return;
        if (res && res.confidence > 0) {
          setAnalysis(res);
        }
      });
    };

    refreshAnalysis();
    const interval = setInterval(refreshAnalysis, 2500);
    return () => clearInterval(interval);
  }, []);

  // Listen for custom event from RealTimeLogsPanel or TestExecutionPanel
  useEffect(() => {
    const handleDiagnoseEvent = (e) => {
      if (e.detail) {
        handleRunRCA(e.detail.message, e.detail.agent);
      }
    };
    window.addEventListener('mcu-diagnose-error', handleDiagnoseEvent);
    return () => window.removeEventListener('mcu-diagnose-error', handleDiagnoseEvent);
  }, []);

  useEffect(() => {
    if (activeTab === 'chat') {
      chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, activeTab]);

  // Run RCA on an error
  const handleRunRCA = async (errMsg, affectedIp = 'System') => {
    // Pin this error so background polling will NOT overwrite it
    isPinnedRef.current = true;
    setIsPinned(true);
    activeErrorRef.current = { message: errMsg, agent: affectedIp };

    setIsAnalyzing(true);
    setActiveTab('rca');
    const activeTarget = detectedBoard?.targetMcu && detectedBoard.targetMcu !== 'No Target Detected'
      ? detectedBoard.targetMcu
      : (localStorage.getItem('mcu_ide_target_mcu') || 'Unknown Target');

    try {
      const result = await analyzeRealtimeError({
        errorMessage: errMsg,
        errorLog: errMsg,
        affectedIp: affectedIp,
        targetMcu: activeTarget
      });
      if (result) {
        setAnalysis(result);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsAnalyzing(false);
    }
  };

  // Resume auto-sync with running agent tests
  const handleResumeAutoSync = () => {
    isPinnedRef.current = false;
    setIsPinned(false);
    activeErrorRef.current = null;
    getAIAnalysis().then(res => {
      if (res) setAnalysis(res);
    });
  };

  // Switch engine mode (online / local / auto)
  const handleSwitchMode = async (newMode) => {
    const updated = await setAIRCAMode(newMode);
    if (updated) setEngineInfo(updated);
  };

  // Send message in Chat
  const handleSendMessage = async (textToSend = null) => {
    const msg = (textToSend || inputMessage).trim();
    if (!msg || isChatSending) return;

    const newMessages = [...messages, { role: 'user', content: msg }];
    setMessages(newMessages);
    if (!textToSend) setInputMessage('');
    setIsChatSending(true);

    const activeTarget = detectedBoard?.targetMcu && detectedBoard.targetMcu !== 'No Target Detected'
      ? detectedBoard.targetMcu
      : (localStorage.getItem('mcu_ide_target_mcu') || 'No Target Detected');
    const boardCtx = `Target: ${activeTarget} | Hardware: ${detectedBoard?.connected ? `${detectedBoard.interface || 'SWD'} (${detectedBoard.comPort || 'SWD'})` : 'Disconnected'}`;

    try {
      const res = await sendAIChatMessage(newMessages, boardCtx);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: res.response || "No response received.",
        provider: res.provider,
        model: res.model
      }]);
    } catch (e) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: "Error communicating with AI backend. Please verify your connection."
      }]);
    } finally {
      setIsChatSending(false);
    }
  };

  const handleCopyCode = (code) => {
    if (!code) return;
    navigator.clipboard.writeText(code);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  // Build simple line-by-line side-by-side comparison rows against current IDE main file
  const getSideBySideRows = (suggested) => {
    if (!suggested) return [];
    let originalText = analysis?.original_code || '';
    if (!originalText) {
      try {
        const saved = JSON.parse(localStorage.getItem('mcu_ide_project_files_v2') || '{}');
        originalText = saved['main.c'] || Object.values(saved)[0] || '';
      } catch (e) {}
    }
    const origLines = String(originalText).split('\n');
    const fixLines = String(suggested).split('\n');
    const maxLen = Math.max(origLines.length, fixLines.length);
    const rows = [];
    for (let i = 0; i < Math.min(maxLen, 120); i++) {
      const left = origLines[i] ?? '';
      const right = fixLines[i] ?? '';
      rows.push({ line: i + 1, left, right, changed: left !== right });
    }
    return rows;
  };

  // Closed-Loop Auto-Fix -> Build -> Flash -> Retest
  const handleClosedLoopAutofix = async () => {
    setClosedLoopBusy(true);
    const logs = [];
    const pushLog = (msg) => {
      logs.push(`[${new Date().toLocaleTimeString()}] ${msg}`);
      setClosedLoopLogs([...logs]);
    };

    try {
      let projectFiles = {};
      try {
        projectFiles = JSON.parse(localStorage.getItem('mcu_ide_project_files_v2') || '{}');
      } catch (e) {}
      if (!projectFiles || Object.keys(projectFiles).length === 0) {
        projectFiles = { 'main.c': '' };
      }

      const snippet = String(analysis?.suggested_code_or_command || '');
      const looksLikeCompleteFirmware = /#include\b/.test(snippet) && /\bint\s+main\s*\(/.test(snippet);
      if (looksLikeCompleteFirmware) {
        projectFiles = { ...projectFiles, 'main.c': snippet };
        localStorage.setItem('mcu_ide_project_files_v2', JSON.stringify(projectFiles));
        window.dispatchEvent(new CustomEvent('mcu-ide-files-updated', { detail: projectFiles }));
        pushLog('Step 1/4 Applied full AI C fix to main.c.');
      } else {
        pushLog('Step 1/4 Remediation is a CLI/register hint; building existing IDE workspace files...');
      }

      const target = detectedBoard?.targetMcu && detectedBoard.targetMcu !== 'No Target Detected'
        ? detectedBoard.targetMcu
        : (localStorage.getItem('mcu_ide_target_mcu') || 'STM32F103xE');

      pushLog(`Step 2/4 Compiling workspace for ${target}...`);
      const compRes = await compileIDECode({
        files: projectFiles,
        language: 'c',
        target_mcu: target,
        optimization: '-O2'
      });
      if (!compRes?.success) {
        pushLog(`[ABORTED] Compilation failed: ${compRes?.errors?.[0] || compRes?.output || 'Unknown GCC error'}`);
        return;
      }
      pushLog(`Compiled cleanly -> ${compRes.hex_path || compRes.bin_path}`);

      pushLog(`Step 3/4 Flashing firmware onto physical ${target}...`);
      const flashRes = await dumpIDEFirmware({
        hex_path: compRes.hex_path,
        bin_path: compRes.bin_path,
        target_mcu: target
      });
      if (!flashRes?.success) {
        pushLog(`[ABORTED] Hardware flash failed: ${flashRes?.message || 'No connected SWD probe'}`);
        return;
      }
      pushLog(`Flashed in ${flashRes.duration_s || '?'}s.`);

      const compName = String(analysis?.affected_component || analysis?.affectedIP || activeErrorRef.current?.agent || 'uart').toLowerCase();
      const agent = getAgentsList().find(a => compName.includes(a.slug) || a.name.toLowerCase() === compName) || getAgentsList()[0];
      pushLog(`Step 4/4 Triggering real-time retest on ${agent.name}...`);
      const runRes = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode: 'real', port: 'AUTO' })
      });
      if (!runRes.ok) {
        pushLog(`[RETEST ERROR] ${agent.name} HTTP ${runRes.status}`);
        return;
      }
      await new Promise(r => setTimeout(r, 1500));
      const sumRes = await fetch(`${API_BASE}:${agent.port}/api/${agent.slug}/results/summary`).then(r => r.json()).catch(() => null);
      if (sumRes) {
        pushLog(`Retest Summary (${agent.name}): Total=${sumRes.total}, Pass=${sumRes.passed}, Fail=${sumRes.failed}, Blocked=${sumRes.blocked}`);
      } else {
        pushLog(`Retest started on ${agent.name}. Watch Live Logs for completion.`);
      }
    } catch (e) {
      pushLog(`[ERROR] ${e.message}`);
    } finally {
      setClosedLoopBusy(false);
    }
  };

  const getSeverityStyle = (sev) => {
    const s = String(sev || 'low').toLowerCase();
    if (s.includes('crit') || s.includes('high')) return { bg: 'rgba(239, 68, 68, 0.15)', text: 'var(--c-red)', border: 'rgba(239, 68, 68, 0.4)' };
    if (s.includes('med')) return { bg: 'rgba(245, 158, 11, 0.15)', text: 'var(--c-amber)', border: 'rgba(245, 158, 11, 0.4)' };
    return { bg: 'rgba(34, 197, 94, 0.15)', text: 'var(--c-green)', border: 'rgba(34, 197, 94, 0.4)' };
  };

  const sevStyle = getSeverityStyle(analysis?.severity);

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: '380px' }}>
      
      {/* ── Top Header & Tab Navigation ─────────────────────────────────── */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
        
        {/* Tabs */}
        <div style={{ display: 'flex', gap: '0.4rem', background: 'var(--bg-tertiary)', padding: '0.2rem', borderRadius: '8px' }}>
          <button
            onClick={() => setActiveTab('rca')}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.35rem',
              padding: '0.3rem 0.75rem', borderRadius: '6px', border: 'none',
              background: activeTab === 'rca' ? 'var(--accent-color)' : 'transparent',
              color: activeTab === 'rca' ? '#fff' : 'var(--text-secondary)',
              fontSize: '0.8rem', fontWeight: 600, cursor: 'pointer', transition: 'all 0.15s'
            }}
          >
            <Sparkles size={14} /> Why It Failed
          </button>
          <button
            onClick={() => setActiveTab('chat')}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.35rem',
              padding: '0.3rem 0.75rem', borderRadius: '6px', border: 'none',
              background: activeTab === 'chat' ? 'var(--accent-color)' : 'transparent',
              color: activeTab === 'chat' ? '#fff' : 'var(--text-secondary)',
              fontSize: '0.8rem', fontWeight: 600, cursor: 'pointer', transition: 'all 0.15s'
            }}
          >
            <MessageSquare size={14} /> AI Chat
            {messages.length > 1 && (
              <span style={{ fontSize: '0.68rem', background: 'rgba(14, 22, 38, 0.11)', padding: '0.05rem 0.35rem', borderRadius: '10px' }}>
                {messages.length - 1}
              </span>
            )}
          </button>
        </div>

        {/* Engine Switcher Pill */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', fontWeight: 500 }}>Engine:</span>
          <select
            value={engineInfo.mode}
            onChange={(e) => handleSwitchMode(e.target.value)}
            style={{
              padding: '0.2rem 0.45rem', borderRadius: '6px',
              border: '1px solid var(--border-color)',
              background: 'var(--bg-tertiary)', color: 'var(--text-primary)',
              fontSize: '0.75rem', fontWeight: 600, cursor: 'pointer'
            }}
          >
            <option value="auto">Auto</option>
            <option value="online">Online (Groq)</option>
            <option value="local">Local (Ollama)</option>
          </select>
          <span style={{
            fontSize: '0.68rem', padding: '0.15rem 0.45rem', borderRadius: '10px',
            background: engineInfo.active_provider === 'groq' ? 'rgba(34, 197, 94, 0.15)' : 'rgba(168, 85, 247, 0.15)',
            color: engineInfo.active_provider === 'groq' ? 'var(--c-green)' : 'var(--c-violet)',
            border: `1px solid ${engineInfo.active_provider === 'groq' ? 'rgba(34,197,94,0.3)' : 'rgba(168,85,247,0.3)'}`,
            fontWeight: 600
          }}>
            {engineInfo.active_provider === 'groq' ? 'GROQ' : 'OLLAMA'}
          </span>
        </div>
      </div>

      {/* ── TAB 1: ROOT CAUSE ANALYSIS ────────────────────────────────────── */}
      {activeTab === 'rca' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', flex: 1, overflowY: 'auto' }}>
          
          {/* Status / Issue Banner */}
          <div style={{
            padding: '0.75rem', borderRadius: '8px',
            background: 'var(--bg-secondary)', border: `1px solid ${sevStyle.border}`,
            display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem'
          }}>
            <div style={{ flex: 1 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.25rem' }}>
                <span style={{
                  fontSize: '0.7rem', padding: '0.1rem 0.4rem', borderRadius: '4px',
                  background: sevStyle.bg, color: sevStyle.text, fontWeight: 700,
                  border: `1px solid ${sevStyle.border}`, textTransform: 'uppercase'
                }}>
                  {analysis?.severity || 'Low'} Severity
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                  Part: <strong style={{ color: 'var(--text-primary)' }}>{analysis?.affected_component || analysis?.affectedIP || 'System'}</strong>
                </span>
                {analysis?.confidence && (
                  <span style={{ fontSize: '0.75rem', color: 'var(--accent-color)', fontWeight: 600 }}>
                    ({analysis.confidence}% Confidence)
                  </span>
                )}
                {isPinned && (
                  <span style={{
                    fontSize: '0.68rem', padding: '0.1rem 0.4rem', borderRadius: '4px',
                    background: 'rgba(59, 130, 246, 0.15)', color: 'var(--c-blue)', fontWeight: 600,
                    border: '1px solid rgba(59, 130, 246, 0.3)'
                  }}>
                    Pinned
                  </span>
                )}
              </div>
              <h3 style={{ margin: 0, fontSize: '0.92rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                {analysis?.detected_issue || analysis?.detectedIssue || "No problems found"}
              </h3>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              {isPinned && (
                <button
                  onClick={handleResumeAutoSync}
                  style={{
                    padding: '0.3rem 0.5rem', borderRadius: '6px',
                    border: '1px solid var(--border-color)',
                    background: 'var(--bg-tertiary)', color: 'var(--text-secondary)',
                    fontSize: '0.72rem', cursor: 'pointer', fontWeight: 500
                  }}
                  title="Clear pinned diagnosis and resume live auto-sync with running tests"
                >
                  Sync Live
                </button>
              )}
              <button
                onClick={() => setShowCustomInput(!showCustomInput)}
                style={{
                  padding: '0.3rem 0.5rem', borderRadius: '6px',
                  border: '1px solid var(--border-color)',
                  background: 'var(--bg-tertiary)', color: 'var(--text-secondary)',
                  fontSize: '0.72rem', cursor: 'pointer'
                }}
                title="Input custom log to diagnose"
              >
                Paste Error
              </button>
              <button
                onClick={() => {
                  const targetMsg = activeErrorRef.current?.message || analysis?.detected_issue || analysis?.detectedIssue;
                  const targetAgent = activeErrorRef.current?.agent || analysis?.affected_component || analysis?.affectedIP || "System";
                  if (targetMsg) {
                    handleRunRCA(targetMsg, targetAgent);
                  }
                }}
                disabled={isAnalyzing}
                style={{
                  display: 'flex', alignItems: 'center', gap: '0.3rem',
                  padding: '0.3rem 0.6rem', borderRadius: '6px', border: 'none',
                  background: 'var(--accent-color)', color: '#fff',
                  fontSize: '0.72rem', fontWeight: 600, cursor: 'pointer'
                }}
              >
                <RefreshCw size={12} className={isAnalyzing ? 'spin' : ''} style={{ animation: isAnalyzing ? 'spin 1s linear infinite' : 'none' }} />
                {isAnalyzing ? 'Analyzing...' : 'Check Again'}
              </button>
            </div>
          </div>

          {/* Custom Error Input Box (collapsible) */}
          {showCustomInput && (
            <div style={{ padding: '0.5rem', background: 'var(--bg-tertiary)', borderRadius: '6px', display: 'flex', gap: '0.4rem' }}>
              <input
                type="text"
                placeholder="Paste an error or log to diagnose with AI..."
                value={customError}
                onChange={e => setCustomError(e.target.value)}
                style={{
                  flex: 1, padding: '0.35rem 0.6rem', borderRadius: '6px',
                  border: '1px solid var(--border-color)', background: 'var(--bg-primary)',
                  color: 'var(--text-primary)', fontSize: '0.8rem'
                }}
                onKeyDown={e => { if (e.key === 'Enter') handleRunRCA(customError); }}
              />
              <button
                onClick={() => handleRunRCA(customError)}
                disabled={!customError.trim() || isAnalyzing}
                style={{
                  padding: '0.35rem 0.75rem', borderRadius: '6px', border: 'none',
                  background: 'var(--accent-color)', color: '#fff', fontSize: '0.75rem',
                  fontWeight: 600, cursor: 'pointer'
                }}
              >
                Analyze
              </button>
            </div>
          )}

          {/* Root Cause Details */}
          <div style={{ padding: '0.65rem 0.75rem', background: 'var(--bg-secondary)', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.3rem', color: 'var(--c-amber)', fontSize: '0.8rem', fontWeight: 600 }}>
              <Zap size={14} /> Cause
            </div>
            <p style={{ margin: 0, fontSize: '0.82rem', lineHeight: 1.5, color: 'var(--text-primary)' }}>
              {analysis?.root_cause || analysis?.rootCause || "Waiting..."}
            </p>
          </div>

          {/* Actionable Remediation Steps */}
          {analysis?.actionable_steps && analysis.actionable_steps.length > 0 && (
            <div style={{ padding: '0.65rem 0.75rem', background: 'rgba(34, 197, 94, 0.06)', borderRadius: '6px', border: '1px solid rgba(34, 197, 94, 0.25)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.4rem', color: 'var(--c-green)', fontSize: '0.8rem', fontWeight: 600 }}>
                <Lightbulb size={14} /> How to fix it
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                {analysis.actionable_steps.map((step, idx) => (
                  <div key={idx} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.4rem', fontSize: '0.8rem', color: 'var(--text-primary)', lineHeight: 1.4 }}>
                    <span style={{
                      minWidth: '18px', height: '18px', borderRadius: '50%',
                      background: 'rgba(34, 197, 94, 0.2)', color: 'var(--c-green)',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      fontSize: '0.68rem', fontWeight: 700, flexShrink: 0, marginTop: '2px'
                    }}>
                      {idx + 1}
                    </span>
                    <span>{step}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Copyable Code / Command Remediation */}
          {analysis?.suggested_code_or_command && (
            <div style={{
              background: 'var(--surface-sunk)', borderRadius: '6px', border: '1px solid rgba(14, 22, 38, 0.055)',
              overflow: 'hidden'
            }}>
              <div style={{
                display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                padding: '0.35rem 0.65rem', background: 'var(--surface-sunk)', borderBottom: '1px solid rgba(14, 22, 38, 0.033)',
                gap: '0.4rem', flexWrap: 'wrap'
              }}>
                <span style={{ fontSize: '0.72rem', color: 'var(--ink-3)', display: 'flex', alignItems: 'center', gap: '0.3rem', fontFamily: 'monospace' }}>
                  <Code size={12} color="var(--c-blue)" /> Fix code
                </span>
                <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                  <button
                    onClick={() => setShowDiffView(!showDiffView)}
                    style={{
                      padding: '0.15rem 0.45rem', borderRadius: '4px', border: '1px solid rgba(14, 22, 38, 0.083)',
                      background: showDiffView ? 'rgba(59,130,246,0.22)' : 'transparent',
                      color: 'var(--ink-2)', fontSize: '0.68rem', cursor: 'pointer'
                    }}
                  >
                    {showDiffView ? 'Snippet View' : 'Side-by-Side Diff'}
                  </button>
                  <button
                    onClick={handleClosedLoopAutofix}
                    disabled={closedLoopBusy}
                    title="Apply fix -> Compile GCC -> Flash SWD -> Retest Agent"
                    style={{
                      display: 'flex', alignItems: 'center', gap: '0.25rem',
                      padding: '0.15rem 0.5rem', borderRadius: '4px', border: '1px solid rgba(34,197,94,0.45)',
                      background: 'rgba(34,197,94,0.16)', color: 'var(--c-green)',
                      fontSize: '0.68rem', fontWeight: 600, cursor: 'pointer'
                    }}
                  >
                    <Zap size={11} /> {closedLoopBusy ? 'Running Loop...' : 'Auto-Fix -> Flash -> Retest'}
                  </button>
                  <button
                    onClick={() => handleCopyCode(analysis.suggested_code_or_command)}
                    style={{
                      display: 'flex', alignItems: 'center', gap: '0.25rem',
                      padding: '0.15rem 0.45rem', borderRadius: '4px', border: '1px solid rgba(14, 22, 38, 0.083)',
                      background: copiedCode ? 'rgba(34,197,94,0.2)' : 'transparent',
                      color: copiedCode ? 'var(--c-green)' : 'var(--ink-2)',
                      fontSize: '0.68rem', cursor: 'pointer'
                    }}
                  >
                    {copiedCode ? <Check size={11} /> : <Copy size={11} />}
                    {copiedCode ? 'Copied!' : 'Copy'}
                  </button>
                </div>
              </div>
              {showDiffView ? (
                <div style={{ maxHeight: '220px', overflow: 'auto', fontFamily: 'monospace', fontSize: '0.72rem' }}>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', background: 'var(--surface-sunk)', color: 'var(--ink-3)', padding: '0.25rem 0.5rem', borderBottom: '1px solid var(--surface-2)', fontWeight: 700 }}>
                    <span>Your code</span>
                    <span>Suggested fix</span>
                  </div>
                  {getSideBySideRows(analysis.suggested_code_or_command).map((row) => (
                    <div key={row.line} style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', borderBottom: '1px solid rgba(14, 22, 38, 0.017)' }}>
                      <pre style={{
                        margin: 0, padding: '0.12rem 0.45rem', whiteSpace: 'pre-wrap',
                        background: row.changed ? 'rgba(239,68,68,0.12)' : 'transparent',
                        color: row.changed ? 'var(--c-red)' : 'var(--ink-3)'
                      }}>
                        {row.line}: {row.left}
                      </pre>
                      <pre style={{
                        margin: 0, padding: '0.12rem 0.45rem', whiteSpace: 'pre-wrap',
                        background: row.changed ? 'rgba(34,197,94,0.12)' : 'transparent',
                        color: row.changed ? 'var(--c-green)' : 'var(--ink-2)'
                      }}>
                        {row.line}: {row.right}
                      </pre>
                    </div>
                  ))}
                </div>
              ) : (
                <pre style={{
                  margin: 0, padding: '0.65rem', fontSize: '0.78rem',
                  color: 'var(--c-sky)', fontFamily: 'monospace', overflowX: 'auto',
                  lineHeight: 1.45
                }}>
                  {analysis.suggested_code_or_command}
                </pre>
              )}
              {closedLoopLogs.length > 0 && (
                <div style={{ padding: '0.45rem 0.65rem', borderTop: '1px solid var(--surface-2)', background: 'var(--surface-sunk)', fontSize: '0.7rem', fontFamily: 'monospace', color: 'var(--c-blue)' }}>
                  {closedLoopLogs.map((ln, idx) => <div key={idx}>{ln}</div>)}
                </div>
              )}
            </div>
          )}

          {/* Quick Chat Shortcut Bar */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 'auto', paddingTop: '0.4rem', borderTop: '1px solid var(--border-color)' }}>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              Engine: <strong style={{ color: 'var(--text-primary)' }}>{analysis?.engine_used || 'Groq / Ollama'}</strong>
            </span>
            <button
              onClick={() => {
                setActiveTab('chat');
                handleSendMessage(`Explain the root cause and step-by-step fix for: "${analysis?.detected_issue || analysis?.detectedIssue}"`);
              }}
              style={{
                display: 'flex', alignItems: 'center', gap: '0.3rem',
                padding: '0.25rem 0.65rem', borderRadius: '6px',
                border: '1px solid var(--accent-color)', background: 'rgba(59, 130, 246, 0.1)',
                color: 'var(--accent-color)', fontSize: '0.75rem', fontWeight: 600, cursor: 'pointer'
              }}
            >
              Ask AI <ArrowRight size={12} />
            </button>
          </div>
        </div>
      )}

      {/* ── TAB 2: INTERACTIVE AI ASSISTANT CHAT ───────────────────────────── */}
      {activeTab === 'chat' && (
        <div style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: '340px' }}>
          
          {/* Quick Prompt Chips */}
          <div style={{ display: 'flex', gap: '0.35rem', overflowX: 'auto', paddingBottom: '0.5rem', marginBottom: '0.4rem', borderBottom: '1px solid var(--border-color)' }}>
            {[
              "Fix UART loop:// port error",
              "Fix WinError 10013 socket error",
              "STM32F103 UART PA9/PA10 wiring",
              "How to verify CAN bus off recovery?"
            ].map((chip, idx) => (
              <button
                key={idx}
                onClick={() => handleSendMessage(chip)}
                style={{
                  padding: '0.2rem 0.5rem', borderRadius: '12px',
                  border: '1px solid var(--border-color)', background: 'var(--bg-tertiary)',
                  color: 'var(--text-secondary)', fontSize: '0.72rem', whiteSpace: 'nowrap',
                  cursor: 'pointer'
                }}
              >
                {chip}
              </button>
            ))}
          </div>

          {/* Chat Messages Thread */}
          <div style={{
            flex: 1, overflowY: 'auto', maxHeight: '250px',
            display: 'flex', flexDirection: 'column', gap: '0.6rem',
            paddingRight: '0.3rem'
          }}>
            {messages.map((m, idx) => (
              <div
                key={idx}
                style={{
                  display: 'flex', gap: '0.5rem',
                  alignItems: 'flex-start',
                  justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start'
                }}
              >
                {m.role === 'assistant' && (
                  <div style={{
                    width: '26px', height: '26px', borderRadius: '50%',
                    background: 'var(--accent-color)', color: '#fff',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    flexShrink: 0, marginTop: '2px'
                  }}>
                    <Bot size={15} />
                  </div>
                )}

                <div style={{
                  maxWidth: '82%', padding: '0.55rem 0.75rem', borderRadius: '8px',
                  background: m.role === 'user' ? 'var(--accent-color)' : 'var(--bg-secondary)',
                  color: m.role === 'user' ? '#fff' : 'var(--text-primary)',
                  fontSize: '0.8rem', lineHeight: 1.45,
                  border: m.role === 'user' ? 'none' : '1px solid var(--border-color)',
                  whiteSpace: 'pre-wrap', wordBreak: 'break-word'
                }}>
                  {m.content}
                  {m.provider && (
                    <div style={{ fontSize: '0.65rem', color: 'var(--text-secondary)', marginTop: '0.3rem', textAlign: 'right' }}>
                      via {m.provider}
                    </div>
                  )}
                </div>

                {m.role === 'user' && (
                  <div style={{
                    width: '26px', height: '26px', borderRadius: '50%',
                    background: 'var(--bg-tertiary)', color: 'var(--text-secondary)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    flexShrink: 0, marginTop: '2px', border: '1px solid var(--border-color)'
                  }}>
                    <User size={15} />
                  </div>
                )}
              </div>
            ))}

            {isChatSending && (
              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', color: 'var(--text-secondary)', fontSize: '0.78rem' }}>
                <RefreshCw size={14} className="spin" style={{ animation: 'spin 1s linear infinite' }} />
                <span>AI is thinking...</span>
              </div>
            )}
            <div ref={chatBottomRef} />
          </div>

          {/* Chat Input Bar */}
          <div style={{ display: 'flex', gap: '0.4rem', marginTop: '0.6rem' }}>
            <input
              type="text"
              placeholder="Ask AI how to solve an error, explain logs, or generate code..."
              value={inputMessage}
              onChange={e => setInputMessage(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') handleSendMessage(); }}
              disabled={isChatSending}
              style={{
                flex: 1, padding: '0.45rem 0.75rem', borderRadius: '6px',
                border: '1px solid var(--border-color)', background: 'var(--bg-primary)',
                color: 'var(--text-primary)', fontSize: '0.82rem'
              }}
            />
            <button
              onClick={() => handleSendMessage()}
              disabled={!inputMessage.trim() || isChatSending}
              style={{
                display: 'flex', alignItems: 'center', gap: '0.35rem',
                padding: '0.45rem 0.9rem', borderRadius: '6px', border: 'none',
                background: 'var(--accent-color)', color: '#fff',
                fontSize: '0.8rem', fontWeight: 600, cursor: 'pointer',
                opacity: (!inputMessage.trim() || isChatSending) ? 0.6 : 1
              }}
            >
              <Send size={14} /> Send
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
