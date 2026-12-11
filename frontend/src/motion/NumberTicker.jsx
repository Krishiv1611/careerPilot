import { useEffect, useRef } from 'react';
import { m, useInView, useReducedMotion, useSpring, useTransform } from 'framer-motion';
import { spring } from './tokens.js';

const MotionSpan = m.span;

const identity = (number) => number;

function AnimatedNumber({ value, format, from, trigger, className }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true });
  const count = useSpring(from, spring.gentle);
  const display = useTransform(count, (number) => format(Math.round(number)));

  useEffect(() => {
    if (trigger === 'mount' || inView) count.set(value);
  }, [count, inView, trigger, value]);

  return (
    <span ref={trigger === 'inView' ? ref : undefined} className={className}>
      <span className="sr-only">{format(value)}</span>
      <MotionSpan className="tabular-nums" aria-hidden="true">{display}</MotionSpan>
    </span>
  );
}

export function NumberTicker({ value, format = identity, from = 0, trigger = 'inView', className }) {
  const reduced = useReducedMotion();
  if (reduced) return <span className={className}>{format(value)}</span>;

  return <AnimatedNumber {...{ value, format, from, trigger, className }} />;
}
