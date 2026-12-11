import { m, useReducedMotion } from 'framer-motion';
import { distance, duration, ease, spring } from './tokens.js';

export function Reveal({ as: Tag = 'div', y = distance.md, delay = 0, once = true, amount = 0.3, children, ...props }) {
  const reduced = useReducedMotion();
  if (reduced) return <Tag {...props}>{children}</Tag>;

  const Element = m[Tag];
  return (
    <Element
      {...props}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once, amount }}
      transition={{
        opacity: { duration: duration.base, ease: ease.out, delay },
        y: { ...spring.gentle, delay },
      }}
    >
      {children}
    </Element>
  );
}
