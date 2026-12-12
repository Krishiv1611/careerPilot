import { useState } from 'react';
import { Search } from 'lucide-react';
import { Button, Field, Input, Select } from '../../components/ui/index.js';

export function SearchBar({ onSearch, searching }) {
  const [role, setRole] = useState('');
  const [location, setLocation] = useState('');
  const [type, setType] = useState('');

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
      </div>
    </form>
  );
}
