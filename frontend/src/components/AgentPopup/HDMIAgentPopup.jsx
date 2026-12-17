import React, { useState } from 'react';

import './agentPopup.css';

import Toolbar from './Toolbar';

import PipelineColumn from './PipelineColumn';

import PipelineTimeline from './PipelineTimeline';

import KnowledgeBasePanel from './KnowledgeBasePanel';

import LearningBand from './LearningBand';

import DetailModal from './DetailModal';

import { useAgentSocket } from '../../hooks/useAgentSocket';

import { X, ListChecks, Layers } from 'lucide-react';

import GeneratedTestCasesView from './GeneratedTestCasesView';



/* ─── Per-card preview renderers ─── */



const PreviewBSP = (d) => (

  <div className="preview-list">

    {d.files_parsed?.map(f => <div key={f} className="preview-file">📄 {f}</div>)}

    {d.summary && <div className="preview-summary">{d.summary}</div>}

  </div>

);



const PreviewRequirements = (d) => (

  <div className="preview-list">

    {d.feature_map?.slice(0, 4).map((fm, i) => (

      <div key={i} className="preview-row">

        <span className="preview-label">{fm.feature}</span>

        <span className="preview-value">→ {fm.requirement_ids?.length || 0} reqs</span>

      </div>

    ))}

    {d.total_requirements != null && <div className="preview-summary">Total: {d.total_requirements} requirements</div>}

  </div>

);



const PreviewTestGen = (d) => (

  <div className="preview-list">

    {d.categories && Object.entries(d.categories).map(([cat, count]) => (

      <div key={cat} className="preview-row">

        <span className="preview-label">{cat}</span>

        <span className="preview-badge">{count}</span>

      </div>

    ))}

    {d.total != null && <div className="preview-summary">Total: {d.total} test cases</div>}

  </div>

);



const PreviewPrioritization = (d) => (

  <div className="preview-list">

    {d.prioritized?.slice(0, 5).map((p, i) => (

      <div key={i} className="preview-row">

        <span className="preview-rank">#{p.priority_rank}</span>

        <span className="preview-label">{p.test_id}</span>

        <span className="preview-value">{p.reason?.substring(0, 30)}</span>

      </div>

    ))}

  </div>

);



const PreviewScheduler = (d) => (

  <div className="preview-list">

    {d.current_test_name && <div className="preview-row"><span className="preview-label">Running:</span><span className="preview-value">{d.current_test_name}</span></div>}

    <div className="preview-row">

      <span className="preview-label">Progress:</span>

      <span className="preview-value">{d.completed || 0} / {d.total || 0}</span>

    </div>

    {d.total > 0 && (

      <div className="preview-progress-bar">

        <div className="preview-progress-fill" style={{ width: `${((d.completed || 0) / d.total) * 100}%` }} />

      </div>

    )}

  </div>

);



const PreviewExecutor = (d) => (

  <div className="preview-console">

    {d.current_test_name && <div className="console-line"><span className="console-label">Test:</span> {d.current_test_name}</div>}

    {d.stimulus_sent && <div className="console-line console-tx">TX → {d.stimulus_sent}</div>}

    {d.response_received && <div className="console-line console-rx">RX ← {d.response_received.substring(0, 80)}</div>}

  </div>

);



const PreviewDriver = (d) => (

  <div className="preview-list">

    <div className="preview-row"><span className="preview-label">Port:</span><span className="preview-value">{d.port || 'HDMI_TX_0'}</span></div>

    <div className="preview-row"><span className="preview-label">TMDS Clock:</span><span className="preview-value">{d.baud || '594 MHz'}</span></div>

  </div>

);



const PreviewMonitor = (d) => (

  <div className="preview-list">

    <div className="preview-row"><span className="preview-label">Logs:</span><span className="preview-badge">{d.logs_captured || 0}</span></div>

    <div className="preview-row"><span className="preview-label">TX Bytes:</span><span className="preview-value">{d.total_bytes_sent || 0}</span></div>

    <div className="preview-row"><span className="preview-label">RX Bytes:</span><span className="preview-value">{d.total_bytes_received || 0}</span></div>

  </div>

);



const PreviewOutputAnalysis = (d) => (

  <div className="preview-list">

    <div className="preview-summary">{d.passed ? '✓ Validated' : 'Rules evaluated'}</div>

  </div>

);



const PreviewExpectedActual = (d) => (

  <div className="preview-list">

    <div className="preview-summary">{d.matched ? '✓ Output matched' : 'Checking'}</div>

  </div>

);



const PreviewAnomaly = (d) => (

  <div className="preview-list">

    <div className="preview-summary">{d.health_score != null ? `Health: ${Math.round(d.health_score * 100)}%` : 'No anomalies'}</div>

  </div>

);



