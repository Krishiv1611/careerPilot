import { m, useReducedMotion } from 'framer-motion';
import { distance, duration, ease } from './tokens.js';

const MotionDiv = m.div;

export function PageTransition({ children, ...props }) {
  const reduced = useReducedMotion();
  return (
    <MotionDiv
      {...props}
      initial={reduced ? { opacity: 0 } : { opacity: 0, y: distance.sm }}
      animate={reduced ? { opacity: 1 } : { opacity: 1, y: 0 }}
      transition={{ duration: reduced ? duration.fast : duration.base, ease: ease.out }}
    >
      {children}
    </MotionDiv>
  );
}
