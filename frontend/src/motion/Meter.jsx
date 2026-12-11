import { m, useReducedMotion } from 'framer-motion';
import { spring } from './tokens.js';

const MotionDiv = m.div;

export function Meter({ value, max, label, showValue = false, className }) {
  const reduced = useReducedMotion();
  const limit = Math.max(1, max);
  const visible = Math.max(0, Math.min(value, limit));
  const ratio = visible / limit;
  const fill = 'h-full origin-left rounded-full bg-ink';

  return (
    <div className={className} role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={limit} aria-valuenow={visible}>
      {showValue && <span className="text-caption tabular-nums" aria-hidden="true">{visible} / {limit}</span>}
      <div className="h-1 overflow-hidden rounded-full bg-surface-sunken">
        {reduced ? (
          <div className={fill} style={{ width: `${ratio * 100}%` }} />
        ) : (
          <MotionDiv className={fill} initial={{ scaleX: 0 }} whileInView={{ scaleX: ratio }} viewport={{ once: true }} transition={spring.gentle} />
        )}
      </div>
    </div>
  );
}
