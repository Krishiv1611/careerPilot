import { useRef } from 'react';
import { useMotionValue, useReducedMotion, useScroll, useSpring } from 'framer-motion';
import { spring } from './tokens.js';

function StickyScene({ height, children }) {
  const target = useRef(null);
  const { scrollYProgress } = useScroll({ target, offset: ['start start', 'end end'] });
  const progress = useSpring(scrollYProgress, spring.scroll);

  return (
    <div ref={target} style={{ minHeight: height }}>
      <div className="sticky top-0 min-h-dvh">{children(progress)}</div>
    </div>
  );
}

export function ScrollScene({ height = '300vh', children }) {
  const reduced = useReducedMotion();
  const finalProgress = useMotionValue(1);
  return reduced ? children(finalProgress) : <StickyScene height={height}>{children}</StickyScene>;
}
