import { m, useReducedMotion } from 'framer-motion';
import { LoaderCircle } from 'lucide-react';
import { Slot } from 'radix-ui';
import { cn } from '../../lib/utils.js';
import { spring } from '../../motion/tokens.js';
import { Icon } from './Icon.jsx';

const NativeButton = m.button;
const SlottedButton = m.create(Slot.Root);

const variants = {
  primary: 'bg-ink text-on-ink hover:bg-ink-hover',
  secondary: 'border border-line-strong bg-surface text-fg shadow-xs hover:bg-surface-sunken',
  ghost: 'text-fg hover:bg-surface-sunken',
  danger: 'bg-danger-solid text-on-danger hover:opacity-90',
  link: 'text-accent hover:text-accent-hover hover:underline',
};
const sizes = { sm: 'min-h-8 px-3', md: 'min-h-9 px-4', lg: 'min-h-11 px-5' };

export function Button({
  variant = 'primary', size = 'md', leadingIcon, trailingIcon, loading = false, asChild = false,
  className, disabled, type = 'button', onClick, children, ...props
}) {
  const reduced = useReducedMotion();
  const inactive = Boolean(disabled || loading);
  const Element = asChild ? SlottedButton : NativeButton;
  const Leading = loading ? LoaderCircle : leadingIcon;
  const classes = cn(
    'inline-flex shrink-0 items-center justify-center gap-2 rounded-md text-callout font-medium transition-colors',
    variants[variant], sizes[size], inactive && 'cursor-not-allowed opacity-60', className,
  );

  function handleClick(event) {
    if (inactive) {
      event.preventDefault();
      event.stopPropagation();
      return;
    }
    onClick?.(event);
  }

  return (
    <Element
      {...props}
      {...(asChild ? { 'aria-disabled': inactive || undefined, tabIndex: inactive ? -1 : props.tabIndex } : { type, disabled: inactive })}
      className={classes}
      aria-busy={loading || undefined}
      onClick={handleClick}
      whileTap={reduced || inactive ? undefined : { scale: 0.98 }}
      transition={spring.press}
    >
      {Leading && <Icon as={Leading} className={loading ? 'animate-spin motion-reduce:animate-none' : undefined} />}
      {asChild ? <Slot.Slottable>{children}</Slot.Slottable> : children}
      {!Leading && trailingIcon && <Icon as={trailingIcon} />}
    </Element>
  );
}
