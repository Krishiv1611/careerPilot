import { cn } from '../../lib/utils.js';

export function Card({ as, variant = 'plain', interactive, padding = 'md', className, children, ...props }) {
  const Element = as ?? (interactive ? 'button' : 'div');
  return (
    <Element
      {...(Element === 'button' ? { type: 'button' } : {})}
      {...props}
      className={cn(
        'min-w-0 rounded-lg border border-line text-fg',
        variant === 'sunken' ? 'bg-surface-sunken' : 'bg-surface',
        padding === 'lg' ? 'p-6' : 'p-5',
        interactive && 'text-left transition-colors hover:border-line-strong',
        className,
      )}
    >
      {children}
    </Element>
  );
}
