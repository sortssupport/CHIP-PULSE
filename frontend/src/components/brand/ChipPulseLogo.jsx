import React, { useId } from 'react';

/**
 * CHIPPULSE mark: an isometric glass cube with circuit traces on its faces and
 * an amber heartbeat line crossing the front.
 */
export default function ChipPulseLogo({ size = 48, className = '', animated = true }) {
  const id = useId().replace(/:/g, '');
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role="img"
      aria-label="CHIPPULSE"
    >
      <defs>
        <linearGradient id={`top${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="1" stopColor="#c9d6e8" />
        </linearGradient>
        <linearGradient id={`left${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#5c7aa3" />
          <stop offset="1" stopColor="#1d2f4a" />
        </linearGradient>
        <linearGradient id={`right${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#3c5579" />
          <stop offset="1" stopColor="#0e1626" />
        </linearGradient>
        <linearGradient id={`pulse${id}`} x1="0" x2="1">
          <stop offset="0" stopColor="#ffb627" stopOpacity="0" />
          <stop offset="0.25" stopColor="#ffb627" />
          <stop offset="0.75" stopColor="#ffd27a" />
          <stop offset="1" stopColor="#ffb627" stopOpacity="0" />
        </linearGradient>
        <filter id={`glow${id}`} x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="1.4" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {/* Cube faces */}
      <path d="M32 6 L54 18 L32 30 L10 18 Z" fill={`url(#top${id})`} stroke="#ffffff" strokeWidth="0.8" />
      <path d="M10 18 L32 30 L32 56 L10 44 Z" fill={`url(#left${id})`} opacity="0.94" />
      <path d="M54 18 L32 30 L32 56 L54 44 Z" fill={`url(#right${id})`} opacity="0.96" />

      {/* Circuit traces */}
      <g fill="none" stroke="#9fb4d1" strokeWidth="0.9" strokeLinecap="round" opacity="0.75">
        <path d="M22 12 L32 17.5 L42 12" />
        <path d="M32 17.5 L32 22" />
        <path d="M14 26 L20 29.5 L20 38 L26 41.5" />
        <path d="M50 26 L44 29.5 L44 36" />
        <path d="M40 46 L46 42.5" />
      </g>
      <g fill="#d7e2f1">
        <circle cx="32" cy="22" r="1.2" />
        <circle cx="26" cy="41.5" r="1.1" />
        <circle cx="44" cy="36" r="1.1" />
        <circle cx="46" cy="42.5" r="1.1" />
      </g>

      {/* Edge highlights */}
      <path d="M32 30 L32 56" stroke="#ffffff" strokeOpacity="0.35" strokeWidth="0.8" />
      <path d="M10 18 L32 30 L54 18" fill="none" stroke="#ffffff" strokeOpacity="0.7" strokeWidth="0.8" />

      {/* Heartbeat */}
      <path
        d="M2 36 L16 36 L20 30 L24 44 L29 22 L34 46 L38 33 L42 36 L62 36"
        fill="none"
        stroke={`url(#pulse${id})`}
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
        filter={`url(#glow${id})`}
        style={animated ? { strokeDasharray: 120, animation: 'cp-logo-beat 2.8s ease-in-out infinite' } : undefined}
      />
      <style>{`@keyframes cp-logo-beat{0%{stroke-dashoffset:120}55%{stroke-dashoffset:0}100%{stroke-dashoffset:-120}}@media (prefers-reduced-motion: reduce){path{animation:none!important;stroke-dasharray:none!important}}`}</style>
    </svg>
  );
}
