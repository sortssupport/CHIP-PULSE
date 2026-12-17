import React, { useState, useMemo } from 'react';
import { 
  CheckCircle2, XCircle, Clock, AlertCircle, Play, 
  Search, Filter, ChevronDown, ChevronRight, Cpu, 
  Layers, RotateCcw, Zap, Terminal
} from 'lucide-react';
import { formatTestId } from './DetailRenderers';

export default function GeneratedTestCasesView({
  testCases = [],
  resultsData = {},
  evaluationState = {},
  agentName = "UART Agent",
  targetMcu = "STM32F103xE",
  isRunning = false,
  onRun,
  onSwitchToPipeline
}) {
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('ALL');
  const [expandedRows, setExpandedRows] = useState({});
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);

  // Reset page to 1 when filter or search changes
  React.useEffect(() => {
    setCurrentPage(1);
  }, [searchTerm, selectedCategory, pageSize]);

  // Extract pass/fail/execution metrics
  const passCount = resultsData?.pass_count ?? resultsData?.passed ?? 0;
  const failCount = resultsData?.fail_count ?? resultsData?.failed ?? 0;
  const blockedCount = resultsData?.blocked_count ?? resultsData?.blocked ?? 0;
  const passRate = resultsData?.pass_rate ?? (testCases.length > 0 ? Math.round((passCount / testCases.length) * 100) : 0);

  // Available categories
  const categories = useMemo(() => {
    const cats = new Set();
    testCases.forEach(tc => {
      if (tc.category) cats.add(tc.category.toLowerCase());
    });
    return Array.from(cats);
  }, [testCases]);

  // Filtered test cases
  const filteredCases = useMemo(() => {
    return testCases.filter(tc => {
      const matchesCat = selectedCategory === 'ALL' || (tc.category && tc.category.toLowerCase() === selectedCategory.toLowerCase());
      if (!matchesCat) return false;

      if (!searchTerm) return true;
      const s = searchTerm.toLowerCase();
      return (
        tc.id?.toLowerCase().includes(s) ||
        tc.name?.toLowerCase().includes(s) ||
        tc.stimulus?.toLowerCase().includes(s) ||
        tc.expected_response?.toLowerCase().includes(s) ||
        tc.peripheral?.toLowerCase().includes(s) ||
        tc.pin_tx?.toLowerCase().includes(s) ||
        tc.pin_rx?.toLowerCase().includes(s) ||
        tc.description?.toLowerCase().includes(s)
      );
    });
  }, [testCases, selectedCategory, searchTerm]);

  const toggleRow = (id) => {
    setExpandedRows(prev => ({ ...prev, [id]: !prev[id] }));
  };

  // Helper to get status of a single test case
  const getTestStatus = (tc) => {
    // Check if evaluation data has status for this test
    if (tc.status) return tc.status.toUpperCase();
    if (evaluationState?.output_analysis?.data?.test_id === tc.id) {
      return evaluationState.output_analysis.data.status?.toUpperCase() || 'RUNNING';
    }
    // If run is completed and no explicit failure, fallback to PASS/FAIL based on results
    if (resultsData?.ready || resultsData?.timestamp || passCount > 0) {
      if (resultsData?.root_cause?.data?.test_id === tc.id) return 'FAIL';
      return 'PASS';
    }
    if (isRunning) return 'RUNNING';
    return 'READY';
  };

  // Pagination calculation
  const totalPages = pageSize === 'ALL' ? 1 : Math.ceil(filteredCases.length / pageSize) || 1;
  const paginatedCases = useMemo(() => {
    if (pageSize === 'ALL') return filteredCases;
    const start = (currentPage - 1) * pageSize;
    return filteredCases.slice(start, start + pageSize);
  }, [filteredCases, currentPage, pageSize]);

  return (
    <div className="generated-tests-container">
      {/* 1. Header & Summary Stats */}
      <div className="tests-header-bar">
        <div className="tests-header-info">
          <div className="tests-header-title-row">
            <Cpu size={20} color="#3b82f6" />
            <h3 className="tests-header-title">
              Generated Test Suite — {agentName}
            </h3>
            <span className="tests-mcu-badge">{targetMcu}</span>
            <span className="tests-count-badge">{testCases.length} Test Cases</span>
          </div>
          <p className="tests-header-desc">
            Physical hardware register & protocol test cases generated from HAL drivers and specifications.
          </p>
        </div>

        <div className="tests-stats-group">
          <div className="tests-stat-card stat-total">
            <span className="stat-value">{testCases.length}</span>
            <span className="stat-lbl">Total</span>
          </div>
          <div className="tests-stat-card stat-pass">
            <span className="stat-value">{passCount}</span>
            <span className="stat-lbl">Passed</span>
          </div>
          <div className="tests-stat-card stat-fail">
            <span className="stat-value">{failCount}</span>
            <span className="stat-lbl">Failed</span>
          </div>
          <div className="tests-stat-card stat-rate">
            <span className="stat-value">{passRate}%</span>
            <span className="stat-lbl">Pass Rate</span>
          </div>
        </div>
      </div>

      {/* 2. Controls & Filter Bar */}
      <div className="tests-controls-bar">
        <div className="tests-search-box">
          <Search size={16} color="var(--text-secondary)" />
          <input 
            type="text" 
            placeholder="Search test ID, name, stimulus, pin (PA2, PB6), register..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
          {searchTerm && (
            <button className="tests-clear-btn" onClick={() => setSearchTerm('')}>✕</button>
          )}
        </div>

        <div className="tests-category-pills">
          <button 
            className={`cat-pill ${selectedCategory === 'ALL' ? 'active' : ''}`}
            onClick={() => setSelectedCategory('ALL')}
          >
            All ({testCases.length})
          </button>
          {categories.map(cat => {
            const count = testCases.filter(t => t.category?.toLowerCase() === cat).length;
            return (
              <button 
                key={cat}
                className={`cat-pill ${selectedCategory === cat ? 'active' : ''}`}
                onClick={() => setSelectedCategory(cat)}
              >
                {cat.charAt(0).toUpperCase() + cat.slice(1)} ({count})
              </button>
            );
          })}
        </div>

        <div className="tests-action-buttons">
          {onSwitchToPipeline && (
            <button 
              className="btn btn-secondary tests-pipeline-btn"
              onClick={onSwitchToPipeline}
              title="View the 4-stage pipeline execution cards (Planning, Execution, Evaluation, Results)"
            >
              <Layers size={15} color="#3b82f6" /> View 4-Stage Diagnostics
            </button>
          )}
          {onRun && (
            <button 
              className="btn btn-primary tests-run-btn"
              onClick={onRun}
              disabled={isRunning}
            >
              {isRunning ? <RotateCcw size={15} className="spinner" /> : <Play size={15} />}
              {isRunning ? 'Running Pipeline...' : 'Run Test Suite'}
            </button>
          )}
        </div>
      </div>

      {/* 3. Test Cases Table */}
      <div className="tests-table-wrapper">
        <table className="tests-data-table">
          <thead>
            <tr>
              <th style={{ width: '40px' }}></th>
              <th style={{ width: '90px' }}>ID</th>
              <th>Test Case Name</th>
              <th style={{ width: '120px' }}>Category</th>
              <th>Stimulus / Input</th>
              <th>Expected Output</th>
              <th style={{ width: '90px' }}>Timeout</th>
              <th style={{ width: '110px' }}>Status</th>
            </tr>
          </thead>
          <tbody>
            {paginatedCases.map((tc, idx) => {
              const status = getTestStatus(tc);
              const globalIdx = (pageSize === 'ALL' ? 0 : (currentPage - 1) * pageSize) + idx;
              const isExpanded = !!expandedRows[tc.id || globalIdx];
              const testIdFormatted = formatTestId(tc.id, globalIdx);

              return (
                <React.Fragment key={tc.id || globalIdx}>
                  <tr 
                    className={`test-row ${isExpanded ? 'row-expanded' : ''}`}
                    onClick={() => toggleRow(tc.id || globalIdx)}
                  >
                    <td className="row-expand-cell">
                      {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                    </td>
                    <td className="test-id-cell">
                      <span className="test-id-tag">{testIdFormatted}</span>
                    </td>
                    <td className="test-name-cell">
                      <div className="test-name-text">{tc.name}</div>
                      {tc.peripheral && (
                        <span className="test-sub-tag">
                          {tc.peripheral} {tc.pin_tx && `• ${tc.pin_tx}/${tc.pin_rx}`}
                        </span>
                      )}
                    </td>
                    <td>
                      <span className={`cat-badge cat-${(tc.category || 'other').toLowerCase()}`}>
                        {tc.category || 'general'}
                      </span>
                    </td>
                    <td className="mono-cell" title={tc.stimulus}>
                      <code>{tc.stimulus || '—'}</code>
                    </td>
                    <td className="mono-cell" title={tc.expected_response}>
                      <code>{tc.expected_response || '—'}</code>
                    </td>
                    <td className="timeout-cell">
                      <Clock size={13} style={{ opacity: 0.6 }} /> {tc.timeout_ms || 1000}ms
                    </td>
                    <td>
                      <span className={`test-status-badge status-${status.toLowerCase()}`}>
                        {status === 'PASS' && <CheckCircle2 size={13} />}
                        {status === 'FAIL' && <XCircle size={13} />}
                        {status === 'RUNNING' && <RotateCcw size={13} className="spinner" />}
                        {status === 'READY' && <Zap size={13} />}
                        {status}
                      </span>
                    </td>
                  </tr>

                  {/* Expanded Detail Drawer */}
                  {isExpanded && (
                    <tr className="test-detail-row">
                      <td colSpan="8">
                        <div className="test-detail-box">
                          <div className="detail-grid">
                            <div className="detail-col">
                              <span className="detail-lbl">Description & Purpose:</span>
                              <p className="detail-text">{tc.description || 'Hardware interface validation test case.'}</p>
                              
                              {tc.setup && (
                                <>
                                  <span className="detail-lbl">Hardware Setup / Register Init:</span>
                                  <pre className="detail-code">{tc.setup}</pre>
                                </>
                              )}
                            </div>

                            <div className="detail-col">
                              <span className="detail-lbl">Stimulus Specification:</span>
                              <pre className="detail-code">Type: {tc.stimulus_type || 'binary/ascii'}&#10;Data: {tc.stimulus}</pre>

                              <span className="detail-lbl">Expected Hardware Response:</span>
                              <pre className="detail-code">{tc.expected_response}</pre>

                              {tc.teardown && (
                                <>
                                  <span className="detail-lbl">Teardown / Restore:</span>
                                  <pre className="detail-code">{tc.teardown}</pre>
                                </>
                              )}
                            </div>
                          </div>

                          {tc.risk_score && (
                            <div className="detail-meta-bar">
                              <span><strong>Risk Score:</strong> {tc.risk_score}</span>
                              <span><strong>Severity:</strong> {tc.severity || 'Medium'}</span>
                              {tc.requirement_id && <span><strong>Mapped Req:</strong> {tc.requirement_id}</span>}
                              {tc.baudrate && <span><strong>Baud Rate:</strong> {tc.baudrate} bps</span>}
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}

            {filteredCases.length === 0 && (
              <tr>
                <td colSpan="8" className="empty-tests-cell">
                  <div className="empty-tests-content">
                    <AlertCircle size={32} color="#f59e0b" />
                    <h4>No Matching Test Cases Found</h4>
                    <p>
                      {testCases.length === 0 
                        ? 'No test cases have been generated yet. Run the pipeline to parse firmware drivers and generate tests.'
                        : 'No test cases match your search or category filter.'}
                    </p>
                    {testCases.length === 0 && onRun && (
                      <button className="btn btn-primary" onClick={onRun} style={{ marginTop: '0.75rem' }}>
                        <Play size={16} /> Generate & Run Test Suite Now
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* 4. Pagination Bar */}
      {filteredCases.length > 0 && (
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          padding: '0.75rem 1.25rem',
          background: 'rgba(15, 23, 42, 0.65)',
          borderTop: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: '0 0 8px 8px',
          fontSize: '0.85rem',
          color: 'var(--text-secondary, #94a3b8)'
        }}>
          <div>
            Showing <strong style={{ color: '#fff' }}>{pageSize === 'ALL' ? 1 : (currentPage - 1) * pageSize + 1}</strong> to <strong style={{ color: '#fff' }}>{pageSize === 'ALL' ? filteredCases.length : Math.min(currentPage * pageSize, filteredCases.length)}</strong> of <strong style={{ color: '#38bdf8' }}>{filteredCases.length}</strong> test cases
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span style={{ marginRight: '0.25rem' }}>Rows per page:</span>
            <select 
              value={pageSize} 
              onChange={(e) => setPageSize(e.target.value === 'ALL' ? 'ALL' : Number(e.target.value))}
              style={{
                background: 'rgba(30, 41, 59, 0.8)',
                color: '#fff',
                border: '1px solid rgba(255, 255, 255, 0.15)',
                borderRadius: '4px',
                padding: '0.25rem 0.5rem',
                fontSize: '0.82rem',
                cursor: 'pointer'
              }}
            >
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
              <option value={250}>250</option>
              <option value="ALL">All ({filteredCases.length})</option>
            </select>

            {pageSize !== 'ALL' && (
              <>
                <button
                  disabled={currentPage <= 1}
                  onClick={() => setCurrentPage(1)}
                  style={{
                    padding: '0.25rem 0.5rem',
                    background: currentPage <= 1 ? 'rgba(255,255,255,0.04)' : 'rgba(30, 41, 59, 0.9)',
                    color: currentPage <= 1 ? 'rgba(255,255,255,0.2)' : '#fff',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: '4px',
                    cursor: currentPage <= 1 ? 'not-allowed' : 'pointer'
                  }}
                  title="First Page"
                >
                  ««
                </button>
                <button
                  disabled={currentPage <= 1}
                  onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                  style={{
                    padding: '0.25rem 0.6rem',
                    background: currentPage <= 1 ? 'rgba(255,255,255,0.04)' : 'rgba(30, 41, 59, 0.9)',
                    color: currentPage <= 1 ? 'rgba(255,255,255,0.2)' : '#fff',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: '4px',
                    cursor: currentPage <= 1 ? 'not-allowed' : 'pointer'
                  }}
                  title="Previous Page"
                >
                  ‹ Prev
                </button>

                <span style={{ margin: '0 0.5rem', color: '#e2e8f0', fontWeight: '500' }}>
                  Page {currentPage} of {totalPages}
                </span>

                <button
                  disabled={currentPage >= totalPages}
                  onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                  style={{
                    padding: '0.25rem 0.6rem',
                    background: currentPage >= totalPages ? 'rgba(255,255,255,0.04)' : 'rgba(30, 41, 59, 0.9)',
                    color: currentPage >= totalPages ? 'rgba(255,255,255,0.2)' : '#fff',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: '4px',
                    cursor: currentPage >= totalPages ? 'not-allowed' : 'pointer'
                  }}
                  title="Next Page"
                >
                  Next ›
                </button>
                <button
                  disabled={currentPage >= totalPages}
                  onClick={() => setCurrentPage(totalPages)}
                  style={{
                    padding: '0.25rem 0.5rem',
                    background: currentPage >= totalPages ? 'rgba(255,255,255,0.04)' : 'rgba(30, 41, 59, 0.9)',
                    color: currentPage >= totalPages ? 'rgba(255,255,255,0.2)' : '#fff',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: '4px',
                    cursor: currentPage >= totalPages ? 'not-allowed' : 'pointer'
                  }}
                  title="Last Page"
                >
                  »»
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
