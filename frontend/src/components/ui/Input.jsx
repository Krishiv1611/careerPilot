import { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { cn } from '../../lib/utils.js';
import { Icon } from './Icon.jsx';
import { IconButton } from './IconButton.jsx';

export function Input({ size = 'md', leadingIcon, type = 'text', className, disabled, ...props }) {
  const [visible, setVisible] = useState(false);
  const password = type === 'password';

  return (
    <div className="relative min-w-0">
      {leadingIcon && (
        <Icon as={leadingIcon} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-fg-secondary" />
      )}
      <input
        {...props}
        type={password && visible ? 'text' : type}
        disabled={disabled}
        className={cn(
          'w-full min-w-0 rounded-md border border-line-strong bg-surface px-3 text-callout text-fg',
          'placeholder:text-fg-tertiary aria-invalid:border-danger disabled:bg-surface-sunken',
          size === 'lg' ? 'h-11' : 'h-9',
          leadingIcon && 'pl-10', password && 'pr-12', className,
        )}
      />
      {password && (
        <IconButton
          label={visible ? 'Hide password' : 'Show password'}
          icon={visible ? EyeOff : Eye}
          size="sm"
          className="absolute top-1/2 right-1 -translate-y-1/2"
          disabled={disabled}
          onClick={() => setVisible((previous) => !previous)}
        />
      )}
    </div>
  );
}
