import React, { useState, useEffect } from 'react';
import { Cpu, Cloud, HardDrive, Zap, CheckCircle2, AlertTriangle, RefreshCw } from 'lucide-react';
import { getAIEngineStatus, setAIEngineMode } from '../services/api';

export default function AIEngineSelector() {
  const savedMode = (typeof window !== 'undefined' ? localStorage.getItem('mcu_ai_engine_mode') : null) || 'auto';
  const [mode, setMode] = useState(savedMode);
  const [engineStatus, setEngineStatus] = useState(() => ({
    activeProvider: savedMode === 'offline' ? 'ollama' : 'groq',
    isOnline: savedMode !== 'offline',
    modelName: savedMode === 'offline' ? 'qwen3.5:4b' : 'openai/gpt-oss-20b',
    groqAvailable: savedMode !== 'offline',
    ollamaAvailable: savedMode === 'offline'
  }));
  const [loading, setLoading] = useState(false);

  const fetchStatus = async () => {
    try {
      const status = await getAIEngineStatus();
      if (status) {
        setEngineStatus(status);
        const currentSavedMode = localStorage.getItem('mcu_ai_engine_mode') || 'auto';
        if (currentSavedMode !== 'auto' && status.engineMode && status.engineMode !== currentSavedMode) {
          setAIEngineMode(currentSavedMode).catch(() => {});
        }
      }
    } catch (err) {
      console.warn('Could not fetch AI Engine status:', err);
    }
  };

  useEffect(() => {
    const initAndSync = async () => {
      const saved = localStorage.getItem('mcu_ai_engine_mode') || 'auto';
      if (saved !== 'auto') {
        try {
          await setAIEngineMode(saved);
        } catch (e) {}
      }
      await fetchStatus();
    };
    initAndSync();
    const interval = setInterval(fetchStatus, 8000);
    return () => clearInterval(interval);
  }, []);

  const handleModeChange = async (newMode) => {
    setMode(newMode);
    localStorage.setItem('mcu_ai_engine_mode', newMode);
    setLoading(true);
    try {
      const updated = await setAIEngineMode(newMode);
      if (updated) {
        setEngineStatus(updated);
      }
    } catch (err) {
      console.warn('Failed to set AI Engine mode:', err);
    } finally {
      setLoading(false);
      fetchStatus();
    }
  };

  // Determine provider visual attributes - strictly respects user's mode choice
  const getProviderBadge = () => {
    if (mode === 'offline') {
      if (engineStatus.ollamaAvailable || engineStatus.activeProvider === 'ollama') {
        return {
          label: 'Local AI (Ollama)',
          sub: engineStatus.modelName || 'qwen3.5:4b',
          color: 'var(--c-violet)',
          bgColor: 'rgba(168, 85, 247, 0.15)',
          icon: <HardDrive size={14} color="var(--c-violet)" />
        };
      }
      return {
        label: 'Rule Engine',
        sub: 'Deterministic Fallback',
        color: 'var(--c-amber)',
        bgColor: 'rgba(245, 158, 11, 0.15)',
        icon: <Zap size={14} color="var(--c-amber)" />
      };
    }
    if (mode === 'online') {
      if (engineStatus.groqAvailable || engineStatus.activeProvider === 'groq') {
        return {
          label: 'Online (Groq)',
          sub: engineStatus.modelName || 'openai/gpt-oss-20b',
          color: 'var(--c-green)',
          bgColor: 'rgba(34, 197, 94, 0.15)',
          icon: <Cloud size={14} color="var(--c-green)" />
        };
      }
      return {
        label: 'Rule Engine',
        sub: 'Deterministic Fallback',
        color: 'var(--c-amber)',
        bgColor: 'rgba(245, 158, 11, 0.15)',
        icon: <Zap size={14} color="var(--c-amber)" />
      };
    }
    // mode === 'auto'
    if (engineStatus.activeProvider === 'groq' && engineStatus.groqAvailable) {
      return {
        label: 'Online (Groq)',
        sub: engineStatus.modelName || 'openai/gpt-oss-20b',
        color: 'var(--c-green)',
        bgColor: 'rgba(34, 197, 94, 0.15)',
        icon: <Cloud size={14} color="var(--c-green)" />
      };
    }
    if (engineStatus.activeProvider === 'ollama' && engineStatus.ollamaAvailable) {
      return {
        label: 'Local AI (Ollama)',
        sub: engineStatus.modelName || 'qwen3.5:4b',
        color: 'var(--c-violet)',
        bgColor: 'rgba(168, 85, 247, 0.15)',
        icon: <HardDrive size={14} color="var(--c-violet)" />
      };
    }
    return {
      label: 'Rule Engine',
      sub: 'Deterministic Fallback',
      color: 'var(--c-amber)',
      bgColor: 'rgba(245, 158, 11, 0.15)',
      icon: <Zap size={14} color="var(--c-amber)" />
    };
  };

  const badge = getProviderBadge();

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      gap: '0.75rem',
      background: 'var(--bg-secondary)',
      padding: '0.4rem 0.85rem',
      borderRadius: 'var(--radius-md)',
      border: '1px solid var(--border-color)',
      boxShadow: '0 2px 4px rgba(14, 22, 38, 0.023)'
    }}>
      {/* Icon and Label */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
        <Cpu size={18} color="var(--accent-color)" />
        <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)', whiteSpace: 'nowrap' }}>
          AI:
        </span>
      </div>

      {/* Mode Selector Dropdown */}
      <select
        value={mode}
        onChange={(e) => handleModeChange(e.target.value)}
        disabled={loading}
        style={{
          padding: '0.35rem 0.6rem',
          borderRadius: '6px',
          background: 'var(--bg-primary)',
          color: 'var(--text-primary)',
          border: '1px solid var(--border-color)',
          fontSize: '0.85rem',
          fontWeight: 500,
          cursor: 'pointer',
          outline: 'none'
        }}
      >
        <option value="auto">Auto</option>
        <option value="online">Online only</option>
        <option value="offline">Offline only</option>
      </select>

      {/* Active Engine Live Badge */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '0.4rem',
        padding: '0.3rem 0.6rem',
        borderRadius: '6px',
        backgroundColor: badge.bgColor,
        border: `1px solid ${badge.color}40`,
        fontSize: '0.78rem',
        fontWeight: 600,
        color: badge.color,
        whiteSpace: 'nowrap'
      }}>
        {loading ? (
          <RefreshCw size={14} className="spin" style={{ animation: 'spin 1s linear infinite' }} />
        ) : (
          badge.icon
        )}
        <span>{badge.label}</span>
        <span style={{ opacity: 0.75, fontSize: '0.72rem', fontWeight: 400 }}>({badge.sub})</span>
      </div>
    </div>
  );
}
