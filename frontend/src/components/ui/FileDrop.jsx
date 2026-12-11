import { useId, useState } from 'react';
import { ArrowUpFromLine } from 'lucide-react';
import { cn } from '../../lib/utils.js';
import { Icon } from './Icon.jsx';

function matchesType(file, accept) {
  const name = file.name.toLowerCase();
  return !accept || accept.split(',').some((option) => {
    const type = option.trim().toLowerCase();
    if (type.startsWith('.')) return name.endsWith(type);
    if (type.endsWith('/*')) return file.type.startsWith(type.slice(0, -1));
    return file.type === type;
  });
}

export function FileDrop({ accept, maxSize, onFile, label = 'Choose a file', hint, className, disabled }) {
  const id = useId();
  const [error, setError] = useState('');

  function select(file) {
    if (!file || disabled) return;
    if (!matchesType(file, accept)) {
      setError('Choose one of the supported file types.');
      return;
    }
    if (file.size > maxSize) {
      setError('This file is too large.');
      return;
    }
    setError('');
    onFile(file);
  }

  return (
    <div className={cn('grid gap-2', className)}>
      <label
        htmlFor={id}
        className={cn(
          'flex items-center justify-center gap-3 rounded-lg border border-dashed border-line-strong bg-surface px-5 py-6',
          'text-callout font-medium text-fg has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-focus',
          disabled ? 'cursor-not-allowed' : 'cursor-pointer hover:bg-surface-sunken',
        )}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          select(event.dataTransfer.files[0]);
        }}
      >
        <input
          id={id}
          className="sr-only"
          type="file"
          accept={accept}
          disabled={disabled}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
          onChange={(event) => {
            select(event.currentTarget.files[0]);
            event.currentTarget.value = '';
          }}
        />
        <Icon as={ArrowUpFromLine} />
        {label}
      </label>
      {hint && <p id={`${id}-hint`} className="text-footnote text-fg-tertiary">{hint}</p>}
      {error && <p id={`${id}-error`} role="alert" className="text-footnote text-danger">{error}</p>}
    </div>
  );
}
