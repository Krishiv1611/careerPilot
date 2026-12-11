import { cn } from '../../lib/utils.js';

export function Kbd({ className, children }) {
  return <kbd className={cn('rounded-xs border border-line bg-surface-sunken px-1.5 py-0.5 font-sans text-caption text-fg-secondary', className)}>{children}</kbd>;
}
