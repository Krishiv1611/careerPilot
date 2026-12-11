import { cn } from '../../lib/utils.js';

export function PageHeader({ title, description, actions, eyebrow, className }) {
  return (
    <header className={cn('flex flex-wrap items-end justify-between gap-4', className)}>
      <div className="min-w-0">
        {eyebrow && <p className="mb-2 text-caption text-fg-tertiary">{eyebrow}</p>}
        <h1 className="text-title-1 text-fg">{title}</h1>
        {description && <p className="mt-2 max-w-prose text-body-lg text-fg-secondary">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
