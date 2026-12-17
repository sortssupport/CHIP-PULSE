import React from 'react';
import { Loader2, CheckCircle2, XCircle, Clock, ChevronRight } from 'lucide-react';

export default function PipelineCard({ title, cardId, status, accentColor, data, renderPreview, renderFull, onExpand }) {
  const cardStatus = status || 'idle';
  const cardData = data || {};

  const getIcon = () => {
    switch (cardStatus) {
      case 'running': return <Loader2 size={14} className="spinner" color="var(--status-running)" />;
      case 'done': return <CheckCircle2 size={14} color="var(--status-pass)" />;
      case 'error': return <XCircle size={14} color="var(--status-fail)" />;
      default: return <Clock size={14} color="var(--text-secondary)" />;
    }
  };

  const getStatusLabel = () => {
    switch (cardStatus) {
      case 'running': return 'Running';
      case 'done': return 'Completed';
      case 'error': return 'Error';
      default: return 'Idle';
    }
  };

  const hasData = cardData && Object.keys(cardData).length > 0;

  return (
    <div
      className={`pipeline-card status-${cardStatus}`}
      style={{
        '--card-accent': accentColor,
        borderLeftColor: accentColor,
      }}
      onClick={() => onExpand && onExpand(cardId, title, cardData, accentColor, renderFull)}
    >
      {/* Header row */}
      <div className="pipeline-card-header">
        <div className="pipeline-card-title-row">
          {getIcon()}
          <span className="pipeline-card-title">{title}</span>
        </div>
        <div className="pipeline-card-status-row">
          <span className={`pipeline-card-status-label status-text-${cardStatus}`}>
            {getStatusLabel()}
          </span>
          <ChevronRight size={12} color="var(--text-secondary)" />
        </div>
      </div>

      {/* Data preview area */}
      <div className="pipeline-card-preview">
        {cardStatus === 'idle' && !hasData && (
          <div className="pipeline-card-empty">Waiting for run to start…</div>
        )}
        {cardStatus === 'running' && !hasData && (
          <div className="pipeline-card-processing">Processing…</div>
        )}
        {cardStatus === 'error' && (
          <div className="pipeline-card-error">
            {cardData.message || 'An error occurred'}
          </div>
        )}
        {hasData && renderPreview && (
          <div className="pipeline-card-data">
            {renderPreview(cardData, cardStatus)}
          </div>
        )}
        {hasData && !renderPreview && (
          <div className="pipeline-card-data pipeline-card-raw">
            {JSON.stringify(cardData, null, 2).substring(0, 150)}…
          </div>
        )}
      </div>
    </div>
  );
}
