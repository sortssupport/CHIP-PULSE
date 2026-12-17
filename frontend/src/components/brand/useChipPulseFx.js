import { useEffect } from 'react';

/**
 * Adds the CHIPPULSE motion layer to the dashboard without touching component
 * code: every direct child of a `[id^="section-"]` block becomes a glass card
 * that reveals on scroll and tilts toward the cursor.
 */
const NO_TILT = new Set(['section-execution', 'section-results', 'section-ide']);

export default function useChipPulseFx(rootRef) {
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return undefined;
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add('cp-in');
            io.unobserve(e.target);
          }
        });
      },
      { rootMargin: '0px 0px -8% 0px', threshold: 0.06 }
    );

    const handlers = new Map();

    const enhance = () => {
      const cards = root.querySelectorAll('[id^="section-"] > *');
      cards.forEach((el, i) => {
        if (el.dataset.cpFx) return;
        el.dataset.cpFx = '1';
        el.classList.add('cp-card', 'cp-reveal');
        el.style.setProperty('--cp-delay', `${(i % 3) * 90}ms`);
        io.observe(el);

        // Large blocks (IDE, execution panel) get the light only, no tilt
        // Sections that render fixed drawers/overlays must never carry a transform
        const section = el.parentElement?.id || '';
        const big = NO_TILT.has(section) || el.offsetHeight > 700 || el.offsetWidth > 1100;
        if (reduce) return;
        if (!big) el.classList.add('cp-tilt');

        const move = (ev) => {
          const r = el.getBoundingClientRect();
          const px = (ev.clientX - r.left) / r.width;
          const py = (ev.clientY - r.top) / r.height;
          el.style.setProperty('--cp-mx', `${px * 100}%`);
          el.style.setProperty('--cp-my', `${py * 100}%`);
          el.style.setProperty('--cp-glow', '1');
          if (!big) {
            el.style.setProperty('--cp-rx', `${(0.5 - py) * 3}deg`);
            el.style.setProperty('--cp-ry', `${(px - 0.5) * 4}deg`);
            el.style.setProperty('--cp-lift', '-3px');
          }
        };
        const leave = () => {
          el.style.setProperty('--cp-rx', '0deg');
          el.style.setProperty('--cp-ry', '0deg');
          el.style.setProperty('--cp-lift', '0px');
          el.style.setProperty('--cp-glow', '0');
        };
        el.addEventListener('pointermove', move);
        el.addEventListener('pointerleave', leave);
        handlers.set(el, [move, leave]);
      });
    };

    enhance();
    document.documentElement.classList.add('cp-fx');
    // Safety net: never leave content hidden if the observer does not fire
    const fallback = setTimeout(() => {
      root.querySelectorAll('.cp-reveal:not(.cp-in)').forEach((el) => el.classList.add('cp-in'));
    }, 1400);
    const mo = new MutationObserver(enhance);
    mo.observe(root, { childList: true, subtree: false });

    return () => {
      clearTimeout(fallback);
      io.disconnect();
      mo.disconnect();
      handlers.forEach(([m, l], el) => {
        el.removeEventListener('pointermove', m);
        el.removeEventListener('pointerleave', l);
      });
    };
  }, [rootRef]);
}
