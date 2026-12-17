import React, { useEffect, useRef } from 'react';

/**
 * Background canvas: a perspective grid of dots displaced by interfering sine
 * waves (a 3D "signal surface"), with an amber pulse rolling through it.
 * Pauses when the tab is hidden; draws a single still frame for reduced motion.
 */
export default function WaveField() {
  const ref = useRef(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext('2d');
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let w = 0, h = 0, dpr = 1, raf = 0, t = 0, last = performance.now();
    let mx = 0.5, my = 0.5, tmx = 0.5, tmy = 0.5;

    const COLS = 64, ROWS = 30;

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth;
      h = window.innerHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const onMove = (e) => {
      tmx = e.clientX / w;
      tmy = e.clientY / h;
    };

    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      mx += (tmx - mx) * 0.04;
      my += (tmy - my) * 0.04;

      const horizon = h * 0.52;
      const fov = 320;
      const camY = 120 + (my - 0.5) * 40;
      const pulseZ = ((t * 0.18) % 1.4) - 0.2; // 0..1 depth of the amber wave front

      for (let r = 0; r < ROWS; r++) {
        const zN = r / (ROWS - 1);         // 0 near, 1 far
        const z = 60 + zN * 900;
        const scale = fov / z;
        const prev = [];
        for (let c = 0; c < COLS; c++) {
          const xN = c / (COLS - 1) - 0.5;
          const x = xN * 2400 + (mx - 0.5) * 120;
          const y =
            Math.sin(xN * 7 + t * 0.9 + zN * 4) * 26 +
            Math.cos(zN * 9 - t * 0.7) * 22 +
            Math.sin((xN + zN) * 5 + t * 0.5) * 14;

          const sx = w / 2 + x * scale;
          const sy = horizon + (camY - y) * scale;
          prev.push([sx, sy]);

          if (sx < -10 || sx > w + 10) continue;
          const near = 1 - zN;
          const d = Math.abs(zN - pulseZ);
          const hot = Math.max(0, 1 - d * 9);
          const rad = (0.6 + near * 1.5) * (1 + hot * 0.8);

          if (hot > 0.02) {
            ctx.fillStyle = `rgba(232,155,12,${0.18 + hot * 0.6 * near + 0.1})`;
          } else {
            ctx.fillStyle = `rgba(29,47,74,${0.05 + near * 0.22})`;
          }
          ctx.beginPath();
          ctx.arc(sx, sy, rad, 0, Math.PI * 2);
          ctx.fill();
        }
        // faint contour line along each row
        ctx.strokeStyle = `rgba(29,47,74,${0.015 + (1 - zN) * 0.05})`;
        ctx.lineWidth = 1;
        ctx.beginPath();
        prev.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py)));
        ctx.stroke();
      }

      // soft fade so the field sits behind content
      const g = ctx.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, 'rgba(244,242,236,0.92)');
      g.addColorStop(0.45, 'rgba(244,242,236,0.25)');
      g.addColorStop(1, 'rgba(244,242,236,0)');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
    };

    const loop = (now) => {
      t += Math.min(0.05, (now - last) / 1000);
      last = now;
      draw();
      raf = requestAnimationFrame(loop);
    };

    const onVis = () => {
      cancelAnimationFrame(raf);
      if (!document.hidden && !reduce) {
        last = performance.now();
        raf = requestAnimationFrame(loop);
      }
    };

    resize();
    window.addEventListener('resize', resize);
    window.addEventListener('pointermove', onMove, { passive: true });
    document.addEventListener('visibilitychange', onVis);
    if (reduce) draw();
    else raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', resize);
      window.removeEventListener('pointermove', onMove);
      document.removeEventListener('visibilitychange', onVis);
    };
  }, []);

  return <canvas ref={ref} className="cp-wavefield" aria-hidden="true" />;
}
