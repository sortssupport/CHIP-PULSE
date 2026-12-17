import React, { useEffect, useRef } from 'react';
import { X, Copy, Check } from 'lucide-react';

export default function DetailModal({ title, accentColor, data, onClose, renderFull }) {
  const [copied, setCopied] = React.useState(false);
  const overlayRef = useRef(null);

  useEffect(() => {
    const handleEsc = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', handleEsc);
    return () => document.removeEventListener('keydown', handleEsc);
  }, [onClose]);

  const handleOverlayClick = (e) => {
    if (e.target === overlayRef.current) onClose();
  };

  const handleCopy = async () => {
    try {
      const text = JSON.stringify(data, null, 2);
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (e) {
      console.error('Copy failed', e);
    }
  };

  return (
    <div className="detail-modal-overlay" ref={overlayRef} onClick={handleOverlayClick}>
      <div className="detail-modal" style={{ borderTopColor: accentColor }}>
        {/* Header */}
        <div className="detail-modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div
              style={{
                width: 4,
                height: 24,
                borderRadius: 2,
                background: accentColor,
              }}
            />
            <h3 style={{ margin: 0, fontWeight: 600, fontSize: '1.1rem' }}>{title}</h3>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <button className="copy-btn" onClick={handleCopy} title="Copy raw data">
              {copied ? <Check size={16} color="var(--status-pass)" /> : <Copy size={16} />}
            </button>
            <button className="copy-btn" onClick={onClose} title="Close">
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="detail-modal-body">
          {renderFull ? (
            renderFull(data)
          ) : (
            <pre className="detail-modal-raw">
              {JSON.stringify(data, null, 2)}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
