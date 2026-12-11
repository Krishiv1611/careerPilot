import { useId } from 'react';
import { m, useReducedMotion } from 'framer-motion';
import { spring } from './tokens.js';

const MotionCircle = m.circle;

export function ProgressRing({ value, size = 72, stroke = 4, label, tone = 'ink', className }) {
  const id = useId();
  const reduced = useReducedMotion();
  const center = size / 2;
  const radius = center - stroke / 2;
  const percent = Math.min(100, Math.max(0, value));
  const circle = { cx: center, cy: center, r: radius, strokeWidth: stroke, fill: 'none' };
  const color = tone === 'accent' ? 'stroke-accent' : 'stroke-ink';

  return (
    <div
      className={className}
      role="meter"
      aria-labelledby={id}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
    >
      <span className="sr-only" id={id}>{label}</span>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle {...circle} className="stroke-line" />
        <g transform={`rotate(-90 ${center} ${center})`}>
          {reduced ? (
            <circle {...circle} className={color} pathLength={100} strokeDasharray={`${percent} 100`} />
          ) : (
            <MotionCircle
              {...circle}
              className={color}
              initial={{ pathLength: 0 }}
              whileInView={{ pathLength: percent / 100 }}
              viewport={{ once: true }}
              transition={spring.gentle}
              strokeLinecap="round"
            />
          )}
        </g>
      </svg>
    </div>
  );
}
