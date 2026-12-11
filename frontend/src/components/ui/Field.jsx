import { cloneElement, useId } from 'react';
import { cn } from '../../lib/utils.js';

export function Field({ label, hint, error, required, children, className }) {
  const generated = useId();
  const id = children.props.id ?? generated;
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const description = [children.props['aria-describedby'], hintId, errorId].filter(Boolean).join(' ');

  return (
    <div className={cn('grid gap-2', className)}>
      <label className="text-callout font-medium text-fg" htmlFor={id}>{label}</label>
      {cloneElement(children, {
        id,
        required: required ?? children.props.required,
        'aria-describedby': description || undefined,
        'aria-invalid': error ? true : children.props['aria-invalid'],
      })}
      {hint && <p id={hintId} className="text-footnote text-fg-tertiary">{hint}</p>}
      {error && <p id={errorId} className="text-footnote text-danger" role="alert">{error}</p>}
    </div>
  );
}
