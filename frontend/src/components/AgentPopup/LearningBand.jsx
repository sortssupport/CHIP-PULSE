import React, { useEffect, useState, useCallback } from 'react';
import { Lightbulb, ArrowUpRight, CheckCircle2, X, Trash2, RefreshCw, Shield } from 'lucide-react';

export default function LearningBand({ apiBase = 'http://127.0.0.1:8000/api/uart' }) {
  const [showModal, setShowModal] = useState(false);
  const [suggestions, setSuggestions] = useState([]);
  const [promotedRules, setPromotedRules] = useState([]);
  const [analyzedRuns, setAnalyzedRuns] = useState(0);
  const [loading, setLoading] = useState(false);
  const [promotingId, setPromotingId] = useState(null);
  const [statusMsg, setStatusMsg] = useState('');

  const fetchLearningState = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${apiBase}/learning/suggestions`, { signal: AbortSignal.timeout(3000) });
      if (res.ok) {
        const data = await res.json();
        setSuggestions(Array.isArray(data.suggestions) ? data.suggestions : []);
        setPromotedRules(Array.isArray(data.promoted_rules) ? data.promoted_rules : []);
        setAnalyzedRuns(Number(data.analyzed_runs || 0));
      }
    } catch {
      // Agent offline
    } finally {
      setLoading(false);
    }
  }, [apiBase]);

  useEffect(() => {
    fetchLearningState();
    const timer = setInterval(fetchLearningState, 12000);
    return () => clearInterval(timer);
  }, [fetchLearningState]);

  const handleOpenModal = () => {
    setShowModal(true);
    setStatusMsg('');
    fetchLearningState();
  };

  const handlePromoteOne = async (sug) => {
    setPromotingId(sug.id);
    setStatusMsg('');
    try {
      const res = await fetch(`${apiBase}/learning/promote`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          suggestion_id: sug.id,
          name: sug.name,
          pattern: sug.pattern,
          description: sug.description,
          confidence: sug.confidence,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setStatusMsg(data.message || `Promoted ${sug.name} to SQLite rules.`);
        window.dispatchEvent(new Event('mcu-learning-updated'));
        await fetchLearningState();
      } else {
        const err = await res.json().catch(() => ({}));
        setStatusMsg(`Failed to promote rule: ${err.detail || res.statusText}`);
      }
    } catch (e) {
      setStatusMsg(`Error: ${e.message}`);
    } finally {
      setPromotingId(null);
    }
  };

  const handlePromoteAll = async () => {
    for (const sug of suggestions) {
      await handlePromoteOne(sug);
    }
  };

  const handleDeleteRule = async (ruleId) => {
    try {
      const res = await fetch(`${apiBase}/learning/rules/${encodeURIComponent(ruleId)}`, { method: 'DELETE' });
      if (res.ok) {
        window.dispatchEvent(new Event('mcu-learning-updated'));
        await fetchLearningState();
      }
    } catch {
      // ignore
    }
  };

  const sugCount = suggestions.length;
  const activeCount = promotedRules.length;

  return (
    <>
      <div className="learning-band">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{ background: 'rgba(245, 158, 11, 0.2)', padding: '0.5rem', borderRadius: '50%' }}>
            <Lightbulb size={20} color="var(--status-blocked)" />
          </div>
          <div>
            <h4 style={{ fontWeight: 600, margin: 0 }}>Continuous Learning &amp; Improvement</h4>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
              {analyzedRuns > 0
                ? `Mined ${analyzedRuns} persisted SQLite run(s) • ${activeCount} promoted rule(s) enforced`
                : 'Mining SQLite test history for failure clusters and P95 latency regressions.'}
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <span style={{ fontSize: '0.85rem', color: sugCount > 0 ? 'var(--status-blocked)' : 'var(--text-secondary)' }}>
            {sugCount > 0
              ? `${sugCount} Learned Heuristic${sugCount === 1 ? '' : 's'} Available`
              : activeCount > 0
                ? `${activeCount} Active SQLite Rule${activeCount === 1 ? '' : 's'}`
                : 'No Pending Heuristics'}
          </span>
          <button
            className="btn btn-secondary"
            onClick={handleOpenModal}
            style={{ padding: '0.25rem 0.75rem' }}
          >
            Review &amp; Promote <ArrowUpRight size={16} />
          </button>
        </div>
      </div>

      {showModal && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(0,0,0,0.6)',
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
            maxWidth: '640px',
            maxHeight: '85vh',
            overflowY: 'auto',
            width: '100%',
            boxShadow: '0 20px 25px -5px rgba(0,0,0,0.5)'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Lightbulb size={18} color="#f59e0b" /> Live SQLite Heuristic Mining ({analyzedRuns} runs inspected)
              </h3>
              <div style={{ display: 'flex', gap: '0.4rem' }}>
                <button className="btn btn-secondary" style={{ padding: '0.2rem 0.5rem' }} onClick={fetchLearningState} title="Re-mine SQLite runs">
                  <RefreshCw size={15} className={loading ? 'spin' : ''} />
                </button>
                <button className="btn btn-secondary" style={{ padding: '0.2rem 0.5rem' }} onClick={() => setShowModal(false)}>
                  <X size={16} />
                </button>
              </div>
            </div>

            {statusMsg && (
              <div style={{ marginBottom: '0.75rem', padding: '0.5rem 0.75rem', borderRadius: '6px', background: 'rgba(34, 197, 94, 0.12)', border: '1px solid rgba(34, 197, 94, 0.3)', color: '#4ade80', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <CheckCircle2 size={15} /> {statusMsg}
              </div>
            )}

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', fontSize: '0.84rem' }}>
              {suggestions.length === 0 ? (
                <div style={{ background: 'var(--bg-primary)', padding: '0.9rem', borderRadius: '8px', border: '1px solid var(--border-color)', color: 'var(--text-secondary)' }}>
                  No unpromoted failure clusters or RTT anomalies found yet in SQLite history. Run pipelines to collect real telemetry observations.
                </div>
              ) : (
                suggestions.map((sug) => (
                  <div key={sug.id} style={{ background: 'var(--bg-primary)', padding: '0.8rem', borderRadius: '8px', border: '1px solid var(--border-color)', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontWeight: 600, color: '#3b82f6' }}>{sug.name}</span>
                      <span style={{ fontSize: '0.72rem', color: '#f59e0b', fontFamily: 'monospace' }}>
                        {sug.evidence_count}x • {Math.round((sug.confidence || 0.85) * 100)}% conf
                      </span>
                    </div>
                    <div style={{ color: 'var(--text-secondary)', fontSize: '0.78rem' }}>{sug.description}</div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.2rem' }}>
                      <code style={{ fontSize: '0.72rem', color: '#94a3b8' }}>Rule: {sug.pattern}</code>
                      <button
                        className="btn btn-primary"
                        style={{ padding: '0.2rem 0.65rem', fontSize: '0.75rem' }}
                        onClick={() => handlePromoteOne(sug)}
                        disabled={promotingId === sug.id}
                      >
                        {promotingId === sug.id ? 'Promoting...' : 'Promote Rule'}
                      </button>
                    </div>
                  </div>
                ))
              )}

              {promotedRules.length > 0 && (
                <div style={{ marginTop: '0.75rem' }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 600, color: '#10b981', marginBottom: '0.4rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                    <Shield size={14} /> Active Enforced SQLite Rules ({promotedRules.length})
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    {promotedRules.map((rule) => (
                      <div key={rule.id} style={{ background: 'rgba(16,185,129,0.06)', padding: '0.55rem 0.75rem', borderRadius: '6px', border: '1px solid rgba(16,185,129,0.25)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
                        <div>
                          <div style={{ fontWeight: 600, fontSize: '0.8rem', color: 'var(--text-primary)' }}>{rule.name}</div>
                          <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{rule.pattern}</div>
                        </div>
                        <button
                          className="btn btn-secondary"
                          style={{ padding: '0.2rem 0.45rem', color: '#f87171' }}
                          onClick={() => handleDeleteRule(rule.id)}
                          title="Delete promoted rule"
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div style={{ marginTop: '1.25rem', display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button className="btn btn-secondary" onClick={() => setShowModal(false)}>Close</button>
              {suggestions.length > 0 && (
                <button className="btn btn-primary" onClick={handlePromoteAll} disabled={Boolean(promotingId)}>
                  Promote All ({suggestions.length})
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
