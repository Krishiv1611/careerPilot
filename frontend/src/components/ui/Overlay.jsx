import { useRef, useState } from 'react';
import { AnimatePresence, m, useDragControls, useReducedMotion } from 'framer-motion';
import { X } from 'lucide-react';
import { cn } from '../../lib/utils.js';
import { distance, duration, ease, spring } from '../../motion/tokens.js';
import { IconButton } from './IconButton.jsx';

const MotionDiv = m.div;
const dialogWidths = { sm: 'max-w-sm', md: 'max-w-lg', lg: 'max-w-2xl' };
const sheetWidths = { md: '30rem', lg: '40rem', xl: '50rem' };
const panelClass = 'pointer-events-auto flex min-h-0 flex-col overflow-hidden border border-line bg-surface-raised text-fg shadow-lg';

export function Overlay({
  primitive: Primitive, open, onOpenChange, trigger, title, description, size, side, footer,
  closeButton = true, className, children,
}) {
  const [internal, setInternal] = useState(false);
  const previousFocus = useRef(null);
  const reduced = useReducedMotion();
  const dragControls = useDragControls();
  const shown = open ?? internal;
  const sheet = Boolean(side);
  const bottom = side === 'bottom';
  const swipe = bottom && !reduced;
  const width = sheetWidths[size] ?? sheetWidths.md;
  const hidden = reduced ? { opacity: 0 } : bottom ? { y: '100%' } : sheet
    ? { x: '100%' } : { opacity: 0, y: distance.sm, scale: 0.97 };
  const visible = reduced ? { opacity: 1 } : bottom ? { y: 0 } : sheet
    ? { x: 0 } : { opacity: 1, y: 0, scale: 1 };

  function setOpen(next) {
    if (open === undefined) setInternal(next);
    onOpenChange?.(next);
  }

  return (
    <Primitive.Root open={shown} onOpenChange={setOpen}>
      {trigger && <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>}
      <AnimatePresence>
        {shown && (
          <Primitive.Portal forceMount>
            <Primitive.Overlay forceMount asChild>
              <MotionDiv
                className="fixed inset-0 z-40 bg-scrim"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: duration.fast, ease: ease.standard }}
              />
            </Primitive.Overlay>
            <div className={cn(
              'pointer-events-none fixed inset-0 z-50 flex',
              bottom ? 'items-end justify-center' : sheet ? 'justify-end' : 'items-center justify-center p-4',
            )}>
              <Primitive.Content
                forceMount
                asChild
                {...(!description ? { 'aria-describedby': undefined } : {})}
                onKeyDownCapture={(event) => {
                  const dialog = event.target.closest?.('[role="dialog"], [role="alertdialog"]');
                  if (event.key === 'Escape' && dialog === event.currentTarget) {
                    event.preventDefault();
                    event.stopPropagation();
                    setOpen(false);
                  }
                }}
                onOpenAutoFocus={() => { previousFocus.current = document.activeElement; }}
                onCloseAutoFocus={(event) => {
                  if (!trigger && previousFocus.current?.isConnected) {
                    event.preventDefault();
                    previousFocus.current.focus();
                  }
                }}
              >
                <MotionDiv
                  data-side={side}
                  className={cn(
                    panelClass,
                    bottom ? 'max-h-[90dvh] w-full rounded-t-xl' : sheet
                      ? 'max-w-(--sheet-width) w-full' : cn('max-h-[90dvh] w-full rounded-xl', dialogWidths[size] ?? dialogWidths.md),
                    className,
                  )}
                  style={sheet ? { '--sheet-width': width } : undefined}
                  initial={hidden}
                  animate={visible}
                  exit={{ ...hidden, transition: { duration: duration.fast, ease: ease.in } }}
                  transition={reduced ? { duration: duration.fast, ease: ease.standard } : spring.smooth}
                  drag={swipe ? 'y' : false}
                  dragListener={false}
                  dragControls={dragControls}
                  dragConstraints={{ top: 0, bottom: 0 }}
                  dragElastic={{ top: 0, bottom: 0.8 }}
                  dragSnapToOrigin
                  onDragEnd={(_, info) => {
                    if (info.offset.y > 120 || info.velocity.y > 500) setOpen(false);
                  }}
                >
                  {swipe && (
                    <div className="grid h-6 shrink-0 touch-none place-items-center" aria-hidden="true" onPointerDown={(event) => dragControls.start(event)}>
                      <div className="h-1 w-8 rounded-full bg-line-strong" />
                    </div>
                  )}
                  <header className="flex shrink-0 items-start justify-between gap-3 border-b border-line px-5 py-4">
                    <div className="min-w-0">
                      <Primitive.Title className={sheet ? 'text-title-3' : 'text-title-2'}>{title}</Primitive.Title>
                      {description && <Primitive.Description className="mt-1 text-callout text-fg-secondary">{description}</Primitive.Description>}
                    </div>
                    {closeButton && (
                      <Primitive.Close asChild>
                        <IconButton icon={X} label="Close" />
                      </Primitive.Close>
                    )}
                  </header>
                  <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-5">{children}</div>
                  {footer && (
                    <footer className="shrink-0 border-t border-line p-5">
                      {typeof footer === 'function' ? footer(setOpen) : footer}
                    </footer>
                  )}
                </MotionDiv>
              </Primitive.Content>
            </div>
          </Primitive.Portal>
        )}
      </AnimatePresence>
    </Primitive.Root>
  );
}
