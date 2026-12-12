import { useState } from 'react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Field, InlineNotice, Input } from '../../components/ui/index.js';
import { updateCandidateProfile } from '../../services/api.js';
import { suggestRoles } from './role-suggestions.js';

const asList = (value) => value.split(',').map((item) => item.trim()).filter(Boolean);

export function TargetsStep({ skills, onSaved }) {
  const suggestions = suggestRoles(skills);
  const [roles, setRoles] = useState(() => suggestions.slice(0, 1));
  const [custom, setCustom] = useState('');
  const [locations, setLocations] = useState('');
  const [year, setYear] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const chosen = [...new Set([...roles, ...asList(custom)])];

  function toggle(role) {
    setRoles((current) => current.includes(role) ? current.filter((item) => item !== role) : [...current, role]);
  }

  async function submit(event) {
    event.preventDefault();
    const graduation = year === '' ? null : Number(year);
    if (graduation !== null && (!Number.isInteger(graduation) || graduation < 2015 || graduation > 2035)) {
      setError('Enter a graduation year from 2015 to 2035.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const values = { target_roles: chosen.slice(0, 10), preferred_locations: asList(locations).slice(0, 10), graduation_year: graduation };
      await updateCandidateProfile(values);
      onSaved(values);
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not save your targets.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="grid gap-6" onSubmit={submit} noValidate>
      {suggestions.length > 0 && (
        <fieldset className="grid gap-2">
          <legend className="mb-2 text-callout font-medium">Suggested from your skills</legend>
          <div className="flex flex-wrap gap-2">
            {suggestions.map((role) => (
              <Button key={role} type="button" size="sm" variant={roles.includes(role) ? 'primary' : 'secondary'}
                aria-pressed={roles.includes(role)} onClick={() => toggle(role)}>{role}</Button>
            ))}
          </div>
        </fieldset>
      )}
      <Field label="Other target roles" hint="Separate entries with commas."><Input value={custom} onChange={(event) => setCustom(event.target.value)} /></Field>
      <Field label="Preferred locations" hint="For example: Bengaluru, Remote"><Input value={locations} onChange={(event) => setLocations(event.target.value)} /></Field>
      <Field label="Graduation year"><Input type="number" inputMode="numeric" min={2015} max={2035} value={year} onChange={(event) => setYear(event.target.value)} /></Field>
      {error && <InlineNotice tone="danger">{error}</InlineNotice>}
      <Button type="submit" className="justify-self-start" loading={busy} disabled={chosen.length === 0}>Show my matches</Button>
    </form>
  );
}
