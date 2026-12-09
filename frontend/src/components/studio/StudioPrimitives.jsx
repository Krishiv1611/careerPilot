import { useEffect, useCallback } from 'react';
import { motion, AnimatePresence, useReducedMotion } from 'framer-motion';
import { X, Loader2 } from 'lucide-react';
import { cn } from '../../lib/utils';

const MotionDiv = motion.div;
const MotionButton = motion.button;

/**
 * StudioCard: Motion-wrapped obsidian card with subtle y-lift and hover border illumination.
 */
export function StudioCard({
  children,
  className = '',
  variant = 'default',
  glow = null,
  interactive = false,
  hoverLift = true,
  ...props
}) {
  const shouldReduceMotion = useReducedMotion();

  const variantClasses = {
    default: 'bg-card border border-border text-foreground',
    elevated: 'bg-muted border border-border text-foreground',
    glass: 'studio-glass text-foreground',
    interactive: 'bg-card border border-border hover:border-border text-foreground',
  };

  const glowClasses = {
    emerald: 'hover:border-emerald-200 ',
    cyan: 'hover:border-blue-200 ',
    amber: 'hover:border-amber-200 ',
    crimson: 'hover:border-rose-200 ',
  };

  const isClickable = interactive || Boolean(props.onClick);
  const canAnimateHover = (hoverLift || isClickable) && !shouldReduceMotion;

  return (
    <MotionDiv
      whileHover={canAnimateHover ? { y: -2, transition: { type: 'spring', stiffness: 400, damping: 25 } } : undefined}
      className={cn(
        'rounded-2xl transition-colors duration-200',
        variantClasses[variant] || variantClasses.default,
        !glow && 'hover:border-border',
        glow && glowClasses[glow],
        isClickable && 'cursor-pointer',
        className
      )}
      {...props}
    >
      {children}
    </MotionDiv>
  );
}

/**
 * StudioBadge: Status badge with pulsing live telemetry indicator dot.
 */
export function StudioBadge({
  children,
  variant = 'cyan',
  dot = true,
  pulse = true,
  size = 'sm',
  className = '',
  ...props
}) {
  const shouldReduceMotion = useReducedMotion();
  const shouldPulse = pulse && !shouldReduceMotion;

  const variantStyles = {
    cyan: {
      badge: 'bg-accent text-primary border-blue-200',
      dot: 'bg-primary',
      ping: 'bg-primary',
    },
    emerald: {
      badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      dot: 'bg-emerald-400',
      ping: 'bg-emerald-400',
    },
    amber: {
      badge: 'bg-amber-50 text-amber-700 border-amber-200',
      dot: 'bg-amber-400',
      ping: 'bg-amber-400',
    },
    crimson: {
      badge: 'bg-rose-50 text-rose-700 border-rose-200',
      dot: 'bg-rose-400',
      ping: 'bg-rose-400',
    },
    neutral: {
      badge: 'bg-muted text-foreground border-border',
      dot: 'bg-slate-400',
      ping: 'bg-slate-400',
    },
    default: {
      badge: 'bg-muted text-foreground border-border',
      dot: 'bg-slate-400',
      ping: 'bg-slate-400',
    },
  };

  const sizeStyles = {
    xs: 'text-[10px] px-2 py-0.5 gap-1',
    sm: 'text-xs px-2.5 py-0.5 gap-1.5',
    md: 'text-sm px-3 py-1 gap-2',
  };

  const style = variantStyles[variant] || variantStyles.cyan;
  const sizeStyle = sizeStyles[size] || sizeStyles.sm;

  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full font-medium border select-none',
        style.badge,
        sizeStyle,
        className
      )}
      {...props}
    >
      {dot && (
        <span className="relative flex h-1.5 w-1.5 flex-shrink-0">
          {shouldPulse && (
            <span
              className={cn(
                'absolute inline-flex h-full w-full rounded-full opacity-75 ',
                style.ping
              )}
            />
          )}
          <span className={cn('relative inline-flex rounded-full h-1.5 w-1.5', style.dot)} />
        </span>
      )}
      {children}
    </span>
  );
}

/**
 * StudioButton: Interactive button with spring tap feedback and studio variants.
 */
