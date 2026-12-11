import { useId } from 'react';
import { m, useReducedMotion } from 'framer-motion';
import { Tabs } from 'radix-ui';
import { cn } from '../../lib/utils.js';
import { spring } from '../../motion/tokens.js';

const Indicator = m.span;

export function LayoutTabs({
  items, value, onValueChange, variant = 'underline', layoutId, size = 'md', className,
  children, actions, 'aria-label': label, ...props
}) {
  const id = useId();
  const reduced = useReducedMotion();
  const segmented = variant === 'segmented';

  return (
    <Tabs.Root {...props} value={value} onValueChange={onValueChange} className={className}>
      <div className={actions ? 'flex items-center justify-between gap-2' : undefined}>
        <Tabs.List aria-label={label} className={cn(
        'flex max-w-full items-center overflow-x-auto',
        segmented ? 'w-fit gap-1 rounded-md bg-surface-sunken p-1' : 'gap-4 border-b border-line',
      )}>
        {items.map((item) => (
          <Tabs.Trigger
            key={item.value}
            value={item.value}
            disabled={item.disabled}
            className={cn(
              'relative isolate inline-flex shrink-0 items-center gap-2 whitespace-nowrap px-3 text-callout font-medium text-fg-secondary',
              'data-[state=active]:text-fg enabled:hover:text-fg focus-visible:outline-offset-[-2px]',
              size === 'sm' ? 'min-h-8' : 'min-h-10', segmented && 'rounded-sm',
            )}
          >
            {item.value === value && (
              <Indicator
                aria-hidden="true"
                layoutId={reduced ? undefined : layoutId ?? id}
                transition={spring.snappy}
                className={segmented
                  ? 'absolute inset-0 -z-10 rounded-sm bg-surface shadow-xs'
                  : 'absolute inset-x-0 bottom-0 h-0.5 rounded-full bg-ink'}
              />
            )}
            {item.label}
            {item.count !== undefined && <span className="text-caption tabular-nums text-fg-tertiary">{item.count}</span>}
          </Tabs.Trigger>
        ))}
        </Tabs.List>
        {actions && <div className="shrink-0">{actions}</div>}
      </div>
      {children !== undefined && <Tabs.Content key={value} value={value}>{children}</Tabs.Content>}
    </Tabs.Root>
  );
}
