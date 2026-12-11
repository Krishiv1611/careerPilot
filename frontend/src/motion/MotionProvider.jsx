import { domMax, LazyMotion, MotionConfig } from 'framer-motion';
import { spring } from './tokens.js';

export function MotionProvider({ children }) {
  return (
    <LazyMotion features={domMax} strict>
      <MotionConfig reducedMotion="user" transition={spring.smooth}>{children}</MotionConfig>
    </LazyMotion>
  );
}
