import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Field, InlineNotice, Input, Textarea } from '../../components/ui/index.js';

const asList = (value) => value.split(/[,\n]/).map((item) => item.trim()).filter(Boolean);
const asText = (values = []) => values.join(', ');

export function TargetsForm({ profile, onSave }) {
  const [form, setForm] = useState(() => ({
    graduation_year: profile.graduation_year ?? '',
    degree: profile.degree ?? '',
    country: profile.country ?? '',
    target_roles: asText(profile.target_roles),
    preferred_locations: asText(profile.preferred_locations),
    employment_types: asText(profile.employment_types),
  }));
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const bind = (key) => ({
    value: form[key],
    onChange: (event) => setForm((previous) => ({ ...previous, [key]: event.target.value })),
  });

  async function submit(event) {
    event.preventDefault();
    const year = form.graduation_year === '' ? null : Number(form.graduation_year);
    const values = {
      graduation_year: year, degree: form.degree.trim() || null, country: form.country.trim() || null,
      target_roles: asList(form.target_roles), preferred_locations: asList(form.preferred_locations),
      employment_types: asList(form.employment_types),
    };
    const invalid = Object.fromEntries(
      ['target_roles', 'preferred_locations', 'employment_types'].filter((key) => values[key].length > 10)
        .map((key) => [key, 'Enter up to 10 values.']),
    );
    if (year !== null && (!Number.isInteger(year) || year < 2015 || year > 2035)) invalid.graduation_year = 'Enter a year from 2015 to 2035.';
    setErrors(invalid);
    setMessage(null);
    if (Object.keys(invalid).length) return;

    setBusy(true);
    try {
      await onSave(values);
      setMessage({ text: 'Job preferences saved.' });
    } catch (error) {
      setMessage({ tone: 'danger', text: apiErrorMessage(error, 'Could not save your preferences.') });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="grid gap-4" onSubmit={submit} noValidate>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Degree"><Input maxLength={120} {...bind('degree')} /></Field>
        <Field label="Graduation year" error={errors.graduation_year}><Input type="number" inputMode="numeric" min={2015} max={2035} {...bind('graduation_year')} /></Field>
      </div>
      <Field label="Country where you can work" hint="Used to compare work authorization requirements."><Input maxLength={120} {...bind('country')} /></Field>
      <Field label="Target roles" hint="Separate entries with commas." error={errors.target_roles}><Textarea rows={2} {...bind('target_roles')} /></Field>
      <Field label="Preferred locations" error={errors.preferred_locations}><Input {...bind('preferred_locations')} /></Field>
      <Field label="Employment types" error={errors.employment_types}><Input placeholder="Internship, full-time" {...bind('employment_types')} /></Field>
      {message && <InlineNotice tone={message.tone}>{message.text}</InlineNotice>}
      <Button type="submit" loading={busy} className="justify-self-start">Save preferences</Button>
    </form>
  );
}
