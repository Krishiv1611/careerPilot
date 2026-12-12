import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { AlertDialog, Button, CopyButton, Field, InlineNotice, Input, Section, Skeleton } from '../../components/ui/index.js';
import { useAuth } from '../../context/auth-context.js';
import { useResource } from '../../lib/useResource.js';
import { calendarSubscriptionUrl, getPreferences, rotateCalendar, updatePreferences } from '../../services/api.js';

const options = [
  ['email_reminders', 'Follow-up reminders'],
  ['email_digest', 'Saved search digest'],
  ['email_weekly', 'Weekly review'],
];

function PreferencesForm({ preferences }) {
  const { refreshSession } = useAuth();
  const [value, setValue] = useState(preferences);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [notice, setNotice] = useState(null);
  const calendar = calendarSubscriptionUrl(value.calendar_path);

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const payload = Object.fromEntries(options.map(([key]) => [key, value[key]]));
      setValue(await updatePreferences({ ...payload, timezone: value.timezone.trim() }));
      await refreshSession();
      setNotice({ text: 'Notification preferences saved.' });
    } catch (error) {
      setNotice({ tone: 'danger', text: apiErrorMessage(error, 'Could not update notification preferences.') });
    } finally {
      setBusy(false);
    }
  }

  async function rotate() {
    const updated = await rotateCalendar();
    setValue((current) => ({ ...current, calendar_path: updated.calendar_path }));
    setNotice({ text: 'Calendar link replaced.' });
  }

  return (
    <div className="grid gap-6">
      <form className="grid gap-4" onSubmit={save}>
        <Field label="Time zone" hint="Use a name such as Asia/Kolkata or Europe/London." required>
          <Input maxLength={64} value={value.timezone} onChange={(event) => setValue((current) => ({ ...current, timezone: event.target.value }))} />
        </Field>
        {options.map(([key, label]) => (
          <label key={key} className="flex items-center gap-2 text-callout">
            <input type="checkbox" checked={value[key]} onChange={(event) => setValue((current) => ({ ...current, [key]: event.target.checked }))} />
            {label}
          </label>
        ))}
        <Button type="submit" loading={busy} className="justify-self-start">Save notifications</Button>
      </form>
      <div className="grid gap-3">
        <Field label="Calendar subscription URL" hint="Add this private URL to a calendar app that supports subscriptions.">
          <Input readOnly value={calendar} />
        </Field>
        <div className="flex flex-wrap gap-2">
          <CopyButton value={calendar} label="Copy calendar URL" />
          <Button variant="secondary" onClick={() => setConfirming(true)}>Rotate calendar URL</Button>
        </div>
      </div>
      {notice && <InlineNotice tone={notice.tone}>{notice.text}</InlineNotice>}
      {confirming && <AlertDialog open onOpenChange={setConfirming} title="Replace the calendar URL?"
        description="Existing subscriptions will stop updating. Add the new URL to reconnect them."
        confirmLabel="Replace URL" onConfirm={rotate} />}
    </div>
  );
}

export function NotificationsSection() {
  const { data, loading, error, reload } = useResource(getPreferences);
  return (
    <Section title="Notifications">
      {loading && <Skeleton />}
      {error && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={reload}>Retry</Button>}>Could not load notification preferences.</InlineNotice>}
      {data && <PreferencesForm preferences={data} />}
    </Section>
  );
}
