import React, { useState, useEffect } from 'react';
import { CheckCircle2, Loader2, Circle, AlertCircle } from 'lucide-react';

const STAGES = [
  { id: 'planning', label: 'Planning', color: 'var(--c-violet)' },
  { id: 'execution', label: 'Execution', color: 'var(--c-blue)' },
  { id: 'evaluation', label: 'Evaluation', color: 'var(--c-green)' },
  { id: 'results', label: 'Results', color: 'var(--c-red)' },
];

function getStageStatus(stageState, stageId, allState) {
  if (!stageState || Object.keys(stageState).length === 0) return 'idle';

  // Cross-stage consistency: if results are done, earlier stages are automatically done
  const isResultsDone = allState?.results?.status_calc?.status === 'done' || 
                        allState?.results?.report?.status === 'done';
  if (isResultsDone && (stageId === 'planning' || stageId === 'execution')) {
    return 'done';
  }

  const substages = Object.values(stageState);
  if (substages.some(s => s?.status === 'error')) return 'error';
  if (substages.some(s => s?.status === 'running')) return 'running';
  if (substages.every(s => s?.status === 'done')) return 'done';
  if (substages.some(s => s?.status === 'done')) return 'partial';
  return 'idle';
}

export default function PipelineTimeline({ socketState }) {
  const [elapsed, setElapsed] = useState(0);
  const runStartTime = socketState._meta?.runStartTime;
  const isRunning = socketState._meta?.isRunning;

  useEffect(() => {
    if (!runStartTime || !isRunning) return;
    const interval = setInterval(() => {
      setElapsed(Math.floor((Date.now() - runStartTime) / 1000));
    }, 1000);
    return () => clearInterval(interval);
  }, [runStartTime, isRunning]);

  // Compute how many stages are fully done
  const stageStatuses = STAGES.map(s => ({
    ...s,
    status: getStageStatus(socketState[s.id], s.id, socketState),
  }));

  const doneCount = stageStatuses.filter(s => s.status === 'done').length;
  const progressPct = (doneCount / STAGES.length) * 100;

  const formatTime = (seconds) => {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  const getStageIcon = (status, color) => {
    switch (status) {
      case 'running': return <Loader2 size={18} className="spinner" color={color} />;
      case 'done': return <CheckCircle2 size={18} color={color} />;
      case 'error': return <AlertCircle size={18} color="var(--status-fail)" />;
      case 'partial': return <Loader2 size={18} className="spinner" color={color} style={{ opacity: 0.7 }} />;
      default: return <Circle size={18} color="var(--text-secondary)" style={{ opacity: 0.4 }} />;
    }
  };

  return (
    <div className="pipeline-timeline">
      {/* Progress bar */}
      <div className="timeline-progress-container">
        <div className="timeline-progress-bar" style={{ height: `${progressPct}%` }} />
      </div>

      {/* Stages */}
      <div className="timeline-stages">
        {stageStatuses.map((stage, idx) => (
          <div
            key={stage.id}
            className={`timeline-stage ${stage.status === 'running' ? 'timeline-stage-active' : ''}`}
          >
            <div className="timeline-icon">
              {getStageIcon(stage.status, stage.color)}
            </div>
            <div className="timeline-label">
              <span
                className="timeline-stage-name"
                style={{ color: stage.status === 'running' ? stage.color : undefined }}
              >
                {stage.label}
              </span>
              <span className="timeline-stage-status">
                {stage.status === 'idle' ? '' : stage.status}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Timer */}
      {runStartTime && (
        <div className="timeline-timer">
          <span className="timeline-timer-label">Elapsed</span>
          <span className="timeline-timer-value">{formatTime(elapsed)}</span>
        </div>
      )}
    </div>
  );
}
