import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Dialog, Field, InlineNotice, Input, Textarea } from '../../components/ui/index.js';

export function AddJobDialog({ onAdd, onClose }) {
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  async function submit(event) {
    event.preventDefault();
    const entries = new FormData(event.currentTarget);
    setError('');
    setSaving(true);
    try {
      await onAdd(Object.fromEntries(entries));
      onClose();
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not add this job.'));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open title="Add a job" description="Save a posting you found outside CareerPilot." onOpenChange={(open) => { if (!open) onClose(); }}>
      <form className="grid gap-4" onSubmit={submit}>
        <Field label="Role" required><Input name="title" maxLength={200} /></Field>
        <Field label="Company" required><Input name="company" maxLength={200} /></Field>
        <Field label="Location"><Input name="location" maxLength={200} /></Field>
        <Field label="Posting URL"><Input name="url" type="url" /></Field>
        <Field label="Description" required><Textarea name="description" maxLength={50000} /></Field>
        {error && <InlineNotice tone="danger">{error}</InlineNotice>}
        <Button type="submit" className="justify-self-start" loading={saving}>Save job</Button>
      </form>
    </Dialog>
  );
}
