import React from 'react';
import PipelineCard from './PipelineCard';

export default function PipelineColumn({ title, color, substages, stageState, onCardExpand }) {
  return (
    <div className="pipeline-column" style={{ borderTop: `3px solid ${color}` }}>
      <h3 className="pipeline-column-title" style={{ color }}>{title}</h3>
      <div className="pipeline-column-cards">
        {substages.map(sub => {
          const cardState = stageState[sub.id] || {};
          return (
            <PipelineCard
              key={sub.id}
              cardId={sub.id}
              title={sub.name}
              status={cardState.status}
              data={cardState.data}
              accentColor={color}
              renderPreview={sub.renderPreview}
              renderFull={sub.renderFull}
              onExpand={onCardExpand}
            />
          );
        })}
      </div>
    </div>
  );
}