export function StudioButton({
  children,
  variant = 'primary',
  size = 'md',
  disabled = false,
  loading = false,
  icon: Icon = null,
  iconRight: IconRight = null,
  className = '',
  type = 'button',
  onClick,
  ...props
}) {
  const shouldReduceMotion = useReducedMotion();
  const isInteractive = !disabled && !loading;

  const variantStyles = {
    primary:
      'bg-primary text-primary-foreground font-semibold shadow-sm   hover:brightness-105 active:brightness-95',
    secondary:
      'bg-muted hover:bg-accent text-foreground font-medium border border-border hover:border-slate-500/60 shadow-sm',
    glass:
      'bg-muted hover:bg-muted text-foreground font-medium border border-border hover:border-border backdrop-blur-md shadow-sm',
    ghost:
      'bg-transparent hover:bg-muted text-foreground hover:text-foreground font-medium',
    danger:
      'bg-rose-50 hover:bg-rose-50 text-rose-700 font-medium border border-rose-200 hover:border-rose-200',
    emerald:
      'bg-emerald-500 hover:bg-emerald-400 text-primary-foreground font-semibold shadow-sm ',
  };

  const sizeStyles = {
    xs: 'text-xs px-2.5 py-1 rounded-lg gap-1.5',
    sm: 'text-xs px-3 py-1.5 rounded-lg gap-1.5 font-medium',
    md: 'text-sm px-4 py-2 rounded-xl gap-2 font-medium',
    lg: 'text-base px-5 py-2.5 rounded-xl gap-2.5 font-semibold',
    icon: 'p-2 rounded-xl',
  };

  const hoverProps = isInteractive && !shouldReduceMotion ? { scale: 1.01 } : undefined;
  const tapProps = isInteractive && !shouldReduceMotion ? { scale: 0.98 } : undefined;

  return (
    <MotionButton
      type={type}
      disabled={disabled || loading}
      whileHover={hoverProps}
      whileTap={tapProps}
      transition={{ type: 'spring', stiffness: 450, damping: 25 }}
      className={cn(
        'inline-flex items-center justify-center transition-colors duration-150 outline-none select-none cursor-pointer',
        (disabled || loading) && 'opacity-50 cursor-not-allowed pointer-events-none',
        variantStyles[variant] || variantStyles.primary,
        sizeStyles[size] || sizeStyles.md,
        className
      )}
      onClick={onClick}
      {...props}
    >
      {loading ? (
        <>
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>{children}</span>
        </>
      ) : (
        <>
          {Icon && <Icon className="w-4 h-4 flex-shrink-0" />}
          {children}
          {IconRight && <IconRight className="w-4 h-4 flex-shrink-0" />}
        </>
      )}
    </MotionButton>
  );
}

/**
 * StudioPillTab: Tab element with animated shared layoutId indicator.
 */
export function StudioPillTab({
  active = false,
  onClick,
  children,
  layoutId = 'active-tab-indicator',
  className = '',
  indicatorClassName = '',
  badge = null,
  icon: Icon = null,
  disabled = false,
  accent = 'cyan',
  ...props
}) {
  const shouldReduceMotion = useReducedMotion();

  const accentStyles = {
    cyan: 'bg-accent border-blue-200 ',
    emerald: 'bg-emerald-50 border-emerald-200 ',
    amber: 'bg-amber-50 border-amber-200 ',
  };

  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        'relative px-3.5 py-1.5 rounded-xl text-sm font-medium transition-colors duration-200 outline-none select-none flex items-center gap-2 cursor-pointer',
        active ? 'text-foreground font-semibold' : 'text-muted-foreground hover:text-foreground',
        disabled && 'opacity-40 cursor-not-allowed',
        className
      )}
      {...props}
    >
      {active && (
        <MotionDiv
          layoutId={layoutId}
          className={cn(
            'absolute inset-0 rounded-xl border shadow-sm',
            accentStyles[accent] || accentStyles.cyan,
            indicatorClassName
          )}
          transition={
            shouldReduceMotion
              ? { duration: 0 }
              : { type: 'spring', stiffness: 380, damping: 28 }
          }
        />
      )}
      <span className="relative z-10 flex items-center gap-2">
        {Icon && <Icon className="w-4 h-4 flex-shrink-0" />}
        <span>{children}</span>
        {badge !== null && badge !== undefined && (
          <span className="text-xs px-1.5 py-0.5 rounded-md bg-muted text-foreground">
            {badge}
          </span>
        )}
      </span>
    </button>
  );
}

/**
 * StudioPillTabs: Group container for pill tabs.
 */
