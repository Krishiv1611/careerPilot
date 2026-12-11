import { useState } from 'react';
import { AlertDialog as Primitive } from 'radix-ui';
import { Button } from './Button.jsx';
import { InlineNotice } from './InlineNotice.jsx';
import { Overlay } from './Overlay.jsx';

export function AlertDialog({
  confirmLabel = 'Confirm', cancelLabel = 'Cancel', confirmDisabled, onConfirm, tone = 'danger', children, ...props
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function confirm(close) {
    setLoading(true);
    setError('');
    try {
      const result = await onConfirm?.();
      if (result !== false) close(false);
    } catch (cause) {
      setError(cause?.message || 'This action could not be completed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Overlay
      primitive={Primitive}
      {...props}
      closeButton={false}
      footer={(close) => (
        <div className="flex flex-wrap justify-end gap-2">
          <Primitive.Cancel asChild>
            <Button variant="secondary">{cancelLabel}</Button>
          </Primitive.Cancel>
          <Button variant={tone === 'danger' ? 'danger' : 'primary'} disabled={confirmDisabled} loading={loading} onClick={() => confirm(close)}>
            {confirmLabel}
          </Button>
        </div>
      )}
    >
      {children}
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
    </Overlay>
  );
}
