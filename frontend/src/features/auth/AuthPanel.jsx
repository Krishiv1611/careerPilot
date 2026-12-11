import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, InlineNotice, PageHeader } from '../../components/ui/index.js';

export function AuthPanel({ title, description, button, onSubmit, footer, children }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submit(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError('');
    try {
      const result = await onSubmit(values);
      if (result?.success === false) setError(result.error || 'Could not complete this request.');
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not complete this request. Please try again.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mx-auto grid max-w-auth gap-6 px-4 py-12 sm:py-20">
      <PageHeader title={title} description={description} />
      {onSubmit ? (
        <form className="grid gap-4" onSubmit={submit}>
          {children}
          {error && <InlineNotice tone="danger">{error}</InlineNotice>}
          <Button size="lg" type="submit" loading={busy}>{button}</Button>
        </form>
      ) : children}
      {footer && <div className="grid gap-2 text-callout text-fg-secondary">{footer}</div>}
    </section>
  );
}
