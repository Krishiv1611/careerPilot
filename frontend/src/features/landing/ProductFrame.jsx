import { useRef } from 'react';
import { m, useReducedMotion, useScroll, useSpring, useTransform } from 'framer-motion';
import { narrowScreen, useMediaQuery } from '../../lib/useMediaQuery.js';
import { spring } from '../../motion/tokens.js';
import { Board } from '../applications/Board.jsx';
import { exampleWorkspace } from './exampleWorkspace.js';

const MovingFrame = m.div;

function ExampleBoard() {
  return (
    <div className="min-w-0 rounded-xl border border-line bg-surface p-4 shadow-lg sm:p-6">
      <div className="mb-4 flex items-center justify-between border-b border-line pb-3">
        <p className="text-callout font-medium text-fg">Applications</p>
        <p className="text-caption text-fg-tertiary">Example data</p>
      </div>
      <Board applications={exampleWorkspace} displayOnly />
    </div>
  );
}

function AnimatedFrame() {
  const target = useRef(null);
  const mobile = useMediaQuery(narrowScreen);
  const { scrollYProgress } = useScroll({ target, offset: ['start end', 'start 20%'] });
  const progress = useSpring(scrollYProgress, spring.scroll);
  const scale = useTransform(progress, [0, 1], [0.92, 1]);
  const rotateX = useTransform(progress, [0, 1], [mobile ? 6 : 14, 0]);
  const y = useTransform(progress, [0, 1], [48, 0]);
  const opacity = useTransform(progress, [0, 1], [0.4, 1]);

  return (
    <figure ref={target} className="mx-auto w-full max-w-page px-4 sm:px-6 lg:px-8">
      <MovingFrame style={{ scale, rotateX, y, opacity, transformPerspective: 1600 }}>
        <ExampleBoard />
      </MovingFrame>
      <figcaption className="mt-4 text-center text-footnote text-fg-tertiary">Example workspace</figcaption>
    </figure>
  );
}

export function ProductFrame() {
  if (useReducedMotion()) {
    return (
      <figure className="mx-auto w-full max-w-page px-4 sm:px-6 lg:px-8">
        <ExampleBoard />
        <figcaption className="mt-4 text-center text-footnote text-fg-tertiary">Example workspace</figcaption>
      </figure>
    );
  }
  return <AnimatedFrame />;
}
