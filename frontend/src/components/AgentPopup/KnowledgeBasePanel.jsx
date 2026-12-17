import React, { useState, useEffect } from 'react';
import { Database, FileCode, CheckSquare, Brain } from 'lucide-react';

export default function KnowledgeBasePanel({ apiUrl = "http://127.0.0.1:8000/api/uart/kb/stats" }) {
  const [stats, setStats] = useState({
    test_cases: null,
    past_results: null,
    rules: null
  });
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;
    const fetchStats = async () => {
      try {
        const res = await fetch(apiUrl, { signal: AbortSignal.timeout(2500) });
        if (res.ok && active) {
          const data = await res.json();
          setStats({
            test_cases: Number(data.test_cases ?? 0),
            past_results: Number(data.past_results ?? 0),
            rules: Number(data.rules ?? 0),
          });
          setOffline(false);
        }
      } catch (err) {
        if (active) setOffline(true);
      }
    };

    fetchStats();
    const interval = setInterval(fetchStats, 8000);
    window.addEventListener('mcu-learning-updated', fetchStats);
    return () => {
      active = false;
      clearInterval(interval);
      window.removeEventListener('mcu-learning-updated', fetchStats);
    };
  }, [apiUrl]);

  const fmt = (val) => (val === null || val === undefined ? (offline ? 'Offline' : '...') : val.toLocaleString());

  return (
    <div className="knowledge-base-panel">
      <div style={{ padding: '1rem', borderBottom: '1px solid var(--border-color)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Database size={20} color="var(--accent-color)" />
          <h3 style={{ fontWeight: 600 }}>Knowledge Base</h3>
        </div>
        <span style={{ fontSize: '0.7rem', color: offline ? 'var(--c-red)' : 'var(--c-green)' }}>
          {offline ? 'DB Offline' : 'Live SQLite'}
        </span>
      </div>
      
      <div style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '1rem', flex: 1, overflowY: 'auto' }}>
        <div className="panel" style={{ padding: '1rem', background: 'var(--bg-primary)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
            <FileCode size={16} color="var(--text-secondary)" />
            <span style={{ fontWeight: 500 }}>Test Library</span>
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>{fmt(stats.test_cases)}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Generated Cases</div>
        </div>

        <div className="panel" style={{ padding: '1rem', background: 'var(--bg-primary)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
            <CheckSquare size={16} color="var(--text-secondary)" />
            <span style={{ fontWeight: 500 }}>Past Results</span>
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>{fmt(stats.past_results)}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Historical Runs</div>
        </div>

        <div className="panel" style={{ padding: '1rem', background: 'var(--bg-primary)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
            <Brain size={16} color="var(--text-secondary)" />
            <span style={{ fontWeight: 500 }}>Active Rules</span>
          </div>
          <div style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>{fmt(stats.rules)}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Learned Heuristics</div>
        </div>
      </div>
    </div>
  );
}
