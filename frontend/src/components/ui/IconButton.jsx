import { cn } from '../../lib/utils.js';
import { Button } from './Button.jsx';
import { Icon } from './Icon.jsx';
import { Tooltip } from './Tooltip.jsx';

const sizes = { sm: 'size-7 min-h-0', md: 'size-8 min-h-0', lg: 'size-9 min-h-0' };

export function IconButton({ label, icon, size = 'md', variant = 'ghost', className, ...props }) {
  if (import.meta.env.DEV && !label) console.error('IconButton requires a label.');
  return (
    <Tooltip content={label}>
      <Button
        {...props}
        className={cn(sizes[size], 'p-0', className)}
        variant={variant}
        aria-label={label}
      >
        <Icon as={icon} size="md" />
      </Button>
    </Tooltip>
  );
}
