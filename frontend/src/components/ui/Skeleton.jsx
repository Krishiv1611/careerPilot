import { cn } from '../../lib/utils.js';

const shapes = { text: 'h-4 rounded-sm', rect: 'h-16 rounded-lg', circle: 'size-9 rounded-full' };

export function Skeleton({ variant = 'rect', className }) {
  return <div aria-hidden="true" className={cn('bg-surface-sunken', shapes[variant], className)} />;
}
