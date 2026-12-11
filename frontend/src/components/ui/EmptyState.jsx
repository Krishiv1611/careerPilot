import { cn } from '../../lib/utils.js';
import { Icon } from './Icon.jsx';

export function EmptyState({ icon, title, description, action, className }) {
  return (
    <div className={cn('grid justify-items-center gap-3 rounded-lg border border-line bg-surface px-6 py-12 text-center', className)}>
      {icon && <Icon as={icon} size="lg" className="text-fg-secondary" />}
      <p className="text-title-3 text-fg">{title}</p>
      {description && <p className="max-w-prose text-footnote text-fg-secondary">{description}</p>}
      {action}
    </div>
  );
}
