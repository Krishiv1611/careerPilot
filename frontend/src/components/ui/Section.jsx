import { cn } from '../../lib/utils.js';

export function Section({ title, description, actions, className, children, ...props }) {
  return (
    <section {...props} className={cn('grid gap-6', className)}>
      {(title || description || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            {title && <h2 className="text-title-2 text-fg">{title}</h2>}
            {description && <p className="mt-1 max-w-prose text-callout text-fg-secondary">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}