const PreviewCoverage = (d) => (

  <div className="preview-list">

    <div className="preview-summary">{d.coverage_pct != null ? `${d.coverage_pct}% covered` : '0%'}</div>

  </div>

);



const PreviewPassFail = (d) => (

  <div className="preview-list">

    <div className="preview-summary">Pass: {d.passed || 0} | Fail: {d.failed || 0}</div>

  </div>

);



const PreviewRootCause = (d) => (

  <div className="preview-list">

    <div className="preview-summary">{d.has_failure ? d.summary : 'No failures'}</div>

  </div>

);



const PreviewSummary = (d) => (

  <div className="preview-list">

    <div className="preview-summary">Pass rate: {d.pass_rate || 100}%</div>

  </div>

);



const PreviewReport = (d) => (

  <div className="preview-list">

    {d.ready ? <div className="preview-summary preview-ok">✓ Report ready</div> : <div className="preview-summary">Not started</div>}

  </div>

);



import {

  FullBSP, FullRequirements, FullTestGen, FullPrioritization,

  FullScheduler, FullExecutor, FullDriver, FullMonitor,

  FullOutputAnalysis, FullExpectedActual, FullAnomaly, FullCoverage,

  FullPassFail, FullRootCause, FullSummary, FullReport

} from './DetailRenderers';



/* ─── Main Component ─── */



