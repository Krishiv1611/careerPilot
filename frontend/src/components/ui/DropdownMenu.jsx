import { useState } from 'react';
import { AnimatePresence, m, useReducedMotion } from 'framer-motion';
import { DropdownMenu as Primitive } from 'radix-ui';
import { distance, duration, ease } from '../../motion/tokens.js';
import { Icon } from './Icon.jsx';
import { Kbd } from './Kbd.jsx';

const MotionDiv = m.div;

export function DropdownMenu({ trigger, items, align = 'end', label = 'Actions' }) {
  const [open, setOpen] = useState(false);
  const reduced = useReducedMotion();
  const hidden = reduced ? { opacity: 0 } : { opacity: 0, y: -distance.xs };

  return (
    <Primitive.Root open={open} onOpenChange={setOpen}>
      <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>
      <AnimatePresence>
        {open && (
          <Primitive.Portal forceMount>
            <Primitive.Content forceMount asChild sideOffset={4} align={align} aria-label={label}>
              <MotionDiv
                className="z-50 min-w-40 rounded-lg border border-line bg-surface-raised p-1 text-fg shadow-md"
                initial={hidden}
                animate={reduced ? { opacity: 1 } : { opacity: 1, y: 0 }}
                exit={hidden}
                transition={{ duration: duration.fast, ease: ease.standard }}
              >
                {items.map((item) => item.separator ? (
                  <Primitive.Separator key={item.id} className="my-1 border-t border-line" />
                ) : (
                  <Primitive.Item
                    key={item.id ?? item.label}
                    disabled={item.disabled}
                    onSelect={item.onSelect}
                    className="flex min-h-8 cursor-default select-none items-center gap-2 rounded-md px-2 py-1 text-callout data-[highlighted]:bg-surface-sunken data-[disabled]:text-fg-disabled"
                  >
                    {item.icon && <Icon as={item.icon} />}
                    <span className="flex-1">{item.label}</span>
                    {item.shortcut && <Kbd>{item.shortcut}</Kbd>}
                  </Primitive.Item>
                ))}
              </MotionDiv>
            </Primitive.Content>
          </Primitive.Portal>
        )}
      </AnimatePresence>
    </Primitive.Root>
  );
}
