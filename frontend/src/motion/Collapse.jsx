import { AnimatePresence, m, useIsPresent, useReducedMotion } from 'framer-motion';
import { duration, ease, spring } from './tokens.js';

const MotionDiv = m.div;

function CollapseBody({ children, ...props }) {
  const present = useIsPresent();
  return (
    <MotionDiv
      {...props}
      inert={!present}
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: 'auto' }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ height: spring.smooth, opacity: { duration: duration.fast, ease: ease.standard } }}
      style={{ overflow: 'clip' }}
    >
      {children}
    </MotionDiv>
  );
}

export function Collapse({ open, children, ...props }) {
  const reduced = useReducedMotion();
  if (reduced) return open ? <div {...props}>{children}</div> : null;

  return (
    <AnimatePresence initial={false}>
      {open && <CollapseBody {...props}>{children}</CollapseBody>}
    </AnimatePresence>
  );
}
