import os

renderers_path = r'frontend/src/components/AgentPopup/DetailRenderers.jsx'
with open(renderers_path, 'r', encoding='utf-8') as f:
    content = f.read()

content_norm = content.replace('\r\n', '\n')

old_part = """/* 5. Scheduler */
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
    {d.current_test_name && (
      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(59, 130, 246, 0.1)', borderColor: '#3b82f6' }}>
        <strong>Currently Running:</strong> <span className="preview-mono">{d.current_test_name}</span>
      </div>
    )}
  </div>
);

/* 6. Executor */
export const FullExecutor = (d) => (
  <div className="detail-full">
    <h4>Live Executor Console</h4>
    <div className="detail-console-log">
      <div className="console-row"><span style={{ color: 'var(--text-secondary)' }}>Test:</span> {d.current_test_name || 'Idle'}</div>
      {d.stimulus_sent && <div className="console-row" style={{ color: '#60a5fa' }}>TX > {d.stimulus_sent}</div>}
      {d.response_received && <div className="console-row" style={{ color: '#34d399' }}>RX < {d.response_received}</div>}
      {d.rtt_ms && <div className="console-row" style={{ color: 'var(--status-blocked)' }}>[RTT: {d.rtt_ms}ms]</div>}
    </div>
  </div>
);"""

new_part = """/* 5. Scheduler */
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
      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(34, 197, 94, 0.1)', borderColor: '#22c55e', color: 'var(--status-pass)' }}>
        <strong>Status:</strong> Execution Schedule Complete ({d.completed} of {d.total} tests executed)
      </div>
    )}
    {d.current_test_name && (
      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(59, 130, 246, 0.1)', borderColor: '#3b82f6' }}>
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
            ✓ {d.tests_executed || 'All'} Tests Executed
          </span>
        )}
      </div>
      <div className="detail-console-log">
        <div className="console-row"><span style={{ color: 'var(--text-secondary)' }}>Test:</span> {d.current_test_name || (isComplete ? 'All Test Cases Completed' : 'Idle')}</div>
        {d.stimulus_sent && <div className="console-row" style={{ color: '#60a5fa' }}>TX &gt; {d.stimulus_sent}</div>}
        {d.response_received && <div className="console-row" style={{ color: '#34d399' }}>RX &lt; {d.response_received}</div>}
        {d.rtt_ms != null && d.rtt_ms > 0 && <div className="console-row" style={{ color: 'var(--status-blocked)' }}>[RTT: {d.rtt_ms}ms]</div>}
        {isComplete && !d.stimulus_sent && (
          <div className="console-row" style={{ color: '#34d399' }}>Hardware test run finished. All telemetry packets captured and passed to Evaluation stage.</div>
        )}
      </div>
    </div>
  );
};"""

# Check for > vs &gt; in old_part
if "TX &gt;" in content_norm:
    old_part = old_part.replace("TX >", "TX &gt;").replace("RX <", "RX &lt;")

if old_part in content_norm:
    content_norm = content_norm.replace(old_part, new_part, 1)
    with open(renderers_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(content_norm.replace('\n', '\r\n'))
    print("SUCCESS: Updated DetailRenderers.jsx")
else:
    print("FAILED: old_part in DetailRenderers not found")

# Now update UARTAgentPopup.jsx to feed live data to DetailModal
popup_path = r'frontend/src/components/AgentPopup/UARTAgentPopup.jsx'
with open(popup_path, 'r', encoding='utf-8') as f:
    pop_content = f.read().replace('\r\n', '\n')

old_modal = """        {/* Detail Modal */}
        {expandedCard && (
          <DetailModal
            title={expandedCard.title}
            accentColor={expandedCard.color}
            data={expandedCard.data}
            renderFull={expandedCard.renderFull}
            onClose={() => setExpandedCard(null)}
          />
        )}"""

new_modal = """        {/* Detail Modal */}
        {expandedCard && (() => {
          // Resolve live data from socketState if available, fallback to snapshot
          let liveData = expandedCard.data;
          for (const stg of ['planning', 'execution', 'evaluation', 'results']) {
            if (socketState[stg]?.[expandedCard.cardId]?.data) {
              liveData = socketState[stg][expandedCard.cardId].data;
              break;
            }
          }
          return (
            <DetailModal
              title={expandedCard.title}
              accentColor={expandedCard.color}
              data={liveData}
              renderFull={expandedCard.renderFull}
              onClose={() => setExpandedCard(null)}
            />
          );
        })()}"""

if old_modal in pop_content:
    pop_content = pop_content.replace(old_modal, new_modal, 1)
    with open(popup_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(pop_content.replace('\n', '\r\n'))
    print("SUCCESS: Updated UARTAgentPopup.jsx")
else:
    print("FAILED: old_modal in UARTAgentPopup not found")

