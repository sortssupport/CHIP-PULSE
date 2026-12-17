import React, { useEffect, useState } from 'react';
import { getTestResults, getDashboardSummary } from '../services/api';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';
import { PieChart as PieChartIcon, CheckCircle2, XCircle, AlertTriangle, ShieldCheck } from 'lucide-react';

export default function TestResultPanel() {
  const [results, setResults] = useState(null);

  const fetchResults = () => {
    getTestResults().then(setResults);
  };

  useEffect(() => {
    fetchResults();
    const interval = setInterval(fetchResults, 2000);
    window.addEventListener('mcu-agent-stats-updated', fetchResults);
    return () => {
      clearInterval(interval);
      window.removeEventListener('mcu-agent-stats-updated', fetchResults);
    };
  }, []);

  if (!results) return <div className="panel">Loading results...</div>;

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: '1rem', width: '100%', boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 className="panel-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <PieChartIcon size={20} color="var(--accent-color)" /> Validation Summary &amp; Analytics
        </h2>
        <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
          Overall Chip Coverage: <strong style={{ color: '#22c55e' }}>{results.coverage}%</strong>
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1.5rem', alignItems: 'center' }}>
        {/* Chart Column */}
        <div style={{ height: '180px', width: '100%', display: 'flex', justifyContent: 'center' }}>
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={results.chartData}
                cx="50%"
                cy="50%"
                innerRadius={55}
                outerRadius={75}
                paddingAngle={4}
                dataKey="value"
              >
                {results.chartData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip 
                contentStyle={{ backgroundColor: 'var(--bg-tertiary)', border: '1px solid var(--border-color)', borderRadius: '8px', color: '#fff' }}
                itemStyle={{ color: '#fff' }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* Breakdown Badges Column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', justifyContent: 'center' }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem', textAlign: 'center' }}>
            {results.chartData.map(item => (
              <div key={item.name} style={{ background: 'var(--bg-secondary)', padding: '0.6rem 0.4rem', borderRadius: '8px', border: '1px solid var(--border-color)' }}>
                <div style={{ fontSize: '1.35rem', fontWeight: 'bold', color: item.color }}>{item.value}</div>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', fontWeight: 500 }}>{item.name}</div>
              </div>
            ))}
          </div>

          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.3rem', fontSize: '0.8rem' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Functional IP Coverage</span>
              <span style={{ fontWeight: 700, color: 'var(--text-primary)' }}>{results.coverage}%</span>
            </div>
            <div style={{ width: '100%', height: '8px', backgroundColor: 'var(--bg-tertiary)', borderRadius: '4px', overflow: 'hidden' }}>
              <div style={{ width: `${results.coverage}%`, height: '100%', backgroundColor: 'var(--status-pass)', borderRadius: '4px', transition: 'width 0.5s ease' }} />
            </div>
          </div>
        </div>

        {/* Recent Failures or All-Pass Banner */}
        <div style={{ background: 'var(--bg-secondary)', padding: '0.75rem', borderRadius: '8px', border: '1px solid var(--border-color)', minHeight: '120px', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
          <h3 style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 0.5rem 0', fontWeight: 600 }}>
            Recent Failure Watchdog
          </h3>
          {results.recentFailures && results.recentFailures.length > 0 ? (
            <ul style={{ listStyle: 'none', margin: 0, padding: 0, fontSize: '0.8rem', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
              {results.recentFailures.map(fail => (
                <li key={fail.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(239, 68, 68, 0.1)', padding: '0.25rem 0.5rem', borderRadius: '4px' }}>
                  <span style={{ color: 'var(--status-fail)', fontWeight: 700 }}>{fail.id}</span>
                  <span style={{ color: 'var(--text-primary)' }}>{fail.name}</span>
                </li>
              ))}
            </ul>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#22c55e', fontSize: '0.85rem' }}>
              <ShieldCheck size={20} />
              <span>All executed test cases passed with zero critical violations.</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
