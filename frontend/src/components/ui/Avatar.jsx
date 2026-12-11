import { cn } from '../../lib/utils.js';

export function Avatar({ name = '', className }) {
  const initial = Array.from(name.trim())[0]?.toLocaleUpperCase() ?? '?';
  return (
    <span aria-hidden="true" className={cn('grid size-8 shrink-0 place-items-center rounded-full bg-surface-sunken text-callout font-medium text-fg-secondary', className)}>
      {initial}
    </span>
  );
}