export function StudioPillTabs({
  tabs = [],
  activeTab,
  onChange,
  layoutId = 'active-tab-indicator',
  className = '',
  pillClassName = '',
  accent = 'cyan',
}) {
  return (
    <div
      role="tablist"
      className={cn(
        'inline-flex items-center gap-1 p-1 rounded-2xl bg-card border border-border',
        className
      )}
    >
      {tabs.map((tab) => (
        <StudioPillTab
          key={tab.id}
          active={activeTab === tab.id}
          onClick={() => onChange?.(tab.id)}
          layoutId={layoutId}
          icon={tab.icon}
          badge={tab.badge}
          disabled={tab.disabled}
          accent={accent}
          className={pillClassName}
        >
          {tab.label}
        </StudioPillTab>
      ))}
    </div>
  );
}

/**
 * StudioMotionDrawer: Slide-over drawer with spring physics, overlay backdrop, and accessibility.
 */
export function StudioMotionDrawer({
  isOpen = false,
  onClose,
  title = null,
  description = null,
  children,
  side = 'right',
  size = 'md',
  className = '',
  showClose = true,
}) {
  const shouldReduceMotion = useReducedMotion();

  const handleKeyDown = useCallback(
    (e) => {
      if (e.key === 'Escape' && isOpen) {
        onClose?.();
      }
    },
    [isOpen, onClose]
  );

  useEffect(() => {
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      document.body.style.overflow = '';
    };
  }, [isOpen, handleKeyDown]);

  const sizeClasses = {
    sm: 'w-full sm:max-w-sm',
    md: 'w-full sm:max-w-md',
    lg: 'w-full sm:max-w-xl',
    xl: 'w-full sm:max-w-3xl',
    full: 'w-full',
  };

  const positionClasses = {
    right: 'inset-y-0 right-0 border-l border-border',
    left: 'inset-y-0 left-0 border-r border-border',
    bottom: 'inset-x-0 bottom-0 max-h-[85vh] border-t border-border rounded-t-2xl',
  };

  const variants = {
    right: {
      initial: shouldReduceMotion ? { opacity: 0 } : { x: '100%' },
      animate: shouldReduceMotion ? { opacity: 1 } : { x: 0 },
      exit: shouldReduceMotion ? { opacity: 0 } : { x: '100%' },
    },
    left: {
      initial: shouldReduceMotion ? { opacity: 0 } : { x: '-100%' },
      animate: shouldReduceMotion ? { opacity: 1 } : { x: 0 },
      exit: shouldReduceMotion ? { opacity: 0 } : { x: '-100%' },
    },
    bottom: {
      initial: shouldReduceMotion ? { opacity: 0 } : { y: '100%' },
      animate: shouldReduceMotion ? { opacity: 1 } : { y: 0 },
      exit: shouldReduceMotion ? { opacity: 0 } : { y: '100%' },
    },
  };

  const currentVariant = variants[side] || variants.right;

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 overflow-hidden">
          {/* Backdrop overlay */}
          <MotionDiv
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed inset-0 bg-black/35 backdrop-blur-sm"
            onClick={onClose}
            aria-hidden="true"
          />

          {/* Drawer content */}
          <MotionDiv
            role="dialog"
            aria-modal="true"
            initial={currentVariant.initial}
            animate={currentVariant.animate}
            exit={currentVariant.exit}
            transition={
              shouldReduceMotion
                ? { duration: 0.15 }
                : { type: 'spring', damping: 30, stiffness: 350 }
            }
            className={cn(
              'fixed bg-card text-foreground shadow-sm flex flex-col',
              positionClasses[side] || positionClasses.right,
              sizeClasses[size] || sizeClasses.md,
              className
            )}
          >
            {(title || description || showClose) && (
              <div className="flex items-center justify-between border-b border-border px-6 py-4">
                <div>
                  {title && <h3 className="text-lg font-semibold text-foreground">{title}</h3>}
                  {description && (
                    <p className="text-sm text-muted-foreground mt-0.5">{description}</p>
                  )}
                </div>
                {showClose && (
                  <button
                    type="button"
                    onClick={onClose}
                    className="rounded-xl p-2 text-muted-foreground hover:text-foreground hover:bg-muted transition-colors cursor-pointer"
                    aria-label="Close drawer"
                  >
                    <X className="w-5 h-5" />
                  </button>
                )}
              </div>
            )}
            <div className="flex-1 overflow-y-auto p-6">{children}</div>
          </MotionDiv>
        </div>
      )}
    </AnimatePresence>
  );
}
