path = "frontend/src/components/AgentPopup/DetailRenderers.jsx"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# Update FullScheduler to display guidance when progress is 0
old_sched = """    {d.current_test_name && (
      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(59, 130, 246, 0.1)', borderColor: '#3b82f6' }}>
        <strong>Currently Running:</strong> <span className="preview-mono">{d.current_test_name}</span>
      </div>
    )}
  </div>
);"""

new_sched = """    {d.current_test_name && (
      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(59, 130, 246, 0.1)', borderColor: '#3b82f6' }}>
        <strong>Currently Running:</strong> <span className="preview-mono">{d.current_test_name}</span>
      </div>
    )}
    {(!d.completed || d.completed === 0) && (
      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(59, 130, 246, 0.08)', borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}>
        Click <strong>Run Pipeline</strong> in the top-right toolbar to begin automated test execution across all {d.total || 510} test cases.
      </div>
    )}
  </div>
);"""

if old_sched in content:
    content = content.replace(old_sched, new_sched)
    print("FullScheduler updated!")

# Update FullExecutor to display guidance when idle
old_exec = """        {isComplete && !d.stimulus_sent && (
          <div className="console-row" style={{ color: '#34d399' }}>Hardware test run finished. All telemetry packets captured and passed to Evaluation stage.</div>
        )}
      </div>
    </div>
  );
};"""

new_exec = """        {isComplete && !d.stimulus_sent && (
          <div className="console-row" style={{ color: '#34d399' }}>Hardware test run finished. All telemetry packets captured and passed to Evaluation stage.</div>
        )}
        {!isComplete && !d.stimulus_sent && (
          <div className="console-row" style={{ color: 'var(--text-secondary)' }}>Executor idle. Click <strong>Run Pipeline</strong> in the top-right toolbar to start real-time stimulus transmission and telemetry capture.</div>
        )}
      </div>
    </div>
  );
};"""

if old_exec in content:
    content = content.replace(old_exec, new_exec)
    print("FullExecutor updated!")

# Update FullMonitor to display guidance when logs are 0
old_mon = """      <div className="detail-stat-block">
        <div className="stat-label">Last RTT</div>
        <div className="stat-value">{d.last_rtt_ms || 0}ms</div>
      </div>
    </div>
  </div>
);"""

new_mon = """      <div className="detail-stat-block">
        <div className="stat-label">Last RTT</div>
        <div className="stat-value">{d.last_rtt_ms || 0}ms</div>
      </div>
    </div>
    {(!d.logs_captured || d.logs_captured === 0) && (
      <div className="detail-card" style={{ marginTop: '1rem', background: 'rgba(59, 130, 246, 0.08)', borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}>
        Waiting for active execution telemetry. Real-time packet throughput (TX/RX) and round-trip latency will appear here once the pipeline is started.
      </div>
    )}
  </div>
);"""

if old_mon in content:
    content = content.replace(old_mon, new_mon)
    print("FullMonitor updated!")

with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print("DetailRenderers.jsx updated successfully!")

