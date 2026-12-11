import { useState } from 'react';
import { AnimatePresence, m } from 'framer-motion';
import { Tooltip as Primitive } from 'radix-ui';
import { duration, ease } from '../../motion/tokens.js';

const MotionDiv = m.div;

export function Tooltip({ content, children, delay = 500 }) {
  const [open, setOpen] = useState(false);
  if (!content) return children;

  return (
    <Primitive.Provider delayDuration={delay}>
      <Primitive.Root open={open} onOpenChange={setOpen}>
        <Primitive.Trigger asChild>{children}</Primitive.Trigger>
        <AnimatePresence>
          {open && (
            <Primitive.Portal forceMount>
              <Primitive.Content forceMount asChild sideOffset={6}>
                <MotionDiv
                  className="z-50 max-w-xs rounded-md border border-line bg-surface-raised px-2 py-1 text-caption text-fg shadow-md"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: duration.instant, ease: ease.standard }}
                >
                  {content}
                </MotionDiv>
              </Primitive.Content>
            </Primitive.Portal>
          )}
        </AnimatePresence>
      </Primitive.Root>
    </Primitive.Provider>
  );
}
