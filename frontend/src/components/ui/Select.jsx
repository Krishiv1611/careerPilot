import { cn } from '../../lib/utils.js';

export function Select({ size = 'md', children, className, ...props }) {
  return (
    <select
      {...props}
      className={cn(
        'w-full appearance-auto rounded-md border border-line-strong bg-surface px-3 text-callout text-fg',
        'aria-invalid:border-danger disabled:bg-surface-sunken',
        size === 'lg' ? 'h-11' : 'h-9', className,
      )}
    >
      {children}
    </select>
  );
}
