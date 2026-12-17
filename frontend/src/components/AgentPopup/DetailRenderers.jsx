import React from 'react';

import { generateReport } from '../../services/api';

import { FileCode, CheckCircle2, AlertCircle, Clock, Search, Cpu, ListChecks, Network, ShieldAlert } from 'lucide-react';



/* 1. BSP Analysis */

export const FullBSP = (d) => (

  <div className="detail-full">

    <h4>Files Parsed</h4>

    <div className="detail-card-grid">

      {d.files_parsed?.map(f => (

        <div key={f} className="detail-card" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>

          <FileCode size={18} color="var(--accent-color)" />

          <span className="preview-mono">{f}</span>

        </div>

      ))}

    </div>

    <h4 style={{ marginTop: '1.5rem' }}>Extracted Features</h4>

    <div className="detail-table-wrapper">

      <table className="detail-table">

        <thead>

          <tr>

            <th>ID</th>

            <th>Name</th>

            <th>Category</th>

            <th>Risk Level</th>

          </tr>

        </thead>

        <tbody>

          {d.features?.map(f => (

            <tr key={f.id}>

              <td className="preview-mono">{f.id}</td>

              <td>{f.name}</td>

              <td style={{ textTransform: 'capitalize' }}>{f.category}</td>

              <td>

                <span className={`badge badge-${f.risk_level === 'high' ? 'danger' : 'warning'}`}>

                  {f.risk_level}

                </span>

              </td>

            </tr>

          ))}

          {(!d.features || d.features.length === 0) && (

            <tr><td colSpan="4" style={{ textAlign: 'center' }}>No features detected.</td></tr>

          )}

        </tbody>

      </table>

    </div>

  </div>

);



/* 2. Requirement Mapping */

export const FullRequirements = (d) => (

  <div className="detail-full">

    <h4>Requirements</h4>

    <div className="detail-list">

      {d.requirements?.map(r => (

        <div key={r.id} className="detail-list-item">

          <div className="detail-list-header">

            <span className="preview-mono" style={{ color: 'var(--accent-color)' }}>{r.id}</span>

            <span className="badge badge-primary">{r.category}</span>

          </div>

          <div className="detail-list-title">{r.name}</div>

          <div className="detail-list-body">

            <strong>Acceptance:</strong> {r.acceptance_criteria || 'None specified'}

          </div>

        </div>

      ))}

    </div>

  </div>

);



export const formatTestId = (id, idx) => {

  if (!id) return `TC-${String((idx || 0) + 1).padStart(3, '0')}`;

  if (/^TC-[0-9a-f]{6,16}$/i.test(id) || /^[0-9a-f]{6,16}$/i.test(id)) {

    return `TC-${String((idx || 0) + 1).padStart(3, '0')}`;

  }

  return id;

};



/* 3. Test Generation */

export const FullTestGen = (d) => (

  <div className="detail-full">

    <h4>Generated Test Cases ({d.total || 0})</h4>

    <div className="detail-table-wrapper">

      <table className="detail-table">

        <thead>

          <tr>

            <th>ID</th>

            <th>Name</th>

            <th>Stimulus</th>

            <th>Expected</th>

            <th>Timeout</th>

          </tr>

        </thead>

        <tbody>

          {d.test_cases?.map((tc, idx) => (

            <tr key={tc.id || idx}>

              <td className="preview-mono">{formatTestId(tc.id, idx)}</td>

              <td>{tc.name}</td>

              <td className="preview-mono">{tc.stimulus}</td>

              <td className="preview-mono">{tc.expected_response}</td>

              <td>{tc.timeout_ms}ms</td>

            </tr>

          ))}

          {(!d.test_cases || d.test_cases.length === 0) && (

            <tr><td colSpan="5" style={{ textAlign: 'center' }}>No test cases generated.</td></tr>

          )}

        </tbody>

      </table>

    </div>

  </div>

);



/* 4. Prioritization */

