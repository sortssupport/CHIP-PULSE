import React, { useRef, useState } from 'react';
import {
  generateReport, downloadLogs, exportCSV,
  exportJUnitXMLReport, compareBaselineReport
} from '../services/api';
import { FileText, Download, BarChart2, Search, FileDown, CheckCircle2, FileCode, GitCompare } from 'lucide-react';

export default function ReportsLogsPanel() {
  const [feedback, setFeedback] = useState(null);
  const [baselineDiff, setBaselineDiff] = useState(null);
  const baselineInputRef = useRef(null);

  const showNotification = (msg) => {
    setFeedback(msg);
    setTimeout(() => setFeedback(null), 3500);
  };

  const handleReport = async () => {
    showNotification('Generating PDF report...');
    await generateReport();
  };

  const handleLogs = async () => {
    showNotification('Downloading telemetry logs...');
    await downloadLogs();
  };

  const handleCSV = async () => {
    showNotification('Exporting test results CSV...');
    await exportCSV();
  };

  const handleJUnitXML = async () => {
    showNotification('Exporting live JUnit XML...');
    const res = await exportJUnitXMLReport();
    showNotification(`Exported JUnit XML (${res.total} cases, ${res.failures} failures)`);
  };

  const handleBaselineUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const txt = await file.text();
      const parsed = JSON.parse(txt);
      const diff = await compareBaselineReport(parsed);
      setBaselineDiff({ ...diff, fileName: file.name });
      showNotification(`Compared vs ${file.name}: ${diff.regressions.length} regressions, ${diff.fixed.length} fixed`);
    } catch (err) {
      showNotification(`Invalid baseline JSON: ${err.message}`);
    } finally {
      e.target.value = '';
    }
  };

  const handleTrendAnalysis = () => {
    const el = document.getElementById('section-results');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' });
      showNotification('Navigating to Validation Summary & Analytics...');
    }
  };

  const handleAdvancedFailureAnalysis = () => {
    const el = document.getElementById('section-ai');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' });
      showNotification('Opening AI Root Cause & Failure Analysis...');
    }
  };

  return (
    <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', height: '100%', position: 'relative' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <h2 className="panel-title" style={{ fontSize: '0.95rem', margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FileText size={18} color="var(--accent-color)" /> Reports &amp; Analysis
        </h2>
        <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Quick Exports &amp; Insights</span>
      </div>

      {feedback && (
        <div style={{
          position: 'absolute',
          top: '0.5rem',
          right: '0.75rem',
          background: 'rgba(34, 197, 94, 0.15)',
          border: '1px solid #22c55e',
          color: '#4ade80',
          padding: '0.2rem 0.6rem',
          borderRadius: '4px',
          fontSize: '0.72rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.35rem',
          zIndex: 10
        }}>
          <CheckCircle2 size={13} /> {feedback}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.6rem', flex: 1 }}>
        <button 
          className="btn btn-secondary" 
          onClick={handleReport} 
          title="Generate and Print Full Validation Report (PDF)"
          style={{ padding: '0.6rem 0.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.35rem', borderRadius: 'var(--radius-md)' }}
        >
          <FileText size={20} color="var(--accent-color)" />
          <span style={{ fontSize: '0.75rem', textAlign: 'center', fontWeight: 500 }}>Validation Report (PDF)</span>
        </button>
        
        <button 
          className="btn btn-secondary" 
          onClick={handleLogs} 
          title="Download all hardware and agent telemetry logs as .log file"
          style={{ padding: '0.6rem 0.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.35rem', borderRadius: 'var(--radius-md)' }}
        >
          <Download size={20} color="var(--status-running)" />
          <span style={{ fontSize: '0.75rem', textAlign: 'center', fontWeight: 500 }}>Download All Logs</span>
        </button>
        
        <button 
          className="btn btn-secondary" 
          onClick={handleCSV} 
          title="Export complete test execution matrix as CSV"
          style={{ padding: '0.6rem 0.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.35rem', borderRadius: 'var(--radius-md)' }}
        >
          <FileDown size={20} color="var(--status-pass)" />
          <span style={{ fontSize: '0.75rem', textAlign: 'center', fontWeight: 500 }}>Export Results (CSV)</span>
        </button>

        <button 
          className="btn btn-secondary" 
          onClick={handleTrendAnalysis}
          title="View Coverage & Validation Analytics"
          style={{ padding: '0.6rem 0.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.35rem', borderRadius: 'var(--radius-md)' }}
        >
          <BarChart2 size={20} color="var(--status-blocked)" />
          <span style={{ fontSize: '0.75rem', textAlign: 'center', fontWeight: 500 }}>Trend Analysis</span>
        </button>

        <button
          className="btn btn-secondary"
          onClick={handleJUnitXML}
          title="Export standard CI/CD JUnit XML from live agent test runs"
          style={{ padding: '0.6rem 0.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.35rem', borderRadius: 'var(--radius-md)' }}
        >
          <FileCode size={20} color="#38bdf8" />
          <span style={{ fontSize: '0.75rem', textAlign: 'center', fontWeight: 500 }}>Export JUnit XML</span>
        </button>

        <input
          type="file"
          ref={baselineInputRef}
          accept=".json"
          style={{ display: 'none' }}
          onChange={handleBaselineUpload}
        />
        <button
          className="btn btn-secondary"
          onClick={() => baselineInputRef.current?.click()}
          title="Upload a baseline JSON run snapshot to detect regressions vs live runs"
          style={{ padding: '0.6rem 0.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.35rem', borderRadius: 'var(--radius-md)' }}
        >
          <GitCompare size={20} color="#a855f7" />
          <span style={{ fontSize: '0.75rem', textAlign: 'center', fontWeight: 500 }}>Compare Baseline JSON</span>
        </button>
      </div>

      {baselineDiff && (
        <div style={{
          padding: '0.55rem 0.65rem', borderRadius: '6px', background: 'var(--bg-secondary)',
          border: `1px solid ${baselineDiff.regressions.length > 0 ? '#ef4444' : '#22c55e'}`,
          fontSize: '0.74rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontWeight: 700 }}>
            <span>Baseline Diff vs {baselineDiff.fileName}</span>
            <button
              onClick={() => setBaselineDiff(null)}
              style={{ background: 'transparent', border: 'none', color: 'var(--text-secondary)', cursor: 'pointer', fontSize: '0.7rem' }}
            >
              Clear
            </button>
          </div>
          <div style={{ marginTop: '0.25rem', display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
            <span style={{ color: baselineDiff.regressions.length > 0 ? '#f87171' : '#94a3b8' }}>
              Regressions: <strong>{baselineDiff.regressions.length}</strong>
            </span>
            <span style={{ color: '#4ade80' }}>
              Fixed: <strong>{baselineDiff.fixed.length}</strong>
            </span>
            <span style={{ color: '#f59e0b' }}>
              Newly Blocked: <strong>{baselineDiff.newlyBlocked.length}</strong>
            </span>
            <span style={{ color: 'var(--text-secondary)' }}>
              Unchanged Pass: <strong>{baselineDiff.unchangedPass}</strong>
            </span>
          </div>
          {baselineDiff.regressions.length > 0 && (
            <div style={{ marginTop: '0.25rem', color: '#fca5a5', fontFamily: 'monospace', fontSize: '0.68rem' }}>
              {baselineDiff.regressions.slice(0, 4).map((r) => r.key).join(', ')}
            </div>
          )}
        </div>
      )}

      <button 
        className="btn btn-primary" 
        onClick={handleAdvancedFailureAnalysis}
        title="Open Real-time AI Root Cause Analysis and Debugger"
        style={{ width: '100%', padding: '0.5rem', fontSize: '0.8rem', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', marginTop: 'auto' }}
      >
        <Search size={15} /> Advanced Failure Analysis
      </button>
    </div>
  );
}
