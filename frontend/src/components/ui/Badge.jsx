import { cn } from '../../lib/utils.js';

const tones = {
  neutral: 'border-line bg-surface-sunken text-fg-secondary',
  success: 'border-success-line bg-success-bg text-success',
  warning: 'border-warning-line bg-warning-bg text-warning',
  danger: 'border-danger-line bg-danger-bg text-danger',
  accent: 'border-line bg-accent-subtle text-accent',
};

export function Badge({ tone = 'neutral', dot, className, children }) {
  return (
    <span className={cn('inline-flex w-fit items-center gap-1.5 rounded-sm border px-2 py-0.5 text-caption', tones[tone], className)}>
      {dot && <span aria-hidden="true" className="size-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}
