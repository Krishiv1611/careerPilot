import { useState } from 'react';
import { Search } from 'lucide-react';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Field, InlineNotice, Input, Select } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getSavedSearches, removeSavedSearch, saveSearch } from '../../services/api.js';

export function SearchBar({ onSearch, searching, initialRole = '', initialLocation = '', initialType = '' }) {
  const [role, setRole] = useState(initialRole);
  const [location, setLocation] = useState(initialLocation);
  const [type, setType] = useState(initialType);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const saved = useResource(getSavedSearches);
  const query = { role: role.trim(), location: location.trim() || null, employment_type: type || null };
  const current = saved.data?.items?.find(({ query: previous }) =>
    previous.role.toLowerCase() === query.role.toLowerCase()
    && (previous.location ?? '').toLowerCase() === (query.location ?? '').toLowerCase()
    && previous.employment_type === query.employment_type
    && !previous.posted_within_days);

  async function toggleSaved() {
    setSaving(true);
    setError('');
    try {
      if (current) await removeSavedSearch(current.id);
      else await saveSearch(query);
      saved.reload();
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not update this saved search.'));
    } finally {
      setSaving(false);
    }
  }

  function submit(event) {
    event.preventDefault();
    const widen = event.nativeEvent.submitter?.value === 'widen';
    if (role.trim()) onSearch({
      query: role.trim(), location: location.trim() || null, employment_type: type || null,
      ...(widen && { widen }),
    });
  }

  return (
    <form
      role="search"
      className="sticky top-14 z-10 grid items-end gap-3 rounded-lg border border-line bg-surface p-4 md:grid-cols-[2fr_1fr_1fr_auto]"
      onSubmit={submit}
    >
      <Field label="Role" required><Input leadingIcon={Search} placeholder="Backend engineer" value={role} onChange={(event) => setRole(event.target.value)} /></Field>
      <Field label="Location"><Input placeholder="City or remote" value={location} onChange={(event) => setLocation(event.target.value)} /></Field>
      <Field label="Employment type">
        <Select value={type} onChange={(event) => setType(event.target.value)}>
          <option value="">Any type</option>
          <option value="full-time">Full-time</option>
          <option value="internship">Internship</option>
          <option value="part-time">Part-time</option>
          <option value="contract">Contract</option>
        </Select>
      </Field>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={!role.trim()} aria-busy={searching || undefined}>{searching ? 'Searching…' : 'Search'}</Button>
        <Button type="submit" value="widen" variant="secondary" disabled={!role.trim()}>Widen search</Button>
        <Button type="button" variant="ghost" aria-pressed={Boolean(current)} loading={saving}
          disabled={!role.trim() || saving || saved.loading} onClick={toggleSaved}>
          {current ? 'Search saved' : 'Save this search'}
        </Button>
      </div>
      {error && <div className="md:col-span-4"><InlineNotice tone="danger">{error}</InlineNotice></div>}
    </form>
  );
}
