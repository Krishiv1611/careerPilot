import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Field, InlineNotice, Input, Section, Select, Textarea } from '../../components/ui/index.js';
import { useAuth } from '../../context/auth-context.js';
import { dateInputValue } from '../../lib/dates.js';

export function PlanForm({ application, onSave, onFollowUp }) {
  const timeZone = useAuth().user?.timezone;
  const [form, setForm] = useState(() => ({
    next_action: application.next_action ?? '',
    deadline: dateInputValue(application.deadline, timeZone),
    follow_up_at: dateInputValue(application.follow_up_at, timeZone),
    interview_at: dateInputValue(application.interview_at, timeZone),
    recruiter_email: application.recruiter_email ?? '',
    notes: application.notes ?? '',
  }));
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null);
  const [snooze, setSnooze] = useState('7');
  const bind = (key) => ({ value: form[key], onChange: (event) => setForm((prior) => ({ ...prior, [key]: event.target.value })) });

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      await onSave({
        ...form,
        deadline: form.deadline ? form.deadline + 'T00:00:00' : null,
        follow_up_at: form.follow_up_at ? form.follow_up_at + 'T00:00:00' : null,
        interview_at: form.interview_at ? form.interview_at + 'T00:00:00' : null,
        recruiter_email: form.recruiter_email.trim() || null,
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

  async function complete() {
    setSaving(true);
    setNotice(null);
    try {
      const updated = await onFollowUp(Number(snooze));
      setForm((previous) => ({ ...previous, follow_up_at: dateInputValue(updated.follow_up_at, timeZone) }));
      setNotice({ message: 'Follow-up recorded.' });
    } catch (error) {
      setNotice({ tone: 'danger', message: apiErrorMessage(error, 'Could not record the follow-up.') });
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
          <Field label="Interview date"><Input type="date" {...bind('interview_at')} /></Field>
          <Field label="Recruiter email"><Input type="email" maxLength={254} {...bind('recruiter_email')} /></Field>
        </div>
        <Field label="Notes"><Textarea {...bind('notes')} /></Field>
        {notice && <InlineNotice tone={notice.tone}>{notice.message}</InlineNotice>}
        <Button className="justify-self-start" type="submit" loading={saving}>Save plan</Button>
      </form>
      {application.follow_up_at && (
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Next follow-up">
            <Select value={snooze} onChange={(event) => setSnooze(event.target.value)}>
              <option value="7">In 7 days</option><option value="0">None</option>
            </Select>
          </Field>
          <Button variant="secondary" disabled={saving} onClick={complete}>Mark followed up</Button>
        </div>
      )}
    </Section>
  );
}
