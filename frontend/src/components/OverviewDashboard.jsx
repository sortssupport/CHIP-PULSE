import React, { useEffect, useState } from 'react';
import { getDashboardSummary } from '../services/api';
import { Layers, CheckCircle, XCircle, AlertTriangle } from 'lucide-react';

export default function OverviewDashboard() {
  const [data, setData] = useState(null);

  useEffect(() => {
    const refresh = () => getDashboardSummary().then(setData);
    refresh();
    const interval = setInterval(refresh, 2000);

    const handleUpdate = () => refresh();
    window.addEventListener('mcu-agent-stats-updated', handleUpdate);

    return () => {
      clearInterval(interval);
      window.removeEventListener('mcu-agent-stats-updated', handleUpdate);
    };
  }, []);

  if (!data) return <div className="panel">Loading overview...</div>;

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.75rem', height: '100%' }}>
      <div className="panel" style={{ padding: '0.75rem 1rem', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: 'var(--text-secondary)', fontSize: '0.78rem', fontWeight: 500 }}>
          <span>Total Tests</span>
          <Layers size={16} color="var(--accent-color)" />
        </div>
        <span style={{ fontSize: '1.5rem', fontWeight: 'bold', color: 'var(--text-primary)', margin: '0.2rem 0' }}>{data.totalTests}</span>
        <div style={{ fontSize: '0.75rem', color: 'var(--status-pass)', fontWeight: 500 }}>{data.passRate}% Pass Rate</div>
      </div>

      <div className="panel" style={{ padding: '0.75rem 1rem', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: 'var(--text-secondary)', fontSize: '0.78rem', fontWeight: 500 }}>
          <span>Passed</span>
          <CheckCircle size={16} color="var(--status-pass)" />
        </div>
        <span style={{ fontSize: '1.5rem', fontWeight: 'bold', color: 'var(--status-pass)', margin: '0.2rem 0' }}>{data.passedTests}</span>
        <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>✓ Successful</div>
      </div>

      <div className="panel" style={{ padding: '0.75rem 1rem', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: 'var(--text-secondary)', fontSize: '0.78rem', fontWeight: 500 }}>
          <span>Failed</span>
          <XCircle size={16} color="var(--status-fail)" />
        </div>
        <span style={{ fontSize: '1.5rem', fontWeight: 'bold', color: 'var(--status-fail)', margin: '0.2rem 0' }}>{data.failedTests}</span>
        <div style={{ fontSize: '0.75rem', color: 'var(--status-fail)' }}>⚠️ Needs Review</div>
      </div>

      <div className="panel" style={{ padding: '0.75rem 1rem', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: 'var(--text-secondary)', fontSize: '0.78rem', fontWeight: 500 }}>
          <span>Blocked Tests</span>
          <AlertTriangle size={16} color="var(--status-blocked)" />
        </div>
        <span style={{ fontSize: '1.5rem', fontWeight: 'bold', color: 'var(--status-blocked)', margin: '0.2rem 0' }}>{data.blockedTests}</span>
        <div style={{ fontSize: '0.75rem', color: data.blockedTests > 0 ? 'var(--status-blocked)' : 'var(--status-pass)' }}>
          {data.blockedTests > 0 ? '⚠ Hardware / Link Unmet' : '✓ No Blocked Tests'}
        </div>
      </div>
    </div>
  );
}