export const FullPrioritization = (d) => (

  <div className="detail-full">

    <h4>Test Execution Schedule</h4>

    <div className="detail-list">

      {d.prioritized?.map((p, idx) => (

        <div key={p.test_id || idx} className="detail-list-item" style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>

          <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--status-blocked)' }}>

            #{p.priority_rank || (idx + 1)}

          </div>

          <div>

            <div className="preview-mono" style={{ color: 'var(--accent-color)' }}>{formatTestId(p.test_id, idx)}</div>

            <div className="detail-list-body">{p.reason}</div>

          </div>

        </div>

      ))}

    </div>

  </div>

);



/* 5. Scheduler */

export const FullScheduler = (d) => (

  <div className="detail-full">

    <div className="detail-stat-grid">

      <div className="detail-stat-block">

        <div className="stat-label">Progress</div>

        <div className="stat-value">{d.completed || 0} / {d.total || 0}</div>

      </div>

      <div className="detail-stat-block">

        <div className="stat-label">Remaining Time</div>

        <div className="stat-value">{d.estimated_remaining_s || 0}s</div>

      </div>

    </div>

    {d.total > 0 && (

      <div className="preview-progress-bar" style={{ marginTop: '1rem', height: '8px', background: 'var(--border-color)', borderRadius: '4px', overflow: 'hidden' }}>

        <div

          className="preview-progress-fill preview-progress-green"

          style={{ width: `${Math.min(100, Math.round(((d.completed || 0) / d.total) * 100))}%`, height: '100%', background: 'var(--status-pass)', transition: 'width 0.3s ease' }}

        />

      </div>

    )}

    {d.completed > 0 && d.completed === d.total && (

      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(34, 197, 94, 0.1)', borderColor: 'var(--c-green)', color: 'var(--status-pass)' }}>

        <strong>Status:</strong> Execution Schedule Complete ({d.completed} of {d.total} tests executed)

      </div>

    )}

    {d.current_test_name && (

      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(59, 130, 246, 0.1)', borderColor: 'var(--c-blue)' }}>

        <strong>Currently Running:</strong> <span className="preview-mono">{d.current_test_name}</span>

      </div>

    )}

  </div>

);



/* 6. Executor */

export const FullExecutor = (d) => {

  const isComplete = d.status === 'complete' || d.tests_executed > 0;

  return (

    <div className="detail-full">

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>

        <h4 style={{ margin: 0 }}>Live Executor Console</h4>

        {isComplete && (

          <span className="badge badge-primary" style={{ background: 'rgba(34, 197, 94, 0.15)', color: 'var(--status-pass)', border: '1px solid var(--status-pass)' }}>

            {d.tests_executed || 'All'} Tests Executed

          </span>

        )}

      </div>

      <div className="detail-console-log">

        <div className="console-row"><span style={{ color: 'var(--text-secondary)' }}>Test:</span> {d.current_test_name || (isComplete ? 'All Test Cases Completed' : 'Idle')}</div>

        {d.stimulus_sent && <div className="console-row" style={{ color: 'var(--c-blue)' }}>TX &gt; {d.stimulus_sent}</div>}

        {d.response_received && <div className="console-row" style={{ color: 'var(--c-green)' }}>RX &lt; {d.response_received}</div>}

        {d.rtt_ms != null && d.rtt_ms > 0 && <div className="console-row" style={{ color: 'var(--status-blocked)' }}>[RTT: {d.rtt_ms}ms]</div>}

        {isComplete && !d.stimulus_sent && (

          <div className="console-row" style={{ color: 'var(--c-green)' }}>Hardware test run finished. All telemetry packets captured and passed to Evaluation stage.</div>

        )}

      </div>

    </div>

  );

};



/* 7. Driver Interface */