export default function HDMIAgentPopup({ onClose }) {

  const { state: socketState, resetState } = useAgentSocket(8009, "hdmi");

  const [mode, setMode] = useState('real');

  const [isRunning, setIsRunning] = useState(false);

  const [expandedCard, setExpandedCard] = useState(null);

  const [uploadedSpec, setUploadedSpec] = useState(null);

  const [isUploading, setIsUploading] = useState(false);



  const handleFileUpload = async (file) => {

    setIsUploading(true);

    try {

      const formData = new FormData();

      formData.append('file', file);

      const res = await fetch('http://127.0.0.1:8009/api/hdmi/upload', {

        method: 'POST',

        body: formData,

      });

      const data = await res.json();

      if (data.status === 'success') {

        setUploadedSpec(data.filename);

      }

    } catch (e) {

      console.error("Upload failed", e);

    } finally {

      setIsUploading(false);

    }

  };



  const handleRun = async () => {

    resetState();

    setIsRunning(true);

    try {

      const res = await fetch('http://127.0.0.1:8009/api/hdmi/run', {

        method: 'POST',

        headers: { 'Content-Type': 'application/json' },

        body: JSON.stringify({ mode, port: "HDMI_TX_0", spec_file: uploadedSpec })

      });

      const data = await res.json();

      if (data.error) throw new Error(data.error);

    } catch (e) {

      console.error(e);

      setIsRunning(false);

    }

  };



  const handleStop = async () => {

    try {

      await fetch('http://127.0.0.1:8009/api/hdmi/stop', { method: 'POST' });

    } finally {

      setIsRunning(false);

    }

  };



  React.useEffect(() => {

    if (socketState._meta && !socketState._meta.isRunning && isRunning) {

      setIsRunning(false);

    }

  }, [socketState._meta?.isRunning]);



  const handleCardExpand = (cardId, title, data, color, renderFull) => {

    setExpandedCard({ cardId, title, data, color, renderFull });

  };



  const planningStages = [

    { id: 'bsp_analysis', name: 'BSP Analysis', renderPreview: PreviewBSP, renderFull: FullBSP },

    { id: 'requirement_mapping', name: 'Requirement Mapping', renderPreview: PreviewRequirements, renderFull: FullRequirements },

    { id: 'test_generation', name: 'Test Generation', renderPreview: PreviewTestGen, renderFull: FullTestGen },

    { id: 'prioritization', name: 'Prioritization', renderPreview: PreviewPrioritization, renderFull: FullPrioritization },

  ];



  const executionStages = [

    { id: 'scheduler', name: 'Test Scheduler', renderPreview: PreviewScheduler, renderFull: FullScheduler },

    { id: 'executor', name: 'Test Executor', renderPreview: PreviewExecutor, renderFull: FullExecutor },

    { id: 'driver', name: 'HDMI Driver Interface', renderPreview: PreviewDriver, renderFull: FullDriver },

    { id: 'monitor', name: 'Data Collector', renderPreview: PreviewMonitor, renderFull: FullMonitor },

  ];



  const evaluationStages = [

    { id: 'output_analysis', name: 'Output Analysis', renderPreview: PreviewOutputAnalysis, renderFull: FullOutputAnalysis },

    { id: 'expected_actual', name: 'Expected vs Actual', renderPreview: PreviewExpectedActual, renderFull: FullExpectedActual },

    { id: 'anomaly_detection', name: 'Anomaly Detection', renderPreview: PreviewAnomaly, renderFull: FullAnomaly },

    { id: 'coverage_tracker', name: 'Coverage Analysis', renderPreview: PreviewCoverage, renderFull: FullCoverage },

  ];



  const resultsStages = [

    { id: 'pass_fail', name: 'Pass/Fail Status', renderPreview: PreviewPassFail, renderFull: FullPassFail },

    { id: 'root_cause', name: 'Root Cause Analysis', renderPreview: PreviewRootCause, renderFull: FullRootCause },

    { id: 'summary', name: 'Validation Summary', renderPreview: PreviewSummary, renderFull: FullSummary },

    { id: 'report', name: 'Report Generation', renderPreview: PreviewReport, renderFull: FullReport },

  ];



  const [activeTab, setActiveTab] = useState('tests'); // 'tests' | 'pipeline'

  const [fallbackCases, setFallbackCases] = useState([]);



  // Fetch test cases directly on mount so user sees them instantly

  React.useEffect(() => {

    fetch('http://127.0.0.1:8009/api/hdmi/pipeline-state')

      .then(r => r.json())

      .then(d => {

        const tc = d.pipeline_state?.planning?.test_generation?.data?.test_cases;

        if (tc && tc.length > 0) setFallbackCases(tc);

      })

      .catch(() => {});

  }, []);



  const generatedCases = socketState.planning?.test_generation?.data?.test_cases || [];

  const testCases = generatedCases.length > 0 ? generatedCases : fallbackCases;

  const resultsData = socketState.results?.status_calc?.data || {};

  const targetMcu = socketState.planning?.bsp_analysis?.data?.mcu || "STM32F103xE";



  return (

    <div className="agent-popup-overlay">

      <div className="agent-popup-content">

        <div style={{ position: 'absolute', top: '1rem', right: '1rem', zIndex: 10 }}>

          <button className="btn btn-secondary" onClick={onClose} style={{ padding: '0.5rem' }}>

            <X size={20} />

          </button>

        </div>



        <Toolbar 

          title="HDMI 2.0 / 2.1 Multi Media Agent"

          onRun={handleRun} 

          onStop={handleStop} 

          isRunning={isRunning} 

          mode={mode} 

          setMode={setMode} 

          connected={socketState._meta?.connected} 

          onFileUpload={handleFileUpload}

          uploadedFileName={isUploading ? "Uploading..." : uploadedSpec}

        />



        {/* View Switcher Tabs */}

        <div className="popup-nav-tabs">

          <button 

            className={`popup-nav-tab ${activeTab === 'tests' ? 'active' : ''}`}

            onClick={() => setActiveTab('tests')}

          >

            <ListChecks size={16} /> 

            <span>Generated Test Cases</span>

            {testCases.length > 0 && <span className="popup-tab-badge">{testCases.length}</span>}

          </button>

          <button 

            className={`popup-nav-tab ${activeTab === 'pipeline' ? 'active' : ''}`}

            onClick={() => setActiveTab('pipeline')}

          >

            <Layers size={16} /> 

            <span>4-Stage Pipeline Flow & Diagnostics</span>

          </button>

        </div>



        {/* Tab 1: Generated Test Cases (Default on open) */}

        {activeTab === 'tests' ? (

          <GeneratedTestCasesView 

            testCases={testCases}

            resultsData={resultsData}

            evaluationState={socketState.evaluation || {}}

            agentName="HDMI Agent"

            targetMcu={targetMcu}

            isRunning={isRunning}

            onRun={handleRun}

            onSwitchToPipeline={() => setActiveTab('pipeline')}

          />

        ) : (

          /* Tab 2: 4-Stage Diagnostic Pipeline */

          <div className="pipeline-container">

          <PipelineTimeline socketState={socketState} />



          <div className="pipeline-flow">

            <PipelineColumn title="Test Planning" color="#a855f7" substages={planningStages}

              stageState={socketState.planning || {}} onCardExpand={handleCardExpand} />

            <PipelineColumn title="Test Execution" color="#3b82f6" substages={executionStages}

              stageState={socketState.execution || {}} onCardExpand={handleCardExpand} />

            <PipelineColumn title="Test Evaluation" color="#22c55e" substages={evaluationStages}

              stageState={socketState.evaluation || {}} onCardExpand={handleCardExpand} />

            <PipelineColumn title="Results & Validation" color="#ef4444" substages={resultsStages}

              stageState={socketState.results || {}} onCardExpand={handleCardExpand} />

          </div>



          <KnowledgeBasePanel apiUrl="http://127.0.0.1:8009/api/hdmi/kb/stats" />

        </div>

        )}



        <LearningBand apiBase="http://127.0.0.1:8009/api/hdmi" />



        {/* Detail Modal */}

        {expandedCard && (() => {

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

        })()}

      </div>

    </div>

  );

}

