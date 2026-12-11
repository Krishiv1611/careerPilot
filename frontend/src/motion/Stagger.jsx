import { Children } from 'react';
import { m, stagger as staggerChildren, useReducedMotion } from 'framer-motion';
import { duration, ease, spring, stagger } from './tokens.js';

const item = {
  hidden: { opacity: 0, y: 6 },
  shown: { opacity: 1, y: 0, transition: { opacity: { duration: duration.base, ease: ease.out }, y: spring.gentle } },
};

export function Stagger({ as: Tag = 'ul', interval = stagger.list, delayChildren = 0, children, ...props }) {
  const reduced = useReducedMotion();
  if (reduced) return <Tag {...props}>{children}</Tag>;

  const delay = Math.min(delayChildren, stagger.max);
  const step = Math.min(interval, (stagger.max - delay) / Math.max(1, Children.count(children) - 1));
  const Element = m[Tag];
  return (
    <Element
      {...props}
      initial="hidden"
      animate="shown"
      variants={{ shown: { transition: { delayChildren: staggerChildren(step, { startDelay: delay }) } } }}
    >
      {children}
    </Element>
  );
}

export function StaggerItem({ as: Tag = 'li', children, ...props }) {
  const reduced = useReducedMotion();
  if (reduced) return <Tag {...props}>{children}</Tag>;

  const Element = m[Tag];
  return <Element {...props} variants={item}>{children}</Element>;
}

Stagger.Item = StaggerItem;