export const FullDriver = (d) => (

  <div className="detail-full">

    <h4>Hardware Configuration</h4>

    <div className="detail-card-grid">

      <div className="detail-card">

        <div className="stat-label">Port</div>

        <div className="stat-value">{d.port || '—'}</div>

      </div>

      <div className="detail-card">

        <div className="stat-label">Baud Rate</div>

        <div className="stat-value">{d.baud || '—'}</div>

      </div>

      <div className="detail-card">

        <div className="stat-label">Config</div>

        <div className="stat-value">{d.data_bits || 8}{d.parity || 'N'}{d.stop_bits || 1}</div>

      </div>

    </div>

    

    <h4 style={{ marginTop: '1.5rem' }}>Error Counters</h4>

    <div className="detail-stat-grid">

      <div className="detail-stat-block" style={{ borderColor: d.framing_errors > 0 ? 'var(--status-fail)' : 'inherit' }}>

        <div className="stat-label">Framing Errors</div>

        <div className="stat-value" style={{ color: d.framing_errors > 0 ? 'var(--status-fail)' : 'inherit' }}>

          {d.framing_errors || 0}

        </div>

      </div>

      <div className="detail-stat-block" style={{ borderColor: d.parity_errors > 0 ? 'var(--status-fail)' : 'inherit' }}>

        <div className="stat-label">Parity Errors</div>

        <div className="stat-value" style={{ color: d.parity_errors > 0 ? 'var(--status-fail)' : 'inherit' }}>

          {d.parity_errors || 0}

        </div>

      </div>

    </div>

  </div>

);



/* 8. Monitor */

export const FullMonitor = (d) => (

  <div className="detail-full">

    <h4>Data Collection Stats</h4>

    <div className="detail-stat-grid">

      <div className="detail-stat-block">

        <div className="stat-label">Logs Captured</div>

        <div className="stat-value">{d.logs_captured || 0}</div>

      </div>

      <div className="detail-stat-block">

        <div className="stat-label">Bytes Sent (TX)</div>

        <div className="stat-value">{d.total_bytes_sent || 0}</div>

      </div>

      <div className="detail-stat-block">

        <div className="stat-label">Bytes Received (RX)</div>

        <div className="stat-value">{d.total_bytes_received || 0}</div>

      </div>

      <div className="detail-stat-block">

        <div className="stat-label">Last RTT</div>

        <div className="stat-value">{d.last_rtt_ms || 0}ms</div>

      </div>

    </div>

  </div>

);



/* 9. Output Analysis */

export const FullOutputAnalysis = (d) => (

  <div className="detail-full">

    <h4>{d.test_name || 'Analysis Output'}</h4>

    

    <div style={{ marginTop: '1rem' }}>

      <strong>Raw Output:</strong>

      <div className="detail-console-log" style={{ minHeight: '60px' }}>

        {d.raw_output || 'No output'}

      </div>

    </div>

    

    <div style={{ marginTop: '1rem' }}>

      <strong>AI Interpretation:</strong>

      <div className="detail-card" style={{ marginTop: '0.5rem', background: 'var(--bg-tertiary)' }}>

        {d.ai_interpretation || 'Pending...'}

      </div>

    </div>

  </div>

);



/* 10. Expected vs Actual */

export const FullExpectedActual = (d) => (

  <div className="detail-full">

    <h4>Pattern Matching</h4>

    <div className="detail-card" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>

      {d.match ? <CheckCircle2 color="var(--status-pass)" /> : <AlertCircle color="var(--status-fail)" />}

      <span style={{ fontSize: '1.1rem', fontWeight: 600 }}>

        {d.match ? 'Perfect Match' : 'Mismatch Detected'}

      </span>

    </div>

    

    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>

      <strong>Expected:</strong>

      <div className="preview-mono" style={{ padding: '0.5rem', background: 'rgba(34, 197, 94, 0.1)', border: '1px solid var(--status-pass)', borderRadius: '4px' }}>

        {d.expected || '—'}

      </div>

      

      <strong>Actual:</strong>

      <div className="preview-mono" style={{ padding: '0.5rem', background: d.match ? 'rgba(34, 197, 94, 0.1)' : 'rgba(239, 68, 68, 0.1)', border: `1px solid ${d.match ? 'var(--status-pass)' : 'var(--status-fail)'}`, borderRadius: '4px' }}>

        {d.actual || '—'}

      </div>

    </div>

  </div>

);



