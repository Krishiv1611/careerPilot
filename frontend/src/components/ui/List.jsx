import { cn } from '../../lib/utils.js';

export function List({ className, children, ...props }) {
  return <ul {...props} className={cn('divide-y divide-line rounded-lg border border-line bg-surface', className)}>{children}</ul>;
}

export function ListRow({ leading, title, meta, trailing, href, to, as, onClick, className, ...props }) {
  const link = Boolean(href || to);
  const Element = as ?? (link ? 'a' : onClick ? 'button' : 'div');
  const actionable = link || Boolean(onClick);
  return (
    <li className={cn('min-w-0', className)}>
      <Element
        {...(Element === 'button' ? { type: 'button' } : {})}
        {...props}
        href={href}
        to={to}
        onClick={onClick}
        className={cn(
          'flex min-h-row w-full items-center gap-3 px-4 py-2 text-left',
          actionable && 'transition-colors hover:bg-surface-sunken focus-visible:outline-offset-[-2px]',
        )}
      >
        {leading && <span className="flex shrink-0 text-fg-secondary">{leading}</span>}
        <span className="min-w-0 flex-1">
          <span className="block break-words text-callout font-medium text-fg">{title}</span>
          {meta && <span className="block break-words text-footnote text-fg-tertiary">{meta}</span>}
        </span>
        {trailing && <span className="shrink-0 text-footnote text-fg-secondary">{trailing}</span>}
      </Element>
    </li>
  );
}
