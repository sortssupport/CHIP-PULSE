import React, { useEffect, useState } from 'react';
import { Sparkles, X, Minus } from 'lucide-react';
import AIAnalysisPanel from './AIAnalysisPanel';
import { getAgents } from '../services/api';

export const openAIHelp = () => window.dispatchEvent(new CustomEvent('cp-open-ai'));

/**
 * Floating AI Help: a corner button that opens the AI panel in a window.
 * The panel stays mounted so the chat and analysis survive closing it.
 */
export default function AIHelpLauncher() {
  const [open, setOpen] = useState(false);
  const [problems, setProblems] = useState(0);

  useEffect(() => {
    const show = () => setOpen(true);
    const esc = (e) => { if (e.key === 'Escape') setOpen(false); };
    window.addEventListener('cp-open-ai', show);
    window.addEventListener('mcu-diagnose-error', show);
    window.addEventListener('keydown', esc);
    return () => {
      window.removeEventListener('cp-open-ai', show);
      window.removeEventListener('mcu-diagnose-error', show);
      window.removeEventListener('keydown', esc);
    };
  }, []);

  // Problem count for the badge (shared cached request, no extra load)
  useEffect(() => {
    let alive = true;
    const load = () => getAgents().then((a) => {
      if (alive) setProblems(a.reduce((s, x) => s + (x.fail || 0), 0));
    }).catch(() => {});
    load();
    const id = setInterval(load, 8000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  return (
    <>
      <div id="section-ai" className={`cp-ai-window ${open ? 'open' : ''}`} role="dialog" aria-label="AI Help" aria-hidden={!open}>
        <div className="cp-ai-head">
          <span className="cp-ai-head-icon"><Sparkles size={16} /></span>
          <div className="cp-ai-head-text">
            <b>AI Help</b>
            <span>Ask why a test failed and how to fix it</span>
          </div>
          <button className="cp-ai-head-btn" onClick={() => setOpen(false)} title="Minimise"><Minus size={16} /></button>
          <button className="cp-ai-head-btn" onClick={() => setOpen(false)} title="Close (Esc)"><X size={16} /></button>
        </div>
        <div className="cp-ai-body">
          <AIAnalysisPanel />
        </div>
      </div>

      <button
        className={`cp-ai-fab ${open ? 'is-open' : ''} ${problems ? 'has-problems' : ''}`}
        onClick={() => setOpen((o) => !o)}
        title={open ? 'Close AI Help' : 'Open AI Help'}
        aria-expanded={open}
      >
        <span className="cp-ai-fab-ring" />
        <span className="cp-ai-fab-icon">{open ? <X size={22} /> : <Sparkles size={22} />}</span>
        <span className="cp-ai-fab-label">{open ? 'Close' : 'AI Help'}</span>
        {problems > 0 && !open && <span className="cp-ai-fab-badge">{problems}</span>}
      </button>
    </>
  );
}
