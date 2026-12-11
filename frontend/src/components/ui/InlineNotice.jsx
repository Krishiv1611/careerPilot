import { X } from 'lucide-react';
import { cn } from '../../lib/utils.js';
import { IconButton } from './IconButton.jsx';

const tones = {
  neutral: 'border-line bg-surface-sunken text-fg',
  warning: 'border-warning-line bg-warning-bg text-warning',
  danger: 'border-danger-line bg-danger-bg text-danger',
};

export function InlineNotice({ tone = 'neutral', role, title, action, onDismiss, className, children }) {
  return (
    <div role={role ?? (tone === 'danger' ? 'alert' : 'status')} className={cn('flex items-start gap-3 rounded-md border p-3 text-callout', tones[tone], className)}>
      <div className="min-w-0 flex-1">
        {title && <p className="font-medium">{title}</p>}
        {children && <div>{children}</div>}
        {action && <div className="mt-2">{action}</div>}
      </div>
      {onDismiss && <IconButton label="Dismiss notice" icon={X} size="sm" onClick={onDismiss} />}
    </div>
  );
}
