import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Field, InlineNotice, Input, Section, Textarea } from '../../components/ui/index.js';
import { dateInputValue } from '../../lib/dates.js';

export function PlanForm({ application, onSave }) {
  const [form, setForm] = useState(() => ({
    next_action: application.next_action ?? '',
    deadline: dateInputValue(application.deadline),
    follow_up_at: dateInputValue(application.follow_up_at),
    notes: application.notes ?? '',
  }));
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null);
  const bind = (key) => ({ value: form[key], onChange: (event) => setForm((prior) => ({ ...prior, [key]: event.target.value })) });

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      await onSave({
        ...form,
        deadline: form.deadline ? `${form.deadline}T00:00:00` : null,
        follow_up_at: form.follow_up_at ? `${form.follow_up_at}T00:00:00` : null,
        next_action: form.next_action.trim() || null,
        notes: form.notes.trim() || null,
      });
      setNotice({ message: 'Plan saved.' });
    } catch (error) {
      setNotice({ tone: 'danger', message: apiErrorMessage(error, 'Could not save the application plan.') });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Section title="Plan">
      <form className="grid gap-4" onSubmit={submit}>
        <Field label="Next action"><Input {...bind('next_action')} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Deadline"><Input type="date" {...bind('deadline')} /></Field>
          <Field label="Follow-up"><Input type="date" {...bind('follow_up_at')} /></Field>
        </div>
        <Field label="Notes"><Textarea {...bind('notes')} /></Field>
        {notice && <InlineNotice tone={notice.tone}>{notice.message}</InlineNotice>}
        <Button className="justify-self-start" type="submit" loading={saving}>Save plan</Button>
      </form>
    </Section>
  );
}
