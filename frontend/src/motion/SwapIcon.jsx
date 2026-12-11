import { AnimatePresence, m, useReducedMotion } from 'framer-motion';
import { duration, ease } from './tokens.js';

const MotionSpan = m.span;

export function SwapIcon({ value, children, ...props }) {
  const reduced = useReducedMotion();
  if (reduced) return <span {...props}>{children}</span>;

  return (
    <span {...props}>
      <AnimatePresence initial={false} mode="popLayout">
        <MotionSpan
          key={value}
          className="inline-flex"
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.9 }}
          transition={{ duration: duration.instant, ease: ease.standard }}
        >
          {children}
        </MotionSpan>
      </AnimatePresence>
    </span>
  );
}