/* 11. Anomaly Detection */

export const FullAnomaly = (d) => (

  <div className="detail-full">

    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>

      <h4>Detected Anomalies</h4>

      {d.health_score != null && (

        <span className="badge badge-primary">Health: {Math.round(d.health_score * 100)}%</span>

      )}

    </div>

    

    {(!d.anomalies || d.anomalies.length === 0) ? (

      <div className="detail-card" style={{ textAlign: 'center', color: 'var(--status-pass)' }}>

        <CheckCircle2 size={32} style={{ margin: '0 auto 0.5rem auto', display: 'block' }} />

        No anomalies detected across time-series metrics.

      </div>

    ) : (

      <div className="detail-list">

        {d.anomalies.map((a, i) => (

          <div key={i} className="detail-list-item" style={{ borderLeft: '4px solid var(--status-blocked)' }}>

            <div className="detail-list-header">

              <span style={{ fontWeight: 600, color: 'var(--status-blocked)' }}>{a.metric}</span>

              <span className="preview-mono" style={{ fontSize: '0.75rem' }}>Value: {a.value}</span>

            </div>

            <div className="detail-list-body">{a.explanation}</div>

            {a.possible_causes && (

              <div style={{ marginTop: '0.5rem', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>

                <strong>Possible Causes:</strong> {a.possible_causes.join(', ')}

              </div>

            )}

          </div>

        ))}

      </div>

    )}

  </div>

);



/* 12. Coverage Analysis */

export const FullCoverage = (d) => (

  <div className="detail-full">

    <h4>Coverage Metrics</h4>

    <div className="detail-stat-grid">

      <div className="detail-stat-block">

        <div className="stat-label">Test Coverage</div>

        <div className="stat-value" style={{ color: 'var(--status-pass)' }}>{d.coverage_pct || 0}%</div>

        <div className="progress-bar-bg" style={{ marginTop: '0.5rem', height: '6px', background: 'var(--border-color)', borderRadius: '3px' }}>

          <div style={{ height: '100%', width: `${d.coverage_pct || 0}%`, background: 'var(--status-pass)', borderRadius: '3px' }} />

        </div>

      </div>

      <div className="detail-stat-block">

        <div className="stat-label">Requirement Coverage</div>

        <div className="stat-value" style={{ color: 'var(--accent-color)' }}>{d.requirement_coverage || 0}%</div>

        <div className="progress-bar-bg" style={{ marginTop: '0.5rem', height: '6px', background: 'var(--border-color)', borderRadius: '3px' }}>

          <div style={{ height: '100%', width: `${d.requirement_coverage || 0}%`, background: 'var(--accent-color)', borderRadius: '3px' }} />

        </div>

      </div>

    </div>

  </div>

);



/* 13. Pass/Fail Status */

export const FullPassFail = (d) => (

  <div className="detail-full">

    <h4>Validation Status</h4>

    <div className="detail-stat-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>

      <div className="detail-stat-block" style={{ background: 'rgba(34, 197, 94, 0.1)', borderColor: 'var(--status-pass)' }}>

        <div className="stat-label" style={{ color: 'var(--status-pass)' }}>Passed</div>

        <div className="stat-value" style={{ color: 'var(--status-pass)' }}>{d.pass_count || 0}</div>

      </div>

      <div className="detail-stat-block" style={{ background: 'rgba(239, 68, 68, 0.1)', borderColor: 'var(--status-fail)' }}>

        <div className="stat-label" style={{ color: 'var(--status-fail)' }}>Failed</div>

        <div className="stat-value" style={{ color: 'var(--status-fail)' }}>{d.fail_count || 0}</div>

      </div>

      <div className="detail-stat-block" style={{ background: 'rgba(245, 158, 11, 0.1)', borderColor: 'var(--status-blocked)' }}>

        <div className="stat-label" style={{ color: 'var(--status-blocked)' }}>Blocked</div>

        <div className="stat-value" style={{ color: 'var(--status-blocked)' }}>{d.blocked_count || 0}</div>

      </div>

    </div>

    <div className="detail-card" style={{ marginTop: '1rem', textAlign: 'center' }}>

      <span style={{ fontSize: '1.2rem', fontWeight: 600 }}>Overall Pass Rate: {d.pass_rate || 0}%</span>

    </div>

  </div>

);



/* 14. Root Cause Analysis */

export const FullRootCause = (d) => (

  <div className="detail-full">

    <h4>Why It Failed</h4>

    {!d.root_cause && d.message ? (

      <div className="detail-card" style={{ textAlign: 'center', color: 'var(--status-pass)' }}>

        <CheckCircle2 size={32} style={{ margin: '0 auto 0.5rem auto', display: 'block' }} />

        {d.message}

      </div>

    ) : d.root_cause ? (

      <div className="detail-card" style={{ borderLeft: '4px solid var(--status-fail)' }}>

        <h5 style={{ marginTop: 0, color: 'var(--status-fail)' }}>Identified Cause</h5>

        <p>{d.root_cause}</p>

        

        {d.confidence != null && (

          <div style={{ marginTop: '1rem' }}>

            <strong>AI Confidence:</strong> {Math.round(d.confidence * 100)}%

          </div>

        )}

        

        {d.suggested_fix && (

          <div style={{ marginTop: '1rem', padding: '0.75rem', background: 'var(--bg-secondary)', borderRadius: '4px' }}>

            <strong>Suggested Fix:</strong>

            <p style={{ margin: '0.25rem 0 0 0' }}>{d.suggested_fix}</p>

          </div>

        )}

      </div>

    ) : (

      <div className="detail-card">No failure data available yet.</div>

    )}

  </div>

);



/* 15. Validation Summary */

export const FullSummary = (d) => (

  <div className="detail-full">

    <h4>Feature Status Matrix</h4>

    <div className="detail-list">

      {d.feature_statuses?.map((fs, i) => (

        <div key={i} className="detail-list-item" style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>

          <div>

            {fs.status === 'validated' ? <CheckCircle2 color="var(--status-pass)" /> : 

             fs.status === 'partial' ? <AlertCircle color="var(--status-blocked)" /> : 

             fs.status === 'blocked' ? <ShieldAlert color="var(--status-fail)" /> : 

             <Clock color="var(--text-secondary)" />}

          </div>

          <div>

            <div style={{ fontWeight: 600 }}>{fs.name}</div>

            <div className="detail-list-body" style={{ marginTop: '0.1rem' }}>{fs.detail}</div>

          </div>

        </div>

      ))}

      {(!d.feature_statuses || d.feature_statuses.length === 0) && (

        <div className="detail-card">Waiting for validation to complete...</div>

      )}

    </div>

  </div>

);



/* 16. Report */

export const FullReport = (d) => (

  <div className="detail-full">

    <h4>Report Generation</h4>

    {d.ready ? (

      <div className="detail-card" style={{ textAlign: 'center' }}>

        <CheckCircle2 size={48} color="var(--status-pass)" style={{ margin: '0 auto 1rem auto' }} />

        <h3 style={{ margin: 0 }}>Final Report is Ready</h3>

        <p style={{ color: 'var(--text-secondary)' }}>Generated at {d.timestamp}</p>

        <p className="preview-mono" style={{ fontSize: '0.8rem' }}>Run ID: {d.run_id}</p>

        <button className="btn btn-primary" style={{ marginTop: '1rem' }} onClick={() => generateReport()}>

          Download PDF / Print Report

        </button>

      </div>

    ) : (

      <div className="detail-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>

        <Clock size={32} style={{ margin: '0 auto 0.5rem auto' }} />

        Report generation pending...

      </div>

    )}

  </div>

);

