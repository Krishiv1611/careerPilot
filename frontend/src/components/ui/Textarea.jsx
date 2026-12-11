import { cn } from '../../lib/utils.js';

export function Textarea({ autoGrow, rows = 4, mono, className, ...props }) {
  return (
    <textarea
      {...props}
      rows={rows}
      className={cn(
        'w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-callout text-fg',
        'placeholder:text-fg-tertiary aria-invalid:border-danger disabled:bg-surface-sunken',
        autoGrow ? 'field-sizing-content min-h-20' : 'resize-y', mono && 'font-mono', className,
      )}
    />
  );
}
